#!/usr/bin/env python3

import argparse
import hashlib
import json
import subprocess

from datetime import datetime, timezone
from pathlib import Path
from toolchain_profiles import select_profile

ROOT = Path(__file__).resolve().parents[1]

parser = argparse.ArgumentParser()
parser.add_argument("--source", required=True, type=Path)
parser.add_argument("--run-dir", required=True, type=Path)
parser.add_argument(
    "--stage",
    choices=["pre-run", "post-run"],
    default="post-run"
)

parser.add_argument(
    "--mode",
    choices=["source", "baseline-dast"],
    default="source",
)

args = parser.parse_args()

profile, _, baseline_path = select_profile()

if args.mode == "baseline-dast" and profile != "macos-arm64":
    raise SystemExit(
        "[ERROR] DAST is not supported by this profile."
    )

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
    "execution_profile": profile,
    "assessment_mode": args.mode,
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

configs = {
    "toolchain-baseline.json": baseline_path,
    "sast-ruleset.json": ROOT / "05-config" / "sast-ruleset.json",
}

if args.mode == "baseline-dast":
    configs["container-images.json"] = (
        ROOT / "05-config" / "container-images.json"
    )

for filename, config in configs.items():
    if not config.is_file():
        raise SystemExit(
            f"[ERROR] Missing configuration: {config}"
        )

    content = config.read_bytes()

    manifest["configuration"][filename] = {
        "path": str(config.relative_to(ROOT)),
        "sha256": hashlib.sha256(content).hexdigest(),
        "recorded_values": json.loads(content),
    }

# Reject configuration drift during an assessment.

pre_path = run_dir / "assessment-manifest.pre.json"

if args.stage == "post-run" and pre_path.is_file():
    pre_manifest = json.loads(
        pre_path.read_text(encoding="utf-8")
    )

    for field in (
        "execution_profile",
        "assessment_mode",
        "configuration",
    ):
        if pre_manifest.get(field) != manifest.get(field):
            raise SystemExit(
                f"[ERROR] Assessment configuration changed: {field}"
            )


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
