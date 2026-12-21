#!/usr/bin/env bash

set -euo pipefail
umask 077

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

git check-ignore -q engagements/framework-audit/check.json || {
    echo "[FAIL] Test output directory is not ignored."
    exit 1
}

mkdir -p engagements/framework-audit/trivy-fixture-tests

RUN="$(mktemp -d \
    "$ROOT/engagements/framework-audit/trivy-fixture-tests/run-XXXXXX")"

for fixture in positive comparison; do
    mkdir -p "$RUN/$fixture"

    bash 03-scripts/sca.sh \
        "$ROOT/06-tests/fixtures/trivy/$fixture" \
        "$RUN/$fixture"
done

if jq -e '
    any(.Results[]?.Vulnerabilities[]?;
        .PkgName == "lodash"
        and .InstalledVersion == "4.17.20"
        and (
            .VulnerabilityID == "CVE-2021-23337"
            or .VulnerabilityID == "GHSA-35jh-r3h4-6jhm"
        )
    )
' "$RUN/positive/trivy-results.json" >/dev/null; then
    echo "[PASS] Expected lodash advisory detected."
else
    echo "[FAIL] Expected vulnerability not detected."
    exit 1
fi

if jq -e '
    any(.Results[]?;
        (.Target // "" | contains("package-lock.json"))
    )
    and
    (
        any(.Results[]?.Vulnerabilities[]?;
            .PkgName == "lodash"
            and (
                .VulnerabilityID == "CVE-2021-23337"
                or .VulnerabilityID == "GHSA-35jh-r3h4-6jhm"
            )
        ) | not
    )
' "$RUN/comparison/trivy-results.json" >/dev/null; then
    echo "[PASS] Specific advisory absent from comparison version."
else
    echo "[FAIL] Unexpected comparison scan result."
    exit 1
fi

echo "[PASS] Trivy regression tests completed."
echo "[INFO] Results: $RUN"
