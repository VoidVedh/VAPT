#!/usr/bin/env bash

set -euo pipefail
umask 077

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

# Require explicit authorization for local DAST.
if [[ -z "${VAPT_SCOPE_FILE:-}" ]]; then
    echo "[DENIED] VAPT_SCOPE_FILE is required."
    exit 2
fi

if ! python3 "$ROOT/03-scripts/validate-scope.py"     --scope "$VAPT_SCOPE_FILE"     --target "http://juice-shop:3000"     --mode baseline; then
    echo "[DENIED] DAST scope validation failed."
    exit 2
fi

BASE="${1:-$ROOT/engagements/juice-shop-lab/dast-results}"
if ! IMAGE="$(jq -er '.zap.reference' "$ROOT/05-config/container-images.json")"; then
    echo "[ERROR] Unable to load pinned ZAP image."
    exit 1
fi

if ! printf '%s\n' "$IMAGE" | grep -Eq '^ghcr[.]io/zaproxy/zaproxy@sha256:[a-f0-9]{64}$'; then
    echo "[ERROR] Invalid ZAP image digest."
    exit 1
fi
NETWORK="vapt-lab"

if ! docker --context colima info >/dev/null 2>&1; then
    echo "[ERROR] Colima Docker is unavailable."
    exit 1
fi

if [[ "$(docker --context colima network inspect \
    "$NETWORK" --format '{{.Internal}}')" != "true" ]]; then
    echo "[ERROR] Expected an isolated lab network."
    exit 1
fi

mkdir -p "$BASE"

RUN_DIR=$(mktemp -d "$BASE/run-XXXXXX")

echo "[INFO] Starting ZAP baseline assessment."
echo "[INFO] Reports: $RUN_DIR"

RC=0

docker --context colima run --rm --pull=never \
    --network "$NETWORK" \
    -v "$RUN_DIR:/zap/wrk:rw" \
    "$IMAGE" bash -c '
        rc=0

        zap-baseline.py -t http://juice-shop:3000 -m 1 -d -z "-silent" -J zap-results.json -r zap-report.html || rc=$?

        if [[ -f "$HOME/.ZAP/zap.log" ]]; then
            cp "$HOME/.ZAP/zap.log" /zap/wrk/zap.log ||
                echo "[WARNING] Could not preserve ZAP log."
        fi

        exit "$rc"
    ' > "$RUN_DIR/zap-console.log" 2>&1 || RC=$?

echo "$RC" > "$RUN_DIR/zap-exit-code.txt"

case "$RC" in
    0)
        echo "[INFO] Scan completed without WARN or FAIL."
        ;;
    1)
        echo "[WARNING] Scan completed with FAIL alerts."
        ;;
    2)
        echo "[WARNING] Scan completed with WARN alerts."
        ;;
    *)
        echo "[ERROR] Scanner execution failed: $RC"
        echo "[INFO] Check $RUN_DIR/zap-console.log"
        exit 1
        ;;
esac

if [[ ! -s "$RUN_DIR/zap-report.html" ]]; then
    echo "[ERROR] HTML report missing."
    exit 1
fi

if ! jq -e '(.site | type == "array" and length > 0)' \
    "$RUN_DIR/zap-results.json" >/dev/null; then
    echo "[ERROR] Missing or invalid JSON report."
    exit 1
fi

echo "[PASS] DAST report generation completed."
echo "[INFO] Results: $RUN_DIR"
