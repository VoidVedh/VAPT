#!/usr/bin/env python3

import hashlib
import json
import platform
import shutil
import subprocess

from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

TOOLS = {
    "git": ["git", "--version"],
    "python3": ["python3", "--version"],
    "jq": ["jq", "--version"],
    "noir": ["noir", "--version"],
    "opengrep": ["opengrep", "--version"],
    "trivy": ["trivy", "--version"],
    "gitleaks": ["gitleaks", "version"],
    "docker": ["docker", "--version"],
    "colima": ["colima", "version"],
    "node": ["node", "--version"],
    "npm": ["npm", "--version"],
    "php": ["php", "--version"],
    "composer": ["composer", "--version"],
    "shellcheck": ["shellcheck", "--version"],
    "shfmt": ["shfmt", "--version"]
}


def checksum(path):
    digest = hashlib.sha256()

    with open(path, "rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)

    return digest.hexdigest()


inventory = {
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

output = ROOT / "05-config" / "toolchain-baseline.json"
output.parent.mkdir(parents=True, exist_ok=True)

output.write_text(
    json.dumps(inventory, indent=2) + "\n",
    encoding="utf-8"
)

print("[PASS] Toolchain baseline generated.")
