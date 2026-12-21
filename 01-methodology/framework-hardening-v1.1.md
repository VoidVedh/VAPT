# Web VAPT Framework — macOS v1.1 Hardening

## Implemented Controls

- Repository evidence exclusion policy.
- Git history secret scanning.
- Default-deny lab scope validation.
- DAST scope preflight enforcement.
- Scanner detection fixtures.
- Toolchain version and SHA-256 verification.
- Assessment provenance manifests.
- Evidence integrity verification.
- Structured JSON evidence redaction.
- SAST ruleset version and checksum enforcement.
- Source/runtime revision alignment.
- Master regression test runner.

## Verification Results

- Git history scan: zero detected secret matches.
- Scanner regression suites: 10 passed, 0 failed.
- Approved SAST configuration: 225 validated rules.
- Missing and modified rulesets correctly rejected.
- Matching Juice Shop source revision recovered.
- Previous integrated assessment: 13 artifacts verified.
- Runtime-matched source assessment: 7 artifacts verified.

## Operational Requirements

- Private engagement evidence must remain outside Git.
- Third-party ruleset contents must not be committed without
  reviewing their applicable licensing terms.
- Approved ruleset metadata is maintained in
  05-config/sast-ruleset.json.
- Missing or changed rulesets must cause SAST to fail closed.
- Ruleset updates require review and regression testing.
- New workstations require the approved local ruleset snapshot.

## Known Limitations

- Scanner completion does not establish application security.
- Detection fixtures provide limited regression coverage.
- SAST parsing errors require coverage review.
- Evidence redaction requires human review before disclosure.
- Checksums establish consistency, not independent authenticity.
- OCI revision matching does not establish build provenance.
- Local scope validation is not a complete network security boundary.
- Full scanner regression execution is currently local.

## Outstanding Verification

- Integrated assessment with pinned SAST ruleset evidence.
- Effective Colima filesystem mount restrictions.
- Final post-hardening GitHub Actions run.

## Future Development

- Authenticated application security assessment.
- Expanded WSTG and ASVS verification.
- Manual finding validation and remediation retesting.
- Kali Linux reconnaissance and network assessment integration.
- DefectDojo integration.

## Classification

Validated local Web VAPT framework foundation.

Not yet approved for unrestricted production assessments.
