#!/bin/bash

set -euo pipefail
umask 077

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

cd "$ROOT"

BASE="$ROOT/engagements/framework-audit/sast-ruleset-tests"

APPROVED="$ROOT/engagements/framework-audit/rulesets/security-audit.yml"

git check-ignore -q "$BASE/test.json"

mkdir -p "$BASE"

RUN=$(mktemp -d "$BASE/run-XXXXXX")

SOURCE="$RUN/source"

mkdir -p "$SOURCE"

printf '%s\n' '<?php echo "VAPT regression fixture";' \
	>"$SOURCE/index.php"

git init -q "$SOURCE"
git -C "$SOURCE" add index.php

reject_ruleset() {
	local name="$1"
	local ruleset="$2"
	local expected_message="$3"

	if VAPT_SAST_RULESET="$ruleset" \
		bash "$ROOT/03-scripts/sast.sh" \
		"$SOURCE" "$RUN/$name" \
		>"$RUN/$name.log" 2>&1
	then
		echo "[FAIL] Unexpected acceptance: $name"
		exit 1
	fi

	grep -Fq "$expected_message" "$RUN/$name.log"

	test ! -e "$RUN/$name/opengrep-results.json"
	test ! -e "$RUN/$name/sast-ruleset.used.json"

	echo "[PASS] Rejected: $name"
}

reject_ruleset \
	missing-ruleset \
	"$RUN/missing.yml" \
	"Approved SAST ruleset is missing."

cp "$APPROVED" "$RUN/modified.yml"

printf '\n# Regression test modification\n' \
	>>"$RUN/modified.yml"

reject_ruleset \
	modified-ruleset \
	"$RUN/modified.yml" \
	"SAST ruleset checksum mismatch."

VAPT_SAST_RULESET="$APPROVED" \
	bash "$ROOT/03-scripts/sast.sh" \
	"$SOURCE" "$RUN/positive" \
	>"$RUN/positive.log" 2>&1

jq -e \
	--slurpfile lock "$ROOT/05-config/sast-ruleset.json" \
	'. == $lock[0]' \
	"$RUN/positive/sast-ruleset.used.json" \
	>/dev/null

echo "[PASS] Approved ruleset accepted."
echo "[PASS] Ruleset evidence verified."
echo "[PASS] SAST ruleset regression completed."
echo "[INFO] Results: $RUN"
