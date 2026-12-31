import os
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
from fastapi.testclient import TestClient
from backend import main, security
from backend.storage import db

class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.env=patch.dict(os.environ,{"SENTINEL_DB_PATH":str(Path(self.temp.name)/"test.db"),"SENTINEL_DATABASE_URL":""})
        self.env.start()
        self.client=TestClient(main.app)
        security.create_user("admin","old-password-123","admin")
        with security._rate_lock: security._attempts.clear()

    def tearDown(self):
        self.env.stop();self.temp.cleanup()

    def test_authorized_email_registration(self):
        token=security.issue_account_code("User@Example.org","register","analyst")
        payload={"username":"USER@example.org","code":token,"password":"new-password-123"}
        self.assertEqual(self.client.post("/api/auth/register",json=payload).status_code,200)
        self.assertEqual(self.client.post("/api/auth/register",json=payload).status_code,400)
        result=security.login("USER@Example.org","new-password-123")
        self.assertEqual(result["user"],{"username":"user@example.org","role":"analyst"})
        with self.assertRaises(ValueError): security.issue_account_code("USER@example.org","register")

    def test_reset_revokes_sessions_and_preserves_role(self):
        session=security.login("admin","old-password-123")["access_token"]
        code=security.issue_account_code("admin","reset")
        payload={"username":"admin","code":code,"password":"replacement-123"}
        self.assertEqual(self.client.post("/api/auth/register",json=payload).status_code,400)
        self.assertEqual(self.client.post("/api/auth/reset-password",json=payload).status_code,200)
        self.assertEqual(self.client.get("/api/auth/me",headers={"Authorization":"Bearer "+session}).status_code,401)
        self.assertEqual(self.client.post("/api/auth/reset-password",json=payload).status_code,400)
        self.assertEqual(self.client.post("/api/auth/login",json={"username":"admin","password":"old-password-123"}).status_code,401)
        self.assertEqual(security.login("admin","replacement-123")["user"]["role"],"admin")

    def test_invalid_and_expired_codes(self):
        code=security.issue_account_code("admin","reset")
        with db() as c:
            self.assertIsNone(c.execute("SELECT token_hash FROM account_codes WHERE token_hash=?",(code,)).fetchone())
            c.execute("UPDATE account_codes SET expires=0")
        self.assertEqual(self.client.post("/api/auth/reset-password",json={"username":"admin","code":code,"password":"replacement-123"}).status_code,400)
        self.assertEqual(security.login("admin","old-password-123")["user"]["role"],"admin")

    def test_local_reset_preserves_data(self):
        token=security.login("admin","old-password-123")["access_token"]
        security.reset_password("admin","replacement-123")
        self.assertEqual(self.client.get("/api/auth/me",headers={"Authorization":"Bearer "+token}).status_code,401)
        self.assertEqual(security.login("admin","replacement-123")["user"]["role"],"admin")
