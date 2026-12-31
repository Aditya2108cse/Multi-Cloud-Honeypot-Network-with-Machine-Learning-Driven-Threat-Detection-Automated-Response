import json,os,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from datetime import datetime,timezone
from fastapi.testclient import TestClient
from backend import main,security
from backend.exercise import scenario_events
from backend.intelligence import HISTORY
from backend.storage import db
from backend.workspace import insert_event,iso,utcnow

class StudioTests(unittest.TestCase):
    def test_seed_and_documentation_ranges(self):
        now=datetime.now(timezone.utc)
        a=scenario_events(80,"mixed",now,12)
        self.assertEqual(a,scenario_events(80,"mixed",now,12))
        self.assertNotEqual(a,scenario_events(80,"mixed",now,13))
        self.assertEqual(len(a),80)
        self.assertTrue(all(x[1].startswith(("192.0.2.","198.51.100.","203.0.113.")) and x[4]<=now for x in a))
        self.assertGreater(len({x[3] for x in a}),3)
    def test_exercise_dashboard_and_report_provenance(self):
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{"SENTINEL_DB_PATH":str(Path(d)/"test.db"),"SENTINEL_DATABASE_URL":""}):
            security.create_user("studio_admin","test-password-123","admin")
            token=security.login("studio_admin","test-password-123")["access_token"]
            def headers(mode):return {"Authorization":"Bearer "+token,"X-Sentinel-Mode":mode}
            c=TestClient(main.app)
            self.assertEqual(c.post("/api/simulation/generate",headers=headers("cloud"),json={"count":80}).status_code,409)
            self.assertEqual(c.post("/api/simulation/generate",headers=headers("simulation"),json={"count":80,"scenario":"credential","seed":21}).json()["inserted"],80)
            r=c.get("/api/overview",headers=headers("simulation")).json()
            self.assertEqual(r["events"],80)
            self.assertGreater(r["findings"],0)
            self.assertEqual(sum(x["events"] for x in r["timeline"]),80)
            self.assertEqual(sum(x["count"] for x in r["providers"]),80)
            report=c.get("/api/report-data",headers=headers("simulation")).json()
            self.assertEqual(len(report["events"]),80)
            self.assertTrue(all(x["mode"]=="simulation" for x in report["events"]))
            self.assertEqual(c.get("/api/overview",headers=headers("local")).json()["events"],0)
            self.assertEqual(c.get("/api/report-data",headers=headers("cloud")).json()["events"],[])
            self.assertEqual(c.get("/api/overview").status_code,401)
    def test_map_records_have_coordinates_and_sources(self):
        self.assertGreaterEqual(len(HISTORY),10)
        self.assertTrue(all(-90<=c["lat"]<=90 and -180<=c["lon"]<=180 and c["source"].startswith("https://") for c in HISTORY))

    def test_review_notes_are_mode_scoped_and_audited(self):
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{"SENTINEL_DB_PATH":str(Path(d)/"test.db"),"SENTINEL_DATABASE_URL":""}):
            security.create_user("notes_admin","test-password-123","admin")
            security.create_user("notes_viewer","test-password-123","viewer")
            token=security.login("notes_admin","test-password-123")["access_token"]
            viewer=security.login("notes_viewer","test-password-123")["access_token"]
            def h(mode,t=token):return {"Authorization":"Bearer "+t,"X-Sentinel-Mode":mode}
            c=TestClient(main.app);body={"network":"192.0.2.0/24","note":"Authorized test network"}
            self.assertEqual(c.post("/api/review-exceptions",headers=h("simulation",viewer),json=body).status_code,403)
            r=c.post("/api/review-exceptions",headers=h("simulation"),json=body)
            self.assertEqual(r.status_code,201)
            self.assertEqual(c.get("/api/review-exceptions",headers=h("cloud")).json(),[])
            self.assertEqual(c.get("/api/review-exceptions",headers=h("simulation")).json()[0]["network"],"192.0.2.0/24")
            self.assertEqual(c.post("/api/review-exceptions/"+r.json()["id"]+"/remove",headers=h("local")).status_code,404)
            self.assertEqual(c.post("/api/review-exceptions/"+r.json()["id"]+"/remove",headers=h("simulation")).status_code,200)
            self.assertEqual(len(c.get("/api/audit",headers=h("simulation")).json()),2)
