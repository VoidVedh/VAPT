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

if [ -e "$OUTPUT/noir-results.json" ]; then
	echo "[ERROR] Report already exists. Choose a new output directory."
	exit 1
fi

echo "[INFO] Starting Noir endpoint discovery..."

noir -b "$SOURCE" \
	-f json \
	-o "$OUTPUT/noir-results.json"

jq -e 'type == "object"' "$OUTPUT/noir-results.json" >/dev/null

echo "[PASS] API discovery completed."
echo "[INFO] Report: $OUTPUT/noir-results.json"
