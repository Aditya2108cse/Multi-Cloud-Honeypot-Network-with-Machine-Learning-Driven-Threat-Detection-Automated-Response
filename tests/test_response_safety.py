"""Offline regression tests: every cloud command is mocked."""
import contextlib
import io
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import common
import multicloud_block_status as status_cli
with patch.object(common, "get_logger"):
    import block_attacker as blocker
from backend import main as api
from fastapi import HTTPException


IP = "192.0.2.10"


def result(stdout="", returncode=0, stderr=""):
    return subprocess.CompletedProcess([], returncode, stdout, stderr)


class ResponseSafetyTests(unittest.TestCase):
    def test_not_blocked_is_not_positive(self):
        output = f"AWS:   {IP}/32 NOT BLOCKED (pl=test)\nAzure: {IP}/32 BLOCKED (rule=test)\nGCP:   {IP}/32 UNKNOWN (query failed)"
        with patch.object(api, "run_script", return_value=result(output)):
            self.assertEqual(api.get_block_status(IP), {
                "ip": IP, "aws": "NOT_BLOCKED", "azure": "BLOCKED", "gcp": "UNKNOWN"
            })

    def test_missing_and_failed_provider_output_stays_unknown(self):
        for response in (result("no result"), result(f"AWS: {IP}/32 BLOCKED", 1)):
            with patch.object(api, "run_script", return_value=response):
                self.assertEqual(api.get_block_status(IP)["aws"], "UNKNOWN")

    def test_invalid_ip_never_invokes_script(self):
        with patch.object(api, "run_script") as run:
            with self.assertRaises(HTTPException) as error:
                api.get_block_status("invalid")
            self.assertEqual(error.exception.status_code, 422)
            run.assert_not_called()

    def test_azure_dry_run_never_invokes_cli_or_login(self):
        with patch.object(blocker, "run") as run, \
             patch.object(blocker, "run_json") as run_json, \
             patch.object(blocker, "azure_login_if_needed") as login:
            blocker.azure_ensure_and_append("az", IP, dry_run=True)
            run.assert_not_called()
            run_json.assert_not_called()
            login.assert_not_called()

    def test_aws_status_query_failure_is_unknown(self):
        with patch.dict(os.environ, {"AWS_REGION": "test", "AWS_PL_ID": "test"}), \
             patch.object(status_cli, "run", return_value=result(returncode=1)), \
             contextlib.redirect_stdout(io.StringIO()) as out:
            status_cli.check_aws("aws", IP)
            self.assertIn("UNKNOWN", out.getvalue())

    def test_azure_status_query_failure_is_unknown(self):
        with patch.dict(os.environ, {"AZURE_RG": "test", "AZURE_NSG": "test"}), \
             patch.object(status_cli, "run", return_value=result(returncode=1)), \
             contextlib.redirect_stdout(io.StringIO()) as out:
            status_cli.check_azure("az", IP)
            self.assertIn("UNKNOWN", out.getvalue())

    def test_gcp_status_query_failure_is_unknown(self):
        with patch.dict(os.environ, {"GCP_PROJECT_ID": "test"}), \
             patch.object(status_cli, "run", return_value=result(returncode=1)), \
             contextlib.redirect_stdout(io.StringIO()) as out:
            status_cli.check_gcp("gcloud", IP)
            self.assertIn("UNKNOWN", out.getvalue())

    def test_aws_success_distinguishes_exact_cidr_from_absence(self):
        with patch.dict(os.environ, {"AWS_REGION": "test", "AWS_PL_ID": "test"}):
            for output, expected in ((f"{IP}/32", "BLOCKED"), ("", "NOT BLOCKED")):
                with patch.object(status_cli, "run", return_value=result(output)), \
                     contextlib.redirect_stdout(io.StringIO()) as out:
                    status_cli.check_aws("aws", IP)
                    self.assertEqual(out.getvalue().split("/32 ")[1].split(" (")[0], expected)


if __name__ == "__main__":
    unittest.main()
