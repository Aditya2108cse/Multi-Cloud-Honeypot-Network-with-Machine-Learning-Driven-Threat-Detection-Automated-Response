"""Verify normalized sensor transmission without external requests."""
import json
from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from send_sensor_events import normalize, NoRedirect

class SensorSenderTests(unittest.TestCase):
    def test_normalization_does_not_transmit_payload(self):
        raw=json.dumps({"src_host":"192.0.2.1","dst_port":22,"utc_time":"2026-01-01 12:00:00",
                        "logdata":{"PASSWORD":"secret","USERNAME":"private"}})
        result=normalize(raw,"id-1")
        self.assertEqual(result["service"],"ssh")
        self.assertEqual(result["source_ip"],"192.0.2.1")
        self.assertNotIn("secret",json.dumps(result))
        self.assertNotIn("private",json.dumps(result))

    def test_malformed_records_and_redirects(self):
        self.assertIsNone(normalize("invalid","id-1"))
        self.assertIsNone(normalize('{"src_host":"invalid"}',"id-1"))
        self.assertIsNone(NoRedirect().redirect_request(None,None,302,"",{},"https://example.invalid"))

if __name__=="__main__":
    unittest.main()
