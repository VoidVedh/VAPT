#!/usr/bin/env bash

set -euo pipefail
umask 077

if [[ "$#" -lt 2 || "$#" -gt 3 ]]; then
    echo "Usage: $0 <source-directory> <output-directory> [--with-dast]"
    exit 1
fi

WITH_DAST=0

case "${3:-}" in
    "")
        ;;
    --with-dast)
        WITH_DAST=1
        ;;
    *)
        echo "[ERROR] Unknown assessment option."
        exit 1
        ;;
esac

if [[ ! -d "$1" ]]; then
    echo "[ERROR] Source directory does not exist."
    exit 1
fi

SOURCE="$(cd "$1" && pwd -P)"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"

if [[ "$WITH_DAST" -eq 1 ]]; then
    LAB_SOURCE="$(cd "$SCRIPT_DIR/../engagements/juice-shop-lab/source/juice-shop" && pwd -P)"

    if [[ "$SOURCE" != "$LAB_SOURCE" ]]; then
        echo "[ERROR] DAST is currently restricted to the Juice Shop lab."
        exit 1
    fi
fi

mkdir -p "$2"

OUTPUT="$(cd "$2" && pwd -P)"
TIMESTAMP="$(date -u +%Y%m%d-%H%M%S)"
RUN_DIR="$(mktemp -d "$OUTPUT/run-$TIMESTAMP-XXXXXX")"

echo "[INFO] Verifying toolchain baseline."

python3 "$SCRIPT_DIR/verify-toolchain.py" || exit 1

echo "[INFO] Capturing pre-assessment provenance."

python3 "$SCRIPT_DIR/generate-assessment-manifest.py" \
    --source "$SOURCE" \
    --run-dir "$RUN_DIR" \
    --stage pre-run || exit 1


echo "===================================="
echo "    WEB VAPT AUTOMATED ASSESSMENT"
echo "===================================="

echo "[INFO] Source: $SOURCE"
echo "[INFO] Output: $RUN_DIR"

FAILED=0

printf 'Scanner\tStatus\n' > "$RUN_DIR/status.tsv"

for SCRIPT in api-discovery.sh sast.sh sca.sh gitleaks-scan.sh; do
    echo ""
    echo "[INFO] Executing $SCRIPT"

    if "$SCRIPT_DIR/$SCRIPT" "$SOURCE" "$RUN_DIR"; then
        printf '%s\tPASS\n' "$SCRIPT" >> "$RUN_DIR/status.tsv"
    else
        printf '%s\tFAIL\n' "$SCRIPT" >> "$RUN_DIR/status.tsv"
        FAILED=$((FAILED + 1))
    fi
done

if [[ "$FAILED" -gt 0 ]]; then
    cat "$RUN_DIR/status.tsv"
    echo "[ERROR] $FAILED source scanner(s) failed."
    echo "[INFO] Results: $RUN_DIR"
    exit 1
fi

echo ""
echo "=== Generating Assessment Summary ==="

bash "$SCRIPT_DIR/generate-summary.sh" "$RUN_DIR"

if [[ "$WITH_DAST" -eq 1 ]]; then

    echo ""
    echo "=== Executing DAST Assessment ==="

    if "$SCRIPT_DIR/dast.sh" "$RUN_DIR/dast"; then

        printf 'dast.sh\tPASS\n' >> "$RUN_DIR/status.tsv"

        DAST_REPORTS=("$RUN_DIR"/dast/run-*/zap-results.json)
        DAST_REPORT="${DAST_REPORTS[0]}"

        DAST_COUNT=$(jq -er '[.site[].alerts[]?] | length' "$DAST_REPORT")

        {
            echo ""
            echo "## DAST Baseline Assessment"
            echo ""
            echo "- Status: Completed"
            echo "- Alert entries: $DAST_COUNT"
            echo "- Scope: Local Juice Shop"
            echo "- Reports: dast/"
            echo ""
            echo "### DAST Risk (Confidence) Breakdown"

            jq -r '
                [.site[].alerts[]?.riskdesc]
                | group_by(.)
                | .[]
                | "- \(.[0]): \(length)"
            ' "$DAST_REPORT"

            echo ""
            echo "Baseline findings require manual validation."
            echo "Source and runtime versions require separate verification."

        } >> "$RUN_DIR/summary.md"

    else

        printf 'dast.sh\tFAIL\n' >> "$RUN_DIR/status.tsv"

        printf '\n## DAST Assessment\n\nExecution failed. Review diagnostic logs.\n' \
            >> "$RUN_DIR/summary.md"

        cat "$RUN_DIR/status.tsv"

        echo "[ERROR] DAST execution failed."
        echo "[INFO] Partial summary: $RUN_DIR/summary.md"
        exit 1
    fi

else

    printf 'dast.sh\tSKIPPED\n' >> "$RUN_DIR/status.tsv"

    printf '\n## DAST Assessment\n\nNot requested for this run.\n' \
        >> "$RUN_DIR/summary.md"

fi

echo ""
echo "===================================="
cat "$RUN_DIR/status.tsv"
echo "===================================="


echo "[INFO] Verifying post-assessment toolchain."

python3 "$SCRIPT_DIR/verify-toolchain.py" || exit 1

echo "[INFO] Capturing assessment evidence manifest."

python3 "$SCRIPT_DIR/generate-assessment-manifest.py" \
    --source "$SOURCE" \
    --run-dir "$RUN_DIR" \
    --stage post-run || exit 1

echo "[PASS] Complete VAPT assessment finished."
echo "[INFO] Results: $RUN_DIR"
echo "[INFO] Summary: $RUN_DIR/summary.md"
