#!/bin/bash

set -euo pipefail
umask 077

if [ "$#" -ne 2 ]; then
	echo "Usage: $0 <source-directory> <output-directory>"
	exit 1
fi

if [ ! -d "$1" ]; then
	echo "[ERROR] Source directory does not exist."
	exit 1
fi

SOURCE="$(cd "$1" && pwd)"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

mkdir -p "$2"
OUTPUT="$(cd "$2" && pwd)"

TIMESTAMP="$(date -u +%Y%m%d-%H%M%S)"
RUN_DIR="$(mktemp -d "$OUTPUT/run-$TIMESTAMP-XXXXXX")"

echo "===================================="
echo "     WEB VAPT AUTOMATED ASSESSMENT"
echo "===================================="

echo "[INFO] Source: $SOURCE"
echo "[INFO] Output: $RUN_DIR"

FAILED=0

printf 'Scanner\tStatus\n' >"$RUN_DIR/status.tsv"

for SCRIPT in api-discovery.sh sast.sh sca.sh gitleaks-scan.sh; do
	echo ""
	echo "[INFO] Executing $SCRIPT"

	if "$SCRIPT_DIR/$SCRIPT" "$SOURCE" "$RUN_DIR"; then
		printf '%s\tPASS\n' "$SCRIPT" >>"$RUN_DIR/status.tsv"
	else
		printf '%s\tFAIL\n' "$SCRIPT" >>"$RUN_DIR/status.tsv"
		FAILED=$((FAILED + 1))
	fi
done

echo ""
echo "===================================="
cat "$RUN_DIR/status.tsv"
echo "===================================="
echo "[INFO] Results saved in: $RUN_DIR"

if [ "$FAILED" -gt 0 ]; then
	echo "[WARNING] $FAILED scanner(s) failed."
	exit 1
fi

echo "[PASS] All scanners completed successfully."
echo ""
echo "=== Generating Assessment Summary ==="

if bash "$(dirname "$0")/generate-summary.sh" "$RUN_DIR"; then
    echo "[PASS] Report generation completed."
else
    echo "[ERROR] Report generation failed."
    exit 1
fi

echo ""
echo "[PASS] Complete VAPT assessment finished."
echo "[INFO] Summary: $RUN_DIR/summary.md"
