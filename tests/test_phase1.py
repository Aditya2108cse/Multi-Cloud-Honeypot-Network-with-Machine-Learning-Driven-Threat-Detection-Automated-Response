"""Offline API and correlation regression tests; no cloud CLI calls."""
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from backend import main as api
from backend import security
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import correlate_alerts
import reset_all_blocks


class StabilizationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.log = root / "events.jsonl"
        self.export = root / "export.tsv"
        self.env = patch.dict(os.environ, {"OPENCANARY_LOG_FILE": str(self.log),
                                            "EXPORT_FILE": str(self.export),
                                            "SENTINEL_DB_PATH": str(root / "test.sqlite3"),
                                            "SENTINEL_DATABASE_URL": ""})
        self.env.start()
        self.addCleanup(self.env.stop)
        self.config = patch.object(api, "CONFIG_FILE", root / "config")
        self.config.start()
        self.addCleanup(self.config.stop)
        self.client = TestClient(api.app)
        security.create_user("phase1admin", "test-password-only", "admin")
        self.token = security.login("phase1admin", "test-password-only")["access_token"]
        self.client.headers["Authorization"] = "Bearer " + self.token

    def test_missing_sources_not_fake_metrics(self):
        result = self.client.get("/api/kpi").json()
        self.assertTrue(all(value is None for value in result.values()))
        self.assertEqual(self.client.get("/api/chart-data").json(), [])

    def test_empty_sources_show_zero(self):
        self.log.touch()
        self.export.touch()
        result = self.client.get("/api/kpi").json()
        self.assertEqual(result["total_alerts"], 0)
        self.assertEqual(result["correlated_threats"], 0)
        self.assertIsNone(result["blocked_ips"])

    def test_real_log_and_timestamp_buckets(self):
        now = datetime.now(timezone.utc)
        rows = [dict(src_host="192.0.2.5", utc_time=now.isoformat()),
                dict(src_host="192.0.2.5", utc_time=(now - timedelta(days=2)).isoformat()),
                dict(src_host="192.0.2.6"), ["not an object"]]
        self.log.write_text("\n".join(json.dumps(row) for row in rows) + "\ninvalid")
        self.assertEqual(self.client.get("/api/kpi").json()["total_alerts"], 3)
        self.assertEqual(sum(r["alerts"] for r in self.client.get("/api/chart-data?hours=24").json()), 1)
        self.assertEqual(self.client.get("/api/top-attackers").json()[0], {"ip": "192.0.2.5", "count": 2})
        alerts = self.client.get("/api/alerts").json()
        self.assertIsNone(alerts[0]["time"])
        self.assertEqual(alerts[0]["severity"], "Unclassified")

    def test_tsv_has_no_invented_metadata(self):
        self.export.write_text("192.0.2.1\tAWS\ninvalid\tGCP\n192.0.2.1\tAWS\n")
        self.assertEqual(self.client.get("/api/threats").json(), [
            {"ip": "192.0.2.1", "cloud": "AWS", "timestamp": None, "event_count": None}])

    def test_unauthorized_and_live_operations_do_not_invoke_scripts(self):
        with patch.object(api, "run_script") as run:
            unauthenticated = TestClient(api.app)
            for endpoint in ("block", "reset", "correlate"):
                self.assertEqual(unauthenticated.post("/api/" + endpoint).status_code, 401)
            headers = {"Authorization": "Bearer " + self.token}
            for endpoint in ("block", "reset"):
                self.assertEqual(self.client.post("/api/" + endpoint, headers=headers).status_code, 503)
            self.assertEqual(self.client.put("/api/config", json={}, headers=headers).status_code, 503)
            run.assert_not_called()

    def test_correlation_skips_invalid_stale_and_missing_timestamps(self):
        now = datetime.now(timezone.utc)
        rows = [dict(src_host="192.0.2.5", utc_time=now.isoformat())] * 2
        rows += [dict(src_host="192.0.2.6"), dict(src_host="192.0.2.6"),
                 dict(src_host="bad", utc_time=now.isoformat()),
                 dict(src_host="192.0.2.8", utc_time=(now + timedelta(days=1)).isoformat())]
        self.log.write_text("\n".join(json.dumps(r) for r in rows))
        self.assertEqual(correlate_alerts.correlate(self.log, 15, 2), ["192.0.2.5"])

    def test_dry_run_correlation_does_not_create_folders(self):
        target = Path(self.temp.name) / "missing" / "export"
        correlate_alerts.write_export(["192.0.2.5"], target, "Local", True)
        self.assertFalse(target.parent.exists())

    def test_bulk_reset_requires_opt_in(self):
        with patch.dict(os.environ, {"SENTINEL_ALLOW_BULK_RESET": "0", "DRY_RUN": "0"}), \
             patch.object(reset_all_blocks, "load_conf"), patch.object(reset_all_blocks, "which") as which:
            self.assertEqual(reset_all_blocks.main(), 2)
            which.assert_not_called()


if __name__ == "__main__":
    unittest.main()
