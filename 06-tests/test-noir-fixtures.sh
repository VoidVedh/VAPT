#!/usr/bin/env bash

set -euo pipefail
umask 077

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

git check-ignore -q engagements/framework-audit/check.json || {
    echo "[FAIL] Test output directory is not ignored."
    exit 1
}

mkdir -p engagements/framework-audit/noir-fixture-tests

RUN="$(mktemp -d \
    "$ROOT/engagements/framework-audit/noir-fixture-tests/run-XXXXXX")"

mkdir -p "$RUN/express" "$RUN/php"

bash 03-scripts/api-discovery.sh \
    "$ROOT/06-tests/fixtures/noir/express" \
    "$RUN/express"

bash 03-scripts/api-discovery.sh \
    "$ROOT/06-tests/fixtures/noir/php" \
    "$RUN/php"

if jq -e '
    (.errors | type) == "array"
    and (.errors | length) == 0
    and (.endpoints | length) == 2
    and any(.endpoints[];
        .method == "GET" and .url == "/api/fixture/health"
    )
    and any(.endpoints[];
        .method == "POST" and .url == "/api/fixture/items"
    )
' "$RUN/express/noir-results.json" >/dev/null; then
    echo "[PASS] Express endpoint discovery verified."
else
    echo "[FAIL] Unexpected Express endpoint results."
    exit 1
fi

if jq -e '
    (.errors | type) == "array"
    and (.errors | length) == 0
    and any(.endpoints[];
        .method == "GET" and (.url | endswith("/index.php"))
    )
' "$RUN/php/noir-results.json" >/dev/null; then
    echo "[PASS] PHP endpoint discovery verified."
else
    echo "[FAIL] Unexpected PHP endpoint results."
    exit 1
fi

echo "[PASS] Noir regression tests completed."
echo "[INFO] Results: $RUN"
