#!/usr/bin/env bash

set -euo pipefail
umask 077

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

git check-ignore -q engagements/framework-audit/check.json || {
    echo "[FAIL] Test destination is not ignored."
    exit 1
}

mkdir -p engagements/framework-audit/evidence-integrity-tests

RUN="$(mktemp -d \
    "$ROOT/engagements/framework-audit/evidence-integrity-tests/run-XXXXXX")"

FIXTURE="$RUN/fixture"

mkdir -p "$FIXTURE"

python3 - "$FIXTURE" <<'PY'
import hashlib
import json
import sys
from pathlib import Path

folder = Path(sys.argv[1])
report = folder / "report.txt"

report.write_text("original\n", encoding="utf-8")

manifest = {
    "schema_version": 1,
    "capture_stage": "post-run",
    "artifacts": [{
        "file": "report.txt",
        "size_bytes": report.stat().st_size,
        "sha256": hashlib.sha256(report.read_bytes()).hexdigest()
    }]
}

(folder / "assessment-manifest.json").write_text(
    json.dumps(manifest, indent=2),
    encoding="utf-8"
)
PY

verify() {
    python3 "$ROOT/03-scripts/verify-assessment-evidence.py" \
        --run-dir "$FIXTURE"
}

expect_rejection() {
    local name="$1"
    local rc=0

    verify > "$RUN/$name.log" 2>&1 || rc=$?

    if [[ "$rc" -ne 1 ]]; then
        echo "[FAIL] Unexpected result: $name"
        exit 1
    fi

    echo "[PASS] Detected: $name"
}

verify > "$RUN/original.log"
echo "[PASS] Original evidence accepted."

printf 'modified\n' > "$FIXTURE/report.txt"
expect_rejection modified-artifact

rm "$FIXTURE/report.txt"
expect_rejection missing-artifact

printf 'original\n' > "$FIXTURE/report.txt"

touch "$FIXTURE/unexpected.txt"
expect_rejection unexpected-artifact

rm "$FIXTURE/unexpected.txt"

verify > "$RUN/restored.log"
echo "[PASS] Restored evidence accepted."

echo "[PASS] Evidence integrity regression completed."
