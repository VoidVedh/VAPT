#!/usr/bin/env bash

set -euo pipefail
umask 077

RUN="${1:?Usage: generate-summary.sh <assessment-directory>}"

NOIR="$RUN/noir-results.json"
SAST="$RUN/opengrep-results.json"
SCA="$RUN/trivy-results.json"
SECRETS="$RUN/gitleaks-results.json"
REPORT="$RUN/summary.md"

for file in "$NOIR" "$SAST" "$SCA" "$SECRETS"; do
    if [[ ! -s "$file" ]]; then
        echo "[ERROR] Missing or empty report: $file"
        exit 1
    fi
done

if [[ -e "$REPORT" ]]; then
    echo "[ERROR] Summary already exists: $REPORT"
    exit 1
fi

ENDPOINTS=$(jq -er '.endpoints | if type == "array" then length else error("Invalid Noir report") end' "$NOIR")

SAST_COUNT=$(jq -er '.results | if type == "array" then length else error("Invalid SAST report") end' "$SAST")

SAST_ERRORS=$(jq -er '.errors | if type == "array" then length else error("Invalid SAST errors") end' "$SAST")

SCA_COUNT=$(jq -er 'if type != "object" then
    error("Invalid Trivy report")
elif (.Results | type) == "array" then
    [.Results[]? | .Vulnerabilities[]?] | length
elif .Results == null
     and .SchemaVersion == 2
     and (.ArtifactName | type) == "string"
     and (.ArtifactType | type) == "string" then
    0
else
    error("Invalid Trivy report")
end' "$SCA")

SECRET_COUNT=$(jq -er 'if type == "array" then length else error("Invalid Gitleaks report") end' "$SECRETS")

SEVERITIES=$(jq -r '
    [.Results[]?.Vulnerabilities[]?.Severity]
    | group_by(.)
    | .[]
    | "- \(.[0]): \(length)"
' "$SCA")

CATEGORIES=$(jq -r '
    [.[].RuleID]
    | group_by(.)
    | .[]
    | "- \(.[0]): \(length)"
' "$SECRETS")

cat > "$REPORT" <<EOF
# Web VAPT Automated Assessment Summary

Assessment: $(basename "$RUN")
Generated: $(date)

## Assessment Results

| Security Category | Count |
|-------------------|-------|
| Discovered API endpoints | $ENDPOINTS |
| SAST findings | $SAST_COUNT |
| SAST analysis errors | $SAST_ERRORS |
| Dependency vulnerability entries | $SCA_COUNT |
| Potential secret exposures | $SECRET_COUNT |

## Dependency Vulnerability Severity

${SEVERITIES:-No entries reported}

## Potential Secret Categories

${CATEGORIES:-No entries reported}

## Assessment Notes

- Automated findings require manual validation.
- Analysis errors may indicate incomplete scan coverage.
- Discovered endpoints are not necessarily vulnerabilities.
- Secret matches may include test fixtures or false positives.
- Scanner completion does not establish application security.
- Confidential evidence must remain outside GitHub.

EOF

if jq -e '((.Results // []) | length) == 0' "$SCA" >/dev/null; then
    printf '\n## SCA coverage warning\n\nNo dependency result entries were returned. Zero reported vulnerabilities does not establish dependency security.\n' >> "$REPORT"
    echo "[WARNING] No SCA result entries returned."
fi

echo "[PASS] Assessment summary generated."
echo "[INFO] Report: $REPORT"
