#!/usr/bin/env bash

set -euo pipefail
umask 077

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

git check-ignore -q engagements/framework-audit/check.json || {
    echo "[FAIL] Test output directory is not ignored."
    exit 1
}

mkdir -p engagements/framework-audit/gitleaks-fixture-tests

RUN="$(mktemp -d \
    engagements/framework-audit/gitleaks-fixture-tests/run-XXXXXX)"

mkdir -p "$RUN/input"

printf '%s\n' "VAPT_FIXTURE_TESTMARK_SAMPLE" \
    > "$RUN/input/positive.txt"

printf '%s\n' "Ordinary demonstration text" \
    > "$RUN/input/negative.txt"

RC=0

gitleaks dir "$RUN/input" \
    --config 06-tests/fixtures/gitleaks/fixture-rules.toml \
    --redact=100 \
    --exit-code 10 \
    --report-format json \
    --report-path "$RUN/results.json" \
    > "$RUN/scan.log" 2>&1 || RC=$?

if [[ "$RC" -ne 10 ]]; then
    echo "[FAIL] Unexpected scanner exit code: $RC"
    echo "[INFO] Log: $RUN/scan.log"
    exit 1
fi

if jq -e '
    type == "array"
    and length == 1
    and .[0].RuleID == "vapt-fixture-marker"
    and (.[0].File | split("/") | last) == "positive.txt"
' "$RUN/results.json" >/dev/null; then
    echo "[PASS] Synthetic marker detected."
    echo "[PASS] Negative fixture not flagged."
    echo "[PASS] Expected exit code confirmed."
else
    echo "[FAIL] Unexpected fixture results."
    exit 1
fi

echo "[PASS] Gitleaks regression test completed."
echo "[INFO] Results: $RUN"
