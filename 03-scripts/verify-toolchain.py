#!/usr/bin/env python3

import argparse
import hashlib
import json
import platform
import re
import shutil

from pathlib import Path
from toolchain_profiles import select_profile

ROOT = Path(__file__).resolve().parents[1]

PROFILE, TOOLS, DEFAULT_BASELINE = select_profile()
REQUIRED = set(TOOLS)


def checksum(path):
    digest = hashlib.sha256()

    with open(path, "rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)

    return digest.hexdigest()


parser = argparse.ArgumentParser()

parser.add_argument(
    "--baseline",
    type=Path,
    default=DEFAULT_BASELINE
)

args = parser.parse_args()

try:
    baseline = json.loads(
        args.baseline.read_text(encoding="utf-8")
    )

    if baseline.get("schema_version") != 1:
        raise ValueError("Unsupported baseline schema.")

    if baseline.get("platform") != platform.system():
        raise ValueError("Host platform does not match baseline.")

    if baseline.get("architecture") != platform.machine():
        raise ValueError("Architecture does not match baseline.")

    legacy_macos = (
        PROFILE == "macos-arm64"
        and "profile" not in baseline
    )

    if baseline.get("profile") != PROFILE and not legacy_macos:
        raise ValueError("Baseline profile mismatch.")

    tools = baseline["tools"]

    if not isinstance(tools, dict) or set(tools) != REQUIRED:
        raise ValueError("Baseline tool inventory is incomplete.")

except (OSError, ValueError, KeyError, AttributeError) as error:
    raise SystemExit(f"[FAIL] Invalid toolchain baseline: {error}")

passed = 0
failed = 0

for name, details in sorted(tools.items()):
    executable = shutil.which(name)

    if not executable:
        print(f"[FAIL] {name}: executable missing.")
        failed += 1
        continue

    try:
        expected = details["executable_sha256"]

        if not isinstance(expected, str) or not re.fullmatch(
            r"[a-f0-9]{64}", expected
        ):
            raise ValueError("Invalid expected checksum.")

        actual = checksum(Path(executable).resolve())

        if actual != expected:
            print(f"[FAIL] {name}: checksum changed.")
            failed += 1
        else:
            print(f"[PASS] {name}: checksum verified.")
            passed += 1

    except (OSError, ValueError, KeyError, TypeError):
        print(f"[FAIL] {name}: verification failed.")
        failed += 1

print(f"\nVerified tools: {passed}")
print(f"Failed tools: {failed}")

if failed:
    raise SystemExit(1)

print("[PASS] Toolchain baseline verified.")
