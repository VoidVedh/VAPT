#!/bin/bash

set -euo pipefail
umask 077

if [ "$#" -ne 2 ]; then
	echo "Usage: $0 <source-directory> <output-directory>"
	exit 1
fi

SOURCE="$1"
OUTPUT="$2"

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

LOCK="$ROOT/05-config/sast-ruleset.json"

RULESET="${VAPT_SAST_RULESET:-$ROOT/engagements/framework-audit/rulesets/security-audit.yml}"

if [ ! -d "$SOURCE" ]; then
	echo "[ERROR] Source directory does not exist."
	exit 1
fi

if [ ! -f "$LOCK" ]; then
	echo "[ERROR] SAST ruleset lock is missing."
	exit 1
fi

if [ ! -f "$RULESET" ]; then
	echo "[ERROR] Approved SAST ruleset is missing."
	exit 1
fi

RULESET="$(cd "$(dirname "$RULESET")" && pwd)/$(basename "$RULESET")"

EXPECTED=$(jq -er '
    select(.schema_version == 1 and .scanner == "opengrep") |
    .sha256 |
    select(type == "string" and test("^[a-f0-9]{64}$"))
' "$LOCK")

ACTUAL=$(shasum -a 256 "$RULESET" | awk '{print $1}')

if [ "$EXPECTED" != "$ACTUAL" ]; then
	echo "[ERROR] SAST ruleset checksum mismatch."
	exit 1
fi

EXPECTED_VERSION=$(jq -er '.scanner_version' "$LOCK")
ACTUAL_VERSION=$(opengrep --version)

if [ "$EXPECTED_VERSION" != "$ACTUAL_VERSION" ]; then
	echo "[ERROR] Opengrep version differs from approved version."
	exit 1
fi

echo "[PASS] Approved SAST ruleset verified."
echo "[INFO] Ruleset SHA-256: $ACTUAL"

mkdir -p "$OUTPUT"

OUTPUT="$(cd "$OUTPUT" && pwd)"

REPORT="$OUTPUT/opengrep-results.json"
RULESET_EVIDENCE="$OUTPUT/sast-ruleset.used.json"

if [ -e "$REPORT" ] || [ -e "$RULESET_EVIDENCE" ]; then
	echo "[ERROR] SAST evidence already exists."
	exit 1
fi

echo "[INFO] Starting Opengrep SAST scan..."

(
	cd "$SOURCE"

	opengrep scan \
		--config "$RULESET" \
		--json \
		-o "$REPORT" \
		.
)

jq -e '
    (.results | type) == "array" and
    (.errors | type) == "array"
' "$REPORT" >/dev/null

FINDINGS=$(jq '.results | length' "$REPORT")
ERRORS=$(jq '.errors | length' "$REPORT")

jq . "$LOCK" >"$RULESET_EVIDENCE"

echo "[PASS] SAST report generated."
echo "[INFO] Potential findings: $FINDINGS"
echo "[INFO] Analysis errors: $ERRORS"

if [ "$ERRORS" -gt 0 ]; then
	echo "[WARNING] Scan coverage requires review."
fi

echo "[INFO] Report: $REPORT"
echo "[INFO] Ruleset evidence: $RULESET_EVIDENCE"
