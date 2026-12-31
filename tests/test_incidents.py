import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from backend import main,security
from backend.workspace import insert_event,iso,utcnow
from backend.storage import db

class IncidentTests(unittest.TestCase):
    def test_lifecycle_and_mode_isolation(self):
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{"SENTINEL_DB_PATH":str(Path(d)/"test.db"),"SENTINEL_DATABASE_URL":""}):
            users={}
            for name,role in (("review_admin","admin"),("review_viewer","viewer")):
                security.create_user(name,"test-password-123",role)
                users[role]=security.login(name,"test-password-123")["access_token"]
            with db() as c:
                for i in range(6):
                    insert_event(c,"simulation","test",str(i),"AWS","192.0.2.9","login_attempt","ssh",iso(utcnow()))
            client=TestClient(main.app)
            def hdr(role="admin",mode="simulation"):return {"Authorization":"Bearer "+users[role],"X-Sentinel-Mode":mode}
            payload={"source_ip":"192.0.2.9"}
            self.assertEqual(client.post("/api/incidents",headers=hdr("viewer"),json=payload).status_code,403)
            result=client.post("/api/incidents",headers=hdr(),json=payload)
            self.assertEqual(result.status_code,201,result.text)
            url="/api/incidents/"+result.json()["id"]+"/transition"
            self.assertEqual(client.post(url,headers=hdr(mode="cloud"),json={"action":"approve"}).status_code,404)
            self.assertEqual(client.post(url,headers=hdr(),json={"action":"simulate"}).status_code,409)
            for action,state in (("approve","approved"),("simulate","simulated"),("rollback","rolled_back")):
                r=client.post(url,headers=hdr(),json={"action":action})
                self.assertEqual(r.json()["status"],state)
                self.assertFalse(r.json()["firewall_changed"])
            self.assertEqual(client.get("/api/incidents",headers=hdr(mode="local")).json(),[])
