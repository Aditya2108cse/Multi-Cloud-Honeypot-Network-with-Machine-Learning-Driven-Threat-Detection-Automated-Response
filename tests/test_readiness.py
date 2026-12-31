import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from backend.main import app
class ReadinessTests(unittest.TestCase):
    def test_database_failure_not_healthy(self):
        with patch("backend.main.db",side_effect=RuntimeError("secret")):
            r=TestClient(app).get("/api/ready")
            self.assertEqual(r.status_code,503)
            self.assertNotIn("secret",r.text)
