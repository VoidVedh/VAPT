#!/usr/bin/env python3

import argparse
import hashlib
import json
import subprocess

from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

parser = argparse.ArgumentParser()
parser.add_argument("--source", required=True, type=Path)
parser.add_argument("--run-dir", required=True, type=Path)
parser.add_argument(
    "--stage",
    choices=["pre-run", "post-run"],
    default="post-run"
)

args = parser.parse_args()

source = args.source.resolve()
run_dir = args.run_dir.resolve()

if not source.is_dir():
    raise SystemExit("[ERROR] Source directory does not exist.")

if not run_dir.is_dir():
    raise SystemExit("[ERROR] Assessment directory does not exist.")

if not run_dir.is_relative_to(ROOT / "engagements"):
    raise SystemExit("[ERROR] Assessment must be inside engagements/.")


def checksum(path):
    digest = hashlib.sha256()

    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)

    return digest.hexdigest()


def git_snapshot(directory):
    def git(*arguments):
        return subprocess.check_output(
            ["git", "-C", str(directory), *arguments],
            text=True,
            stderr=subprocess.DEVNULL
        ).strip()

    try:
        repo = Path(git("rev-parse", "--show-toplevel")).resolve()

        if repo != directory:
            return {"commit": None, "dirty": None}

        return {
            "commit": git("rev-parse", "HEAD"),
            "dirty": bool(git("status", "--porcelain"))
        }

    except subprocess.CalledProcessError:
        return {"commit": None, "dirty": None}


manifest = {
    "schema_version": 1,
    "captured_utc": datetime.now(timezone.utc).isoformat(),
    "capture_stage": args.stage,
    "assessment": run_dir.name,
    "source": {
        "name": source.name,
        **git_snapshot(source)
    },
    "framework": git_snapshot(ROOT),
    "configuration": {},
    "artifacts": []
}

for filename in [
    "toolchain-baseline.json",
    "container-images.json"
]:
    config = ROOT / "05-config" / filename

    if not config.is_file():
        raise SystemExit(f"[ERROR] Missing configuration: {filename}")

    manifest["configuration"][filename] = {
        "sha256": checksum(config),
        "recorded_values": json.loads(
            config.read_text(encoding="utf-8")
        )
    }

for path in sorted(run_dir.rglob("*")):
    if path.is_symlink() or not path.is_file():
        continue

    if path.name == "assessment-manifest.json":
        continue

    manifest["artifacts"].append({
        "file": str(path.relative_to(run_dir)),
        "size_bytes": path.stat().st_size,
        "sha256": checksum(path)
    })

output = run_dir / (
    "assessment-manifest.pre.json"
    if args.stage == "pre-run"
    else "assessment-manifest.json"
)

with output.open("x", encoding="utf-8") as file:
    json.dump(manifest, file, indent=2)
    file.write("\n")

output.chmod(0o600)

print("[PASS] Assessment manifest generated.")
print(f"[INFO] Artifacts recorded: {len(manifest['artifacts'])}")
print(f"[INFO] Manifest: {output}")
