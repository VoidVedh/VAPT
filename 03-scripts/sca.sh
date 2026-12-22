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

REPORT="$OUTPUT/trivy-results.json"

if [ -e "$REPORT" ]; then
	echo "[ERROR] Report already exists."
	exit 1
fi

echo "[INFO] Starting Trivy dependency scan..."

# Isolate public registry access from host Docker credentials.
REGISTRY_CONFIG="$(mktemp -d "${TMPDIR:-/tmp}/vapt-trivy.XXXXXXXX")"

trap 'rm -rf -- "$REGISTRY_CONFIG"' EXIT

printf '{"auths":{}}\n' >"$REGISTRY_CONFIG/config.json"

echo "[INFO] Using isolated registry configuration."

DOCKER_CONFIG="$REGISTRY_CONFIG" trivy fs \
	--scanners vuln \
	--format json \
	--output "$REPORT" \
	"$SOURCE"

jq -e 'type == "object"' "$REPORT" >/dev/null

FINDINGS=$(jq '[.Results[]?.Vulnerabilities[]?] | length' "$REPORT")

echo "[PASS] Dependency scan completed."
echo "[INFO] Vulnerability entries: $FINDINGS"
echo "[INFO] Report: $REPORT"
