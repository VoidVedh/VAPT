<div align="center">

<img src=".github/assets/vapt-logo.png" alt="VAPT Logo" width="200" />

<h1><b>VAPT</b></h1>

<p><strong>Map every endpoint. Automate the triage. Prove the risk.</strong></p>

<p>
  <img src="https://img.shields.io/badge/OWASP_WSTG-v4.2-0B1120?style=for-the-badge&logo=owasp&logoColor=06B6D4" alt="OWASP WSTG v4.2" />
  <img src="https://img.shields.io/badge/OWASP_API_Top_10-2023-0B1120?style=for-the-badge&logo=owasp&logoColor=6366F1" alt="OWASP API Top 10 2023" />
  <img src="https://img.shields.io/badge/OWASP_Top_10-2025-0B1120?style=for-the-badge&logo=owasp&logoColor=06B6D4" alt="OWASP Top 10 2025" />
  <img src="https://img.shields.io/badge/CVSS-v4.0-0B1120?style=for-the-badge&color=6366F1" alt="CVSS v4.0" />
  <img src="https://img.shields.io/badge/Stacks-PHP_%7C_React_%7C_MERN-0B1120?style=for-the-badge&color=0891B2" alt="PHP | React | MERN" />
</p>

</div>

---

## Why This Exists

Most web security workflows stop at dumping raw scanner output into noisy spreadsheets. **VAPT** is a policy- and verification-driven Web Application & API assessment framework built for **Apple Silicon macOS (Colima + Docker)** targeting **PHP** and **React/MERN** stacks. It pairs deterministic source-to-endpoint discovery and automated baseline triage with strict evidence isolation (`umask 077`, redacted secrets, `.gitignore` boundaries) and mandatory manual verification before any finding is assigned risk.

---

## Architecture & Workflow

```mermaid
flowchart LR
    Target["Target Source & App"] --> Scripts

    subgraph Scripts["03-scripts/ Automated Triage"]
        Noir["Noir (API Discovery)"]
        Opengrep["Opengrep (SAST)"]
        Trivy["Trivy (SCA)"]
        Gitleaks["Gitleaks (Secrets)"]
        ZAP["Isolated ZAP Docker (DAST)"]
    end

    Scripts --> Triage["Consolidated JSON & summary.md Triage"]
    Triage --> Manual

    subgraph Manual["Manual Verification"]
        Bruno["Bruno (API Assertions)"]
        Proxies["Caido & Burp Suite"]
    end

    Manual --> Templates["04-templates/ Reporting & Evidence"]
```

---

## Integrated Security Stack

Every tool listed below is verified by `./03-scripts/health-check.sh` or directly integrated into the repository's assessment scripts and methodology:

| Tool | Category | Role in Workflow | Integration |
| :--- | :--- | :--- | :--- |
| **OWASP Noir** | Attack Surface | Maps API endpoints and routes directly from source code (`noir -b`) | `03-scripts/api-discovery.sh` |
| **Opengrep** | SAST | Static code analysis using the `p/security-audit` ruleset | `03-scripts/sast.sh` |
| **Trivy** | SCA | Filesystem dependency vulnerability scanning (`trivy fs --scanners vuln`) | `03-scripts/sca.sh` |
| **Gitleaks** | Secret Detection | Directory secret scanning with `--redact=100` enforced | `03-scripts/gitleaks-scan.sh` |
| **OWASP ZAP** | DAST | Baseline dynamic scanning inside an isolated Colima Docker network (`vapt-lab`) + desktop GUI | `03-scripts/dast.sh` |
| **Bruno** | API Verification | Repeatable authentication, authorization, session, and regression assertions | `01-methodology/api-testing.md` |
| **Caido & Burp Suite** | Manual Proxy | Interactive request interception, access-control testing, and exploit validation | Manual verification phase |
| **OWASP Threat Dragon** | Threat Modeling | Architecture diagrams, data-flow mapping, and trust-boundary analysis (`Threat-Dragon-ng`) | `02-threat-model/` |
| **Colima & Docker** | Isolation Runtime | Apple Silicon container runtime enforcing internal-only lab networking (`Internal: true`) | `03-scripts/dast.sh` |
| **jq, ripgrep, cosign, Firefox** | Supporting Tooling | JSON report validation/aggregation, fast code review, artifact verification, isolated testing browser | `03-scripts/generate-summary.sh` & `health-check.sh` |

---

## Repository Structure

```text
VAPT/
├── .github/
│   └── assets/
│       └── vapt-logo.png          # Repository emblem
├── 00-governance/                 # Engagement scoping, RoE, and authorization artifacts (placeholder)
├── 01-methodology/
│   └── api-testing.md             # Repeatable Bruno API security verification methodology
├── 02-threat-model/               # Threat Dragon models and trust-boundary diagrams (placeholder)
├── 03-scripts/
│   ├── health-check.sh            # Verifies required CLI tools, versions, and macOS security apps
│   ├── run-assessment.sh          # End-to-end orchestrator (source scanners + summary + optional DAST)
│   ├── api-discovery.sh           # OWASP Noir endpoint discovery wrapper
│   ├── sast.sh                    # Opengrep SAST wrapper (p/security-audit)
│   ├── sca.sh                     # Trivy filesystem vulnerability wrapper
│   ├── gitleaks-scan.sh           # Gitleaks secret scan wrapper (--redact=100)
│   ├── generate-summary.sh        # Aggregates JSON outputs into summary.md
│   └── dast.sh                    # Isolated Colima Docker ZAP baseline scanner
├── 04-templates/                  # WSTG coverage checklists, finding write-ups, and report templates
├── engagements/                   # LOCAL ONLY — ignored by .gitignore (never committed to Git)
├── .gitignore                     # Blocks engagements/, *.burp, *.har, *.pcap*, *.env*, keys, secrets
├── LICENSE                        # MIT License
└── README.md
```

> **Evidence Isolation:** The `engagements/` directory—along with `.env*`, `*.burp`, `*.har`, `*.pcap`, `*.pcapng`, `*.pem`, `*.key`, `*secret*`, `*credential*`, `evidence/`, `scan-results/`, and `reports/private/`—is strictly excluded in `.gitignore`. All scripts also set `umask 077` so generated scan artifacts remain private to the local operator.

---

## Quickstart

All commands below match the verified CLI interfaces in `03-scripts/`.

### 1. Run Environment Health Check

Verify installed CLI scanners, versions, Colima/Docker availability, and macOS GUI security tools:

```bash
./03-scripts/health-check.sh
```

### 2. Run Source-Only Automated Assessment

Executes `api-discovery.sh` (Noir), `sast.sh` (Opengrep), `sca.sh` (Trivy), and `gitleaks-scan.sh` (Gitleaks), then generates a timestamped run folder containing raw JSON outputs, `status.tsv`, and a consolidated `summary.md`:

```bash
./03-scripts/run-assessment.sh <source-directory> <output-directory>
```

Example targeting a local repository snapshot inside the git-ignored `engagements/` workspace:

```bash
./03-scripts/run-assessment.sh \
  engagements/<app-name>/source \
  engagements/<app-name>/results
```

### 3. Run Assessment with Isolated Lab DAST (`--with-dast`)

Appends a containerized OWASP ZAP baseline scan (`ghcr.io/zaproxy/zaproxy:stable`) to the run and writes a risk/confidence breakdown into `summary.md`:

```bash
./03-scripts/run-assessment.sh \
  engagements/juice-shop-lab/source/juice-shop \
  engagements/juice-shop-lab/results \
  --with-dast
```

> **Built-in Safety Guardrail:** `--with-dast` is intentionally restricted in `run-assessment.sh` to the local Juice Shop lab (`engagements/juice-shop-lab/source/juice-shop`), and `dast.sh` aborts unless the Colima Docker network `vapt-lab` is configured with `Internal: true`. You can also invoke the standalone baseline wrapper directly via `./03-scripts/dast.sh [output-base-directory]`.

---

## Roadmap

- [x] **Core Automated Triage & API Baseline** — Modular Bash wrappers (`Noir`, `Opengrep`, `Trivy`, `Gitleaks`, isolated `ZAP` baseline), consolidated `summary.md` reporting, `health-check.sh`, and initial Bruno API methodology (`01-methodology/api-testing.md`).
- [ ] **Bruno API Testing Expansion** — Reusable OWASP API Security Top 10 assertion collections, role-matrix templates, and authz/BOLA regression packs.
- [ ] **PHP & React/MERN Stack Validation** — Stack-specific SAST/verification checklists, governance docs (`00-governance/`), Threat Dragon templates (`02-threat-model/`), and CVSS v4.0 report templates (`04-templates/`).
- [ ] **Python Orchestrator** — Structured orchestrator replacing shell glue with schema validation, deduplication, and SARIF/JSON normalization.
- [ ] **DefectDojo & CI/CD Integration** — Automated finding ingestion into DefectDojo and policy-gated CI/CD security pipelines.

---

## Standards Alignment & Responsible Use

### Framework Alignment
- **OWASP WSTG v4.2** — Web application testing structure and verification coverage.
- **OWASP API Security Top 10 (2023)** — API authentication, authorization (BOLA/BFLA), token lifecycle, and exposure checks.
- **OWASP Top 10 (2025)** — Modern web risk categories for PHP and React/MERN architectures.
- **CVSS v4.0** — Consistent, evidence-backed severity scoring after manual validation.

### Authorized Testing Only

This repository is intended **strictly for authorized security assessments, internal lab validation, and defensive engineering**. Never run automated scanners or manual testing techniques against any system, API, or codebase without explicit written permission from the asset owner. Automated scanner output is only an input to triage—every reported issue must be manually verified before assigning severity or filing remediation tickets, and all client evidence must remain strictly outside version control.

## Web VAPT Framework

A modular security assessment framework developed
for authorized web application testing on macOS.

### Features

- Automated SAST, SCA and secret detection
- Source-based API discovery
- Optional isolated ZAP baseline assessment
- Consolidated Markdown, JSON and HTML reporting
- PHP and React/Express compatibility testing
- Threat modeling and OWASP-aligned methodology

### Health Check

Run 03-scripts/health-check.sh to verify
the required tools.

### Assessment

The run-assessment.sh controller accepts a
source directory and assessment output directory.

The optional --with-dast argument enables
baseline DAST for the configured Juice Shop lab.

### Documentation

See 01-methodology/ and 04-templates/.

### Security Notice

This framework is intended exclusively for
authorized security assessments and local
training environments.

Confidential engagement data must never be
committed to the repository.
