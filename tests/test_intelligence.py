import unittest
from backend.intelligence import normalize,HISTORY

class IntelligenceTests(unittest.TestCase):
    def test_catalog_validation(self):
        sample={"count":1,"vulnerabilities":[{"cveID":"CVE-2024-1234","dateAdded":"2024-01-01","product":"Sample"}]}
        self.assertEqual(normalize(sample)[0]["product"],"Sample")
        sample["count"]=2
        with self.assertRaises(ValueError):normalize(sample)
    def test_history_has_provenance(self):
        self.assertTrue(all(x["source"].startswith("https://") and x["prevention"] and x["origin"] for x in HISTORY))
