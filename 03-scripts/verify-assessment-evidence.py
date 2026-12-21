#!/usr/bin/env python3

import argparse
import hashlib
import json

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

parser = argparse.ArgumentParser()
parser.add_argument("--run-dir", required=True, type=Path)
args = parser.parse_args()

run_dir = args.run_dir.resolve()

if not run_dir.is_relative_to(ROOT / "engagements"):
    raise SystemExit("[FAIL] Invalid assessment directory.")

manifest_path = run_dir / "assessment-manifest.json"

try:
    manifest = json.loads(
        manifest_path.read_text(encoding="utf-8")
    )

    if manifest.get("schema_version") != 1:
        raise ValueError("Unsupported manifest schema.")

    if manifest.get("capture_stage") != "post-run":
        raise ValueError("Post-run manifest required.")

    artifacts = manifest["artifacts"]

    if not isinstance(artifacts, list) or not artifacts:
        raise ValueError("No artifacts recorded.")

except (OSError, ValueError, KeyError, AttributeError) as error:
    raise SystemExit(f"[FAIL] Invalid manifest: {error}")


def checksum(path):
    digest = hashlib.sha256()

    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)

    return digest.hexdigest()


passed = 0
failed = 0
seen = set()

for item in artifacts:
    try:
        name = item["file"]
        relative = Path(name)
        path = run_dir / relative

        if (
            relative.is_absolute()
            or ".." in relative.parts
            or not path.resolve().is_relative_to(run_dir)
            or path.resolve() != path
            or name in seen
        ):
            raise ValueError("Invalid artifact path.")

        seen.add(name)

        if not path.is_file():
            raise ValueError("Artifact missing.")

        if path.stat().st_size != item["size_bytes"]:
            raise ValueError("Artifact size changed.")

        if checksum(path) != item["sha256"]:
            raise ValueError("Artifact checksum changed.")

        print(f"[PASS] {name}")
        passed += 1

    except (OSError, ValueError, KeyError, TypeError):
        print("[FAIL] Artifact validation failed.")
        failed += 1

actual = set()

for path in run_dir.rglob("*"):
    if path.is_symlink():
        print("[FAIL] Unexpected symbolic link.")
        failed += 1
        continue

    if path.is_file() and path != manifest_path:
        actual.add(str(path.relative_to(run_dir)))

unexpected = actual - seen

if unexpected:
    print(f"[FAIL] Unexpected artifacts: {len(unexpected)}")
    failed += len(unexpected)

print(f"\nVerified artifacts: {passed}")
print(f"Failed checks: {failed}")

if failed:
    raise SystemExit(1)

print("[PASS] Assessment evidence integrity verified.")
