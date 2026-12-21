import json
import subprocess
import sys
import tempfile
import unittest

from datetime import datetime, timedelta, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
VALIDATOR = ROOT / "03-scripts" / "validate-scope.py"


class ScopeValidatorTests(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)

        self.scope_path = Path(self.temp_dir.name) / "scope.json"

        self.scope = {
            "schema_version": 1,
            "engagement_id": "synthetic-fixture",
            "environment": "lab",
            "authorization": {
                "approved": True,
                "approval_reference": "fixture-only",
                "expires_at": (
                    datetime.now(timezone.utc)
                    + timedelta(hours=1)
                ).isoformat()
            },
            "allowed_origins": [
                "http://juice-shop:3000"
            ],
            "allowed_assessment_modes": ["baseline"],
            "allow_cross_origin_redirects": False
        }

    def run_validator(
        self,
        target="http://juice-shop:3000",
        mode="baseline"
    ):
        self.scope_path.write_text(
            json.dumps(self.scope),
            encoding="utf-8"
        )

        return subprocess.run(
            [
                sys.executable,
                str(VALIDATOR),
                "--scope", str(self.scope_path),
                "--target", target,
                "--mode", mode
            ],
            capture_output=True,
            text=True
        )

    def test_approved_lab(self):
        self.assertEqual(self.run_validator().returncode, 0)

    def test_unapproved_assessment(self):
        self.scope["authorization"]["approved"] = False
        self.assertEqual(self.run_validator().returncode, 2)

    def test_expired_authorization(self):
        self.scope["authorization"]["expires_at"] = (
            datetime.now(timezone.utc)
            - timedelta(hours=1)
        ).isoformat()
        self.assertEqual(self.run_validator().returncode, 2)

    def test_out_of_scope_target(self):
        result = self.run_validator(
            target="https://example.invalid"
        )
        self.assertEqual(result.returncode, 2)

    def test_remote_origin_in_allowlist(self):
        self.scope["allowed_origins"].append(
            "https://example.invalid"
        )
        self.assertEqual(self.run_validator().returncode, 2)

    def test_unsupported_mode(self):
        self.assertEqual(
            self.run_validator(mode="unsupported").returncode,
            2
        )

    def test_non_lab_environment(self):
        self.scope["environment"] = "production"
        self.assertEqual(self.run_validator().returncode, 2)

    def test_missing_approval_reference(self):
        self.scope["authorization"]["approval_reference"] = ""
        self.assertEqual(self.run_validator().returncode, 2)

    def test_empty_allowlist(self):
        self.scope["allowed_origins"] = []
        self.assertEqual(self.run_validator().returncode, 2)

    def test_cross_origin_redirect_policy(self):
        self.scope["allow_cross_origin_redirects"] = True
        self.assertEqual(self.run_validator().returncode, 2)

    def test_invalid_schema_version(self):
        self.scope["schema_version"] = 99
        self.assertEqual(self.run_validator().returncode, 2)

    def test_invalid_expiry(self):
        self.scope["authorization"]["expires_at"] = "invalid"
        self.assertEqual(self.run_validator().returncode, 2)


    def run_raw_validator(self, raw):
        self.scope_path.write_text(raw, encoding="utf-8")

        return subprocess.run(
            [
                sys.executable,
                str(VALIDATOR),
                "--scope", str(self.scope_path),
                "--target", "http://juice-shop:3000",
                "--mode", "baseline"
            ],
            capture_output=True,
            text=True
        )

    def test_malformed_json(self):
        result = self.run_raw_validator("{invalid")
        self.assertEqual(result.returncode, 2)

    def test_duplicate_json_keys(self):
        result = self.run_raw_validator(
            '{"schema_version": 1, "schema_version": 1}'
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("Duplicate JSON keys", result.stdout)

    def test_nonfinite_json_value(self):
        result = self.run_raw_validator('{"value": NaN}')
        self.assertEqual(result.returncode, 2)
        self.assertIn("non-finite", result.stdout)

    def test_expiry_without_timezone(self):
        self.scope["authorization"]["expires_at"] = (
            datetime.now() + timedelta(hours=1)
        ).isoformat()
        self.assertEqual(self.run_validator().returncode, 2)


if __name__ == "__main__":
    unittest.main()
