#!/usr/bin/env python3

import argparse
import hashlib
import os
import json
import platform
import shutil
import subprocess

from datetime import datetime, timezone
from pathlib import Path
from toolchain_profiles import select_profile

ROOT = Path(__file__).resolve().parents[1]

PROFILE, TOOLS, output = select_profile()


def checksum(path):
    digest = hashlib.sha256()

    with open(path, "rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)

    return digest.hexdigest()


parser = argparse.ArgumentParser()
parser.add_argument("--replace", action="store_true")
args = parser.parse_args()
os.umask(0o077)

inventory = {
    "profile": PROFILE,
    "schema_version": 1,
    "generated_utc": datetime.now(timezone.utc).isoformat(),
    "platform": platform.system(),
    "architecture": platform.machine(),
    "tools": {}
}

failed = 0

for name, command in TOOLS.items():
    executable = shutil.which(command[0])

    if not executable:
        print(f"[FAIL] {name} not installed.")
        failed += 1
        continue

    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            check=True,
            timeout=30
        )

        lines = (
            result.stdout or result.stderr
        ).strip().splitlines()

        version = lines[0] if lines else "unknown"

        if name == "shellcheck":
            version = next(
                (line for line in lines
                 if line.startswith("version:")),
                version
            )

        inventory["tools"][name] = {
            "version": version,
            "executable_sha256": checksum(
                Path(executable).resolve()
            )
        }

        print(f"[PASS] {name}: {version}")

    except (OSError, subprocess.SubprocessError):
        print(f"[FAIL] Unable to record {name}.")
        failed += 1

if failed:
    raise SystemExit(
        f"[ERROR] {failed} tool checks failed. Inventory not written."
    )

output.parent.mkdir(parents=True, exist_ok=True)

try:
    with output.open(
        "w" if args.replace else "x",
        encoding="utf-8"
    ) as file:
        json.dump(inventory, file, indent=2)
        file.write("\n")
except FileExistsError:
    raise SystemExit(
        "[ERROR] Baseline already exists. "
        "Review before using --replace."
    )

print("[PASS] Toolchain baseline generated.")
