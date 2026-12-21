#!/usr/bin/env bash

set -euo pipefail
umask 077

ROOT="$(git rev-parse --show-toplevel)"
cd "$ROOT"

TRACKED="$(mktemp "${TMPDIR:-/tmp}/vapt-policy.XXXXXX")"
trap 'rm -f "$TRACKED"' EXIT

git ls-files -ci \
    --exclude-per-directory=.gitignore \
    -z > "$TRACKED"

if [[ -s "$TRACKED" ]]; then
    echo "[FAIL] Tracked files match repository ignore rules."
    exit 1
fi

for probe in \
    "engagements/test/report.json" \
    "test/traffic.har" \
    "test/private.pem" \
    "test/id_rsa" \
    "test/keystore.jks" \
    "test/proxy.session" \
    "test/database.sqlite3" \
    "test/bruno/lab/environments/local.bru"
do
    if ! git check-ignore --no-index -q -- "$probe"; then
        echo "[FAIL] Missing ignore protection: $probe"
        exit 1
    fi
done

echo "[PASS] Repository evidence policy verified."
