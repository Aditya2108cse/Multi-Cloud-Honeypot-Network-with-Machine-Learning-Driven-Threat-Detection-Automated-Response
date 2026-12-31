"""SQLite integration tests covering access control, ingestion, provenance, and SSE."""
import json
import os
from datetime import datetime, timezone
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from backend import main, security
from backend.storage import db

class Phase2Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory()
        cls.env=patch.dict(os.environ,{"SENTINEL_DB_PATH":str(Path(cls.temp.name)/"events.sqlite3"),"SENTINEL_DATABASE_URL":""})
        cls.env.start()
        for role in ("admin","analyst","viewer"):
            security.create_user("operator_"+role,"local-test-password",role)
        cls.tokens={role:security.login("operator_"+role,"local-test-password")["access_token"] for role in ("admin","analyst","viewer")}

    @classmethod
    def tearDownClass(cls):
        cls.env.stop()
        cls.temp.cleanup()

    def setUp(self):
        self.client=TestClient(main.app)
        with db() as c:
            c.execute("DELETE FROM events")
            c.execute("DELETE FROM sensors")

    def headers(self,role="admin",mode="simulation"):
        return {"Authorization":"Bearer "+self.tokens[role],"X-Sentinel-Mode":mode}

    def register(self,mode,provider):
        result=self.client.post("/api/sensors",headers=self.headers(),json={"name":"test sensor","mode":mode,"provider":provider})
        self.assertEqual(result.status_code,201,result.text)
        return result.json()

    def payload(self,source_id="evt-1"):
        return {"events":[{"source_event_id":source_id,"source_ip":"192.0.2.99",
                           "timestamp":datetime.now(timezone.utc).isoformat(),
                           "event_type":"connection","service":"ssh"}]}

    def test_private_reads_and_login(self):
        for endpoint in ("/api/events","/api/kpi","/api/alerts","/api/threats","/api/chart-data","/api/system-status","/api/sensors"):
            self.assertEqual(self.client.get(endpoint).status_code,401)
        self.assertEqual(self.client.post("/api/auth/login",json={"username":"operator_viewer","password":"wrong"}).status_code,401)
        result=self.client.post("/api/auth/login",json={"username":"operator_viewer","password":"local-test-password"})
        self.assertEqual(result.status_code,200)
        token=result.json()["access_token"]
        headers={"Authorization":"Bearer "+token}
        self.assertEqual(self.client.get("/api/auth/me",headers=headers).json()["role"],"viewer")
        self.assertEqual(self.client.post("/api/auth/logout",headers=headers).status_code,200)
        self.assertEqual(self.client.get("/api/auth/me",headers=headers).status_code,401)
        with db() as c:
            row=c.execute("SELECT password_hash FROM users WHERE username=?",("operator_viewer",)).fetchone()
            self.assertNotIn("local-test-password",row["password_hash"])

    def test_role_enforcement(self):
        self.assertEqual(self.client.get("/api/sensors",headers=self.headers("viewer")).status_code,403)
        self.assertEqual(self.client.post("/api/simulation/generate",headers=self.headers("viewer"),json={"count":2}).status_code,403)
        self.assertEqual(self.client.post("/api/simulation/generate",headers=self.headers("analyst"),json={"count":2}).status_code,200)
        self.assertEqual(self.client.post("/api/simulation/reset",headers=self.headers("analyst")).status_code,403)

    def test_mode_isolation_and_reset(self):
        sensor=self.register("cloud","GCP")
        self.client.post("/api/events/ingest",headers={"Authorization":"Bearer "+sensor["token"]},json=self.payload())
        self.client.post("/api/simulation/generate",headers=self.headers(),json={"count":3})
        self.assertEqual(self.client.get("/api/kpi",headers=self.headers(mode="simulation")).json()["total_alerts"],3)
        self.assertEqual(self.client.get("/api/kpi",headers=self.headers(mode="local")).json()["total_alerts"],0)
        self.assertEqual(self.client.get("/api/kpi",headers=self.headers(mode="cloud")).json()["total_alerts"],1)
        self.assertEqual(self.client.post("/api/simulation/reset",headers=self.headers(mode="cloud")).status_code,409)
        self.client.post("/api/simulation/reset",headers=self.headers())
        self.assertEqual(len(self.client.get("/api/events",headers=self.headers(mode="cloud")).json()),1)
        self.assertEqual(self.client.get("/api/events",headers=self.headers()).json(),[])

    def test_sensor_credentials_dedupe_and_revocation(self):
        sensor=self.register("local","local")
        headers={"Authorization":"Bearer "+sensor["token"],"X-Sentinel-Mode":"simulation"}
        first=self.client.post("/api/events/ingest",headers=headers,json=self.payload())
        self.assertEqual(first.json()["mode"],"local")
        self.assertEqual(first.json()["inserted"],1)
        second=self.client.post("/api/events/ingest",headers=headers,json=self.payload())
        self.assertEqual(second.json()["duplicates"],1)
        self.assertEqual(self.client.get("/api/kpi",headers=headers).status_code,401)
        self.assertEqual(self.client.post("/api/events/ingest",headers=self.headers(),json=self.payload()).status_code,401)
        self.client.post("/api/sensors/"+sensor["id"]+"/revoke",headers=self.headers())
        self.assertEqual(self.client.post("/api/events/ingest",headers=headers,json=self.payload()).status_code,401)

    def test_ingest_rejects_malformed_and_forged_metadata(self):
        sensor=self.register("local","local")
        headers={"Authorization":"Bearer "+sensor["token"]}
        p=self.payload();p["events"][0]["mode"]="cloud"
        self.assertEqual(self.client.post("/api/events/ingest",headers=headers,json=p).status_code,422)
        p=self.payload();p["events"][0]["source_ip"]="invalid"
        self.assertEqual(self.client.post("/api/events/ingest",headers=headers,json=p).status_code,422)

    def test_local_import_and_legacy_data(self):
        path=Path(self.temp.name)/"local.jsonl"
        path.write_text(json.dumps({"src_host":"192.0.2.2","utc_time":datetime.now(timezone.utc).isoformat()})+"\n")
        with patch.dict(os.environ,{"OPENCANARY_LOG_FILE":str(path)}):
            self.assertEqual(self.client.post("/api/events/import-local",headers=self.headers()).status_code,409)
            self.assertEqual(self.client.post("/api/events/import-local",headers=self.headers(mode="local")).json()["inserted"],1)
            self.assertEqual(self.client.post("/api/events/import-local",headers=self.headers(mode="local")).json()["inserted"],0)
        self.assertEqual(self.client.get("/api/events",headers=self.headers(mode="local")).json()[0]["source_ip"],"192.0.2.2")

    def test_authenticated_stream_snapshot(self):
        self.client.post("/api/simulation/generate",headers=self.headers(),json={"count":3})
        self.assertEqual(self.client.get("/api/stream?once=true").status_code,401)
        response=self.client.get("/api/stream?once=true",headers=self.headers())
        self.assertEqual(response.status_code,200)
        self.assertIn('"mode": "simulation", "count": 3',response.text)

    def test_no_live_actions_from_simulation(self):
        with patch.object(main,"run_script") as run:
            for endpoint in ("block","reset","correlate"):
                response=self.client.post("/api/"+endpoint,headers=self.headers())
                self.assertIn(response.status_code,(409,503))
            self.assertEqual(self.client.get("/api/threats/192.0.2.2/status",headers=self.headers()).status_code,409)
            run.assert_not_called()

if __name__=="__main__":
    unittest.main()
