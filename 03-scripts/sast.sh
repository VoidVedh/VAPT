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

OUTPUT="$(cd "$OUTPUT" && pwd)"
REPORT="$OUTPUT/opengrep-results.json"

if [ -e "$REPORT" ]; then
	echo "[ERROR] Report already exists."
	exit 1
fi

echo "[INFO] Starting Opengrep SAST scan..."

(
	cd "$SOURCE"

	opengrep scan \
		--config p/security-audit \
		--json \
		-o "$REPORT" \
		.
)

jq -e '(.results | type) == "array"' "$REPORT" >/dev/null

FINDINGS=$(jq '.results | length' "$REPORT")
ERRORS=$(jq '.errors | length' "$REPORT")

echo "[PASS] SAST report generated."
echo "[INFO] Potential findings: $FINDINGS"
echo "[INFO] Analysis errors: $ERRORS"

if [ "$ERRORS" -gt 0 ]; then
	echo "[WARNING] Scan coverage requires review."
fi

echo "[INFO] Report: $REPORT"
