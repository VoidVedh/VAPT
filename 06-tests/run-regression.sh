#!/usr/bin/env bash

set -euo pipefail
umask 077

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

git check-ignore -q engagements/framework-audit/check.json || {
    echo "[FAIL] Regression output directory is not ignored."
    exit 1
}

mkdir -p engagements/framework-audit/regression-results

RUN="$(mktemp -d \
    "$ROOT/engagements/framework-audit/regression-results/run-XXXXXX")"

PASSED=0
FAILED=0

printf 'Test\tStatus\tExitCode\n' > "$RUN/status.tsv"

run_test() {
    local name="$1"
    local rc=0

    shift

    echo "[INFO] Executing $name"

    "$@" > "$RUN/$name.log" 2>&1 || rc=$?

    if [[ "$rc" -eq 0 ]]; then
        printf '%s\tPASS\t0\n' "$name" >> "$RUN/status.tsv"
        echo "[PASS] $name"
        PASSED=$((PASSED + 1))
    else
        printf '%s\tFAIL\t%s\n' "$name" "$rc" >> "$RUN/status.tsv"
        echo "[FAIL] $name"
        FAILED=$((FAILED + 1))
    fi
}

run_test repository-policy \
    bash 03-scripts/verify-repo-policy.sh

run_test scope-validator \
    python3 -m unittest discover \
    -s 06-tests -p 'test_scope_validator.py'

run_test sast-fixtures \
    bash 06-tests/test-sast-fixtures.sh

run_test gitleaks-fixtures \
    bash 06-tests/test-gitleaks-fixtures.sh

run_test noir-fixtures \
    bash 06-tests/test-noir-fixtures.sh

run_test trivy-fixtures \
    bash 06-tests/test-trivy-fixtures.sh

run_test toolchain-integrity \
    python3 03-scripts/verify-toolchain.py

run_test evidence-integrity \
    bash 06-tests/test-evidence-integrity.sh

run_test evidence-redaction \
    python3 -m unittest discover \
    -s 06-tests -p 'test_evidence_redaction.py'


echo ""
echo "===================================="
echo "       VAPT REGRESSION RESULTS"
echo "===================================="

cat "$RUN/status.tsv"

echo ""
echo "Passed suites: $PASSED"
echo "Failed suites: $FAILED"
echo "Reports: $RUN"

if [[ "$FAILED" -gt 0 ]]; then
    echo "[FAIL] Framework regression detected."
    exit 1
fi

echo "[PASS] All regression suites completed successfully."
