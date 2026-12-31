import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from datetime import timedelta
from backend.workspace import insert_event, utcnow, iso
from backend.storage import db
from backend.detection import analyze

class DetectionTests(unittest.TestCase):
    def test_learning_and_isolation(self):
        with tempfile.TemporaryDirectory() as d, patch.dict(os.environ,{"SENTINEL_DB_PATH":str(Path(d)/"test.db"),"SENTINEL_DATABASE_URL":""}):
            now=utcnow()
            with db() as c:
                for i in range(20):
                    insert_event(c,"local","test",str(i),"local",f"192.0.2.{i+1}","connection","ssh",iso(now-timedelta(minutes=30)))
                for i in range(12):
                    insert_event(c,"local","test","new"+str(i),"local","192.0.2.99","login_attempt","ssh",iso(now))
            result=analyze("local",now=now)
            self.assertEqual(result["baseline"]["status"],"learned")
            self.assertEqual(result["findings"][0]["severity"],"high")
            self.assertIn("Above learned historical activity baseline", result["findings"][0]["reasons"])
            self.assertEqual(analyze("simulation",now=now)["findings"],[])
            self.assertEqual(analyze("cloud",now=now)["baseline"]["status"],"insufficient")
