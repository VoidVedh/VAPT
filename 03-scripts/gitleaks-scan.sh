#!/bin/bash

set -euo pipefail
umask 077

if [ "$#" -ne 2 ]; then
	echo "Usage: $0 <source-directory> <output-directory>"
	exit 1
fi

SOURCE="$1"
OUTPUT="$2"

if [ ! -d "$SOURCE" ]; then
	echo "[ERROR] Source directory does not exist."
	exit 1
fi

mkdir -p "$OUTPUT"

REPORT="$OUTPUT/gitleaks-results.json"

if [ -e "$REPORT" ]; then
	echo "[ERROR] Report already exists."
	exit 1
fi

echo "[INFO] Starting Gitleaks scan..."

SCAN_STATUS=0

gitleaks dir "$SOURCE" \
	--redact=100 \
	--exit-code 10 \
	--report-format json \
	--report-path "$REPORT" || SCAN_STATUS=$?

if [ "$SCAN_STATUS" -ne 0 ] && [ "$SCAN_STATUS" -ne 10 ]; then
	echo "[ERROR] Gitleaks scan failed."
	exit "$SCAN_STATUS"
fi

jq -e 'type == "array"' "$REPORT" >/dev/null

FINDINGS=$(jq 'length' "$REPORT")

echo "[PASS] Secret scan completed."
echo "[INFO] Potential secret exposures: $FINDINGS"
echo "[INFO] Report: $REPORT"
