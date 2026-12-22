import sys
import unittest

from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(ROOT / "03-scripts"))

from toolchain_profiles import select_profile


class ToolchainProfileTests(unittest.TestCase):

    def select(self, system, machine):
        with patch("platform.system", return_value=system):
            with patch("platform.machine", return_value=machine):
                return select_profile()

    def test_macos_arm64(self):
        profile, tools, baseline = self.select("Darwin", "arm64")

        self.assertEqual(profile, "macos-arm64")
        self.assertEqual(len(tools), 15)
        self.assertIn("colima", tools)
        self.assertIn("docker", tools)
        self.assertEqual(
            baseline,
            ROOT / "05-config" / "toolchain-baseline.json",
        )

    def test_linux_arm64(self):
        for architecture in ("aarch64", "arm64"):
            with self.subTest(architecture=architecture):
                profile, tools, baseline = self.select(
                    "Linux", architecture
                )

                self.assertEqual(profile, "linux-arm64-source")

                self.assertEqual(
                    set(tools),
                    {
                        "git", "python3", "jq",
                        "noir", "opengrep", "trivy",
                        "gitleaks", "shellcheck", "shfmt",
                    },
                )

                self.assertNotIn("colima", tools)

                self.assertEqual(
                    baseline,
                    ROOT / "engagements" / "framework-audit"
                    / "toolchain-linux-arm64-source.json",
                )

    def test_unsupported_platform(self):
        with self.assertRaises(SystemExit):
            self.select("Windows", "AMD64")

    def test_unsupported_architecture(self):
        with self.assertRaises(SystemExit):
            self.select("Linux", "x86_64")


if __name__ == "__main__":
    unittest.main()
