# Unified VAPT Platform — Frontend

Enterprise frontend for the self-hosted **Unified Vulnerability Assessment & Penetration Testing (VAPT) Platform**, supporting **Web VAPT** and **Android VAPT** through a single governance-driven dashboard. **Network VAPT** is intentionally disabled as a future module.

> **Demonstration Mode Notice:** This frontend operates against an in-memory typed mock API (`src/services/api-client.ts`) backed by clearly labeled **synthetic demonstration data** (`src/data/demo-dataset.ts`). No real penetration testing scanners are executed from the browser, no passwords or tokens are stored in browser storage, and client-side role switching is strictly a UI preview feature.

---

## Technology Stack

- **React 19** + **TypeScript 5 (strict)** + **Vite 6**
- **Tailwind CSS v4** + **shadcn/ui** component primitives (`src/components/ui/`)
- **React Router v7** (all 20 platform routes)
- **TanStack Query v5** (async state, caching, error/loading/retry handling)
- **Recharts** (candidate vs. validated risk trends and severity charts)
- **Monaco Editor** (`@monaco-editor/react` + locally bundled `monaco-editor` workers — zero CDN dependency)
- **Zod** (runtime form and policy schema validation)

---

## Prerequisites

- **Node.js 20+** (verified on Node `v24.10.0` / npm `11.19.0`)

---

## Installation & Startup

Run all commands from the `frontend/` directory (preserving the parent VAPT repository untouched):

```bash
cd frontend
npm install
npm run dev
```

The Vite development server starts on `http://localhost:5173`.

### Production Build, Typecheck & Lint Verification

```bash
npm run lint
npm run typecheck
npm run build
npm run preview
```

---

## Implemented Pages & Routes (All 20 Views)

| # | Page | Route | Key Capabilities |
| :- | :--- | :--- | :--- |
| 1 | **Sign In** | `/sign-in` | Zod-validated demonstration persona & workflow mode selection (no credentials stored in browser storage) |
| 2 | **Main Dashboard** | `/` | Role spotlight, Validated vs. Candidate KPIs, Recharts trends, Web/Android/disabled Network modules, honest run health |
| 3 | **Projects & Engagements** | `/engagements` | Search, multi-filter, sortable semantic table, pagination, authorization & source snapshot badges |
| 4 | **Create Engagement Wizard** | `/engagements/new` | Accessible 4-step Zod wizard with Guided stack presets; auto-queues written scope approval |
| 5 | **Scope & Authorization** | `/scope` | Policy editor aligned with `00-governance/scope.example.json`, live JSON preview, source snapshot status |
| 6 | **Approval Center** | `/approvals` | Filterable approval queue with native `<dialog>` Approve / Request Changes / Reject workflow |
| 7 | **Assessment Module Selection** | `/assessments/new` | Web VAPT (enabled), Android VAPT (enabled), Network VAPT (visibly disabled future module) |
| 8 | **Web Assessment Wizard** | `/assessments/web/new` | Guided presets & Pro ruleset selector; blocks unapproved engagements by policy |
| 9 | **Android Assessment Wizard** | `/assessments/android/new` | APK/AAB package config, OWASP MASVS profiles, honest dynamic AVD offline partial-coverage warning |
| 10 | **Live Assessment Progress** | `/assessments/live`, `/assessments/:runId` | Stage progress bars, analysis error counters, partial-coverage & failed guardrail diagnostics |
| 11 | **Vulnerability Inventory** | `/vulnerabilities` | Validated vs. Candidate tabs, multi-facet filters, sortable table, pagination, verified source links |
| 12 | **Vulnerability Details** | `/vulnerabilities/:findingId` | Scanner vs. Assessed severity, CVSS v4.0, clickable verified references & unavailable states, root cause, impact, redacted evidence, remediation, timeline |
| 13 | **Source Explorer** | `/source-explorer` | Self-hosted read-only Monaco Editor with highlighted vulnerable lines, SHA-256 verification, and honest unavailable-snapshot state |
| 14 | **Pentester Review Workspace** | `/review` | Candidate triage queue, severity/CVSS assessment, false-positive dismissal, developer assignment |
| 15 | **Developer Remediation Workspace** | `/remediation` | Validated-only engineering queue, root cause & patch snippets, PR/commit link, one-click Retest request |
| 16 | **Retest Management** | `/retests` | Retest queue, verification checklists, native `<dialog>` verdict submission (`Verified Fixed`, `Still Vulnerable`, `Partial / Blocked`) |
| 17 | **Reports** | `/reports` | Executive, technical, developer, and WSTG/MASVS coverage matrix with watermarked Markdown export |
| 18 | **Tool Management** | `/tools` | Read-only SHA-256 provenance & container baseline aligned with `05-config/toolchain-baseline.json` (no command execution) |
| 19 | **Users & Roles** | `/users` | Separation-of-duties RBAC matrix across Administrator, Pentester, Developer, Approver, and Management |
| 20 | **Audit Logs & Settings** | `/audit-settings` | Searchable audit stream + JSON export, 3-state Light/Dark/System theme, Guided/Pro toggle, State Simulator |

---

## Verifying UX States (Loading, Empty, Error, Partial & Failed)

Click **State Simulator** in the top demonstration banner (or navigate to **Audit Logs & Settings → Platform Settings**) to toggle:

- **Simulate Backend Error (HTTP 503):** Triggers retryable `ErrorState` components across TanStack Query views.
- **Simulate Empty Dataset:** Triggers `EmptyState` placeholders with reset/CTA actions.
- **Mock Latency (`1200 ms`):** Previews `LoadingState` skeleton screens.
- **Pre-seeded Honest States:** Inspect `RUN-2026-1221-AND01` (*Partial Coverage*), `RUN-2026-1220-WEB02` (*Failed Safety Gate*), `VAPT-FND-006` (*Unavailable Obfuscated Source Reference*), `ENG-WEB-03` (*Unavailable Source Snapshot / Unapproved Scope*), and `RPT-2026-011` (*Report Generation Failed*).

---

## Backend Integration Guide

See [docs/BACKEND_API_INTEGRATION.md](./docs/BACKEND_API_INTEGRATION.md) for the complete FastAPI endpoint specification, auth/session boundary, and DTO contract.
