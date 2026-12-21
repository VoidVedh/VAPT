import hashlib
import json
import subprocess
import sys
import tempfile
import unittest

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REDACTOR = ROOT / "03-scripts" / "redact-evidence.py"
BASE = ROOT / "engagements/framework-audit/redaction-tests"


class EvidenceRedactionTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        subprocess.run(
            [
                "git", "-C", str(ROOT),
                "check-ignore", "-q",
                "engagements/framework-audit/check.json"
            ],
            check=True
        )

        BASE.mkdir(parents=True, exist_ok=True)

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir=BASE)
        self.addCleanup(self.temp.cleanup)

        self.folder = Path(self.temp.name)
        self.source = self.folder / "original.json"
        self.output = self.folder / "redacted.json"

        self.fixture = {
            "status": "success",
            "count": 3,
            "password": "DEMO_PASSWORD",
            "api_key": "DEMO_KEY",
            "headers": [
                {
                    "name": "Authorization",
                    "value": "Bearer DEMO_ONLY"
                },
                {
                    "name": "Cookie",
                    "value": "session=DEMO_COOKIE"
                }
            ],
            "message": "Contact learner@example.test",
            "url": "/api/example?token=DEMO_TOKEN",
            "body": {"sample": "DEMO_BODY"}
        }

        self.source.write_text(
            json.dumps(self.fixture),
            encoding="utf-8"
        )

    def run_redactor(self, destination=None):
        return subprocess.run(
            [
                sys.executable,
                str(REDACTOR),
                "--input", str(self.source),
                "--output", str(destination or self.output)
            ],
            capture_output=True,
            text=True
        )

    def sanitized(self):
        result = self.run_redactor()
        self.assertEqual(result.returncode, 0)
        return json.loads(self.output.read_text())

    def test_sensitive_fields(self):
        data = self.sanitized()
        self.assertEqual(data["password"], "[REDACTED]")
        self.assertEqual(data["api_key"], "[REDACTED]")
        self.assertEqual(data["body"], "[REDACTED]")

    def test_sensitive_headers(self):
        data = self.sanitized()

        for header in data["headers"]:
            self.assertEqual(header["value"], "[REDACTED]")

    def test_email_and_query_token(self):
        data = self.sanitized()
        self.assertNotIn(
            "learner@example.test", data["message"]
        )
        self.assertNotIn("DEMO_TOKEN", data["url"])

    def test_original_preserved(self):
        before = hashlib.sha256(
            self.source.read_bytes()
        ).hexdigest()

        data = self.sanitized()

        after = hashlib.sha256(
            self.source.read_bytes()
        ).hexdigest()

        self.assertEqual(before, after)
        self.assertEqual(data["status"], "success")
        self.assertEqual(data["count"], 3)

    def test_original_overwrite_rejected(self):
        result = self.run_redactor(self.source)
        self.assertNotEqual(result.returncode, 0)

    def test_sealed_run_rejected(self):
        (self.folder / "assessment-manifest.json").write_text("{}")
        result = self.run_redactor()
        self.assertNotEqual(result.returncode, 0)

    def test_outside_destination_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            destination = Path(folder) / "output.json"

            result = self.run_redactor(destination)

            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(destination.exists())

    def test_invalid_json_rejected(self):
        self.source.write_text("{invalid", encoding="utf-8")
        result = self.run_redactor()
        self.assertNotEqual(result.returncode, 0)


if __name__ == "__main__":
    unittest.main()
