#!/usr/bin/env bash

set -euo pipefail
umask 077

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

git check-ignore -q engagements/framework-audit/check.json || {
    echo "[FAIL] Test output directory is not ignored."
    exit 1
}

mkdir -p engagements/framework-audit/sast-fixture-tests

RUN="$(mktemp -d \
    engagements/framework-audit/sast-fixture-tests/run-XXXXXX)"

REPORT="$RUN/results.json"

echo "[INFO] Running SAST regression fixtures."

opengrep scan \
    --config 06-tests/fixtures/sast/rules/fixture-rules.yml \
    --no-git-ignore \
    --json \
    -o "$REPORT" \
    06-tests/fixtures/sast/php \
    06-tests/fixtures/sast/javascript \
    > "$RUN/scan.log" 2>&1 || {
        echo "[FAIL] Opengrep execution failed."
        echo "[INFO] Log: $RUN/scan.log"
        exit 1
    }

if jq -e '
    (.errors | type) == "array"
    and (.errors | length) == 0
    and (.results | type) == "array"
    and (.results | length) == 2
    and any(.results[];
        (.check_id | endswith("fixture-php-direct-eval"))
        and (.path | endswith("/php/positive.php"))
    )
    and any(.results[];
        (.check_id | endswith("fixture-js-direct-eval"))
        and (.path | endswith("/javascript/positive.js"))
    )
' "$REPORT" >/dev/null; then
    echo "[PASS] PHP fixture detection verified."
    echo "[PASS] JavaScript fixture detection verified."
    echo "[PASS] No unexpected findings."
    echo "[PASS] No analysis errors."
else
    echo "[FAIL] Unexpected SAST fixture results."
    echo "[INFO] Report: $REPORT"
    exit 1
fi

echo "[PASS] SAST regression tests completed."
echo "[INFO] Results: $RUN"
