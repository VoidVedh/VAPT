# FastAPI Backend API Integration Guide

This document defines the expected **FastAPI** backend contract corresponding to the frontend's typed service layer (`src/services/api-client.ts`), TypeScript models (`src/types/domain.ts`), and Zod schemas (`src/schemas/vapt.ts`).

---

## 1. Architectural & Security Boundaries

1. **Authentication & Session Management**
   - Production authentication MUST use server-issued **HttpOnly, Secure, SameSite=Lax/Strict cookies** (backed by enterprise OIDC/SAML or self-hosted IdP).
   - The frontend deliberately stores **zero passwords, JWTs, or session tokens** in `localStorage`, `sessionStorage`, or JavaScript-readable cookies.
   - Replace the client-side `SignInPage` demo persona selector with an OIDC redirect (`GET /api/v1/auth/login`) and session bootstrap (`GET /api/v1/auth/me`).
2. **Server-Side RBAC & Separation of Duties**
   - All role checks (`administrator`, `pentester`, `developer`, `approver`, `management`) shown in the UI are presentation-only hints.
   - FastAPI route dependencies MUST enforce authorization on every endpoint (for example, rejecting `POST /api/v1/approvals/{id}/decision` unless the authenticated user holds the `approver` role and is not the requester).
3. **Zero Arbitrary Command Execution**
   - Assessment endpoints accept **strict allowlisted enum profiles and engagement IDs** only—never raw shell strings, arbitrary CLI flags, or unvalidated filesystem paths.
   - Backend workers MUST execute existing repository scripts (`03-scripts/validate-scope.py`, `03-scripts/verify-toolchain.py`, `03-scripts/run-assessment.sh`, isolated Docker/Colima runners) inside restricted service accounts with `umask 077` and `--redact=100`.
4. **Network VAPT Guardrail**
   - Requests targeting `module: "network"` MUST return `HTTP 501 Not Implemented` or `HTTP 403 MODULE_DISABLED` until Network VAPT is explicitly provisioned in a future phase.

---

## 2. Standard Response & Error Envelopes

### Success Envelope

```json
{
  "data": {},
  "provenance": "live_fastapi",
  "fetchedAt": "2026-12-22T10:15:00Z"
}
```

### Error Payload (`application/json`)

```json
{
  "code": "SCOPE_NOT_APPROVED",
  "message": "Engagement ENG-WEB-03 does not have an approved scope authorization.",
  "retryable": false,
  "request_id": "req_01JXYZ..."
}
```

| HTTP Status | Suggested `code` | Frontend Handling |
| :--- | :--- | :--- |
| `401` | `UNAUTHENTICATED` | Redirect to `/sign-in` / OIDC login |
| `403` | `FORBIDDEN_ROLE` / `SCOPE_NOT_APPROVED` | Non-retryable policy/RBAC alert banner |
| `404` | `NOT_FOUND` | Empty / Not Found view |
| `422` | `VALIDATION_ERROR` | Surface field-level errors matching Zod schemas |
| `503` | `WORKER_UNAVAILABLE` | Retryable `ErrorState` or honest `unavailable` stage badge |

---

## 3. Endpoint Inventory (`/api/v1`)

### Auth & Notifications
| Method | Endpoint | Purpose |
| :--- | :--- | :--- |
| `GET` | `/api/v1/auth/me` | Return authenticated user profile (`PlatformUser`) from HttpOnly session cookie |
| `POST` | `/api/v1/auth/logout` | Invalidate server session and clear cookie |
| `GET` | `/api/v1/notifications` | Fetch user notifications (`PlatformNotification[]`) |
| `POST` | `/api/v1/notifications/read-all` | Mark notifications as read |

### Engagements, Scope & Approvals
| Method | Endpoint | Purpose |
| :--- | :--- | :--- |
| `GET` | `/api/v1/engagements` | List engagements with separate `candidateCount` and `validatedCount` |
| `GET` | `/api/v1/engagements/{id}` | Retrieve single engagement and embedded `ScopeAuthorizationPolicy` |
| `POST` | `/api/v1/engagements` | Create engagement (validated against `createEngagementSchema`) and auto-create pending scope approval |
| `PATCH` | `/api/v1/engagements/{id}/scope` | Update `scope.json` policy validated by `03-scripts/validate-scope.py` |
| `GET` | `/api/v1/approvals` | List authorization & risk-acceptance approval requests |
| `POST` | `/api/v1/approvals/{id}/decision` | Approver-only sign-off (`approved`, `rejected`, `changes_requested`) with mandatory audit note |

### Assessments & Live Progress
| Method | Endpoint | Purpose |
| :--- | :--- | :--- |
| `GET` | `/api/v1/assessments/runs` | List assessment runs with honest `running`, `completed`, `partial_coverage`, `failed`, and `unavailable` states |
| `GET` | `/api/v1/assessments/runs/{runId}` | Retrieve stage-by-stage progress, parser `analysisErrors`, and failure diagnostics |
| `GET` | `/api/v1/assessments/runs/{runId}/events` | Optional SSE (`text/event-stream`) or WebSocket for live stage updates |
| `POST` | `/api/v1/assessments/web/runs` | Queue authorized Web VAPT run (`WebAssessmentWizardValues`); verify scope & isolated Colima network before ZAP |
| `POST` | `/api/v1/assessments/android/runs` | Queue authorized Android VAPT run (`AndroidAssessmentWizardValues`) |

### Findings, Source Explorer, Review, Remediation & Retests
| Method | Endpoint | Purpose |
| :--- | :--- | :--- |
| `GET` | `/api/v1/findings` | Query findings supporting server-side search, pagination, sorting, and `isValidated` filtering |
| `GET` | `/api/v1/findings/{findingId}` | Return full `VulnerabilityFinding` including `references[]`, `mappingConfidence`, redacted `evidenceArtifacts[]`, and `timeline[]` |
| `PATCH` | `/api/v1/findings/{findingId}/review` | Pentester-only triage & validation (`pentesterReviewSchema`); sets `isValidated`, `assessedSeverity`, `cvssV4Score` |
| `PATCH` | `/api/v1/findings/{findingId}/remediation` | Developer remediation update (`developerRemediationSchema`); optionally transitions to `ready_for_retest` |
| `GET` | `/api/v1/retests` | List retest queue and historical retest attempts |
| `POST` | `/api/v1/retests/{retestId}/verdict` | Pentester-only retest verdict (`verified_fixed`, `still_vulnerable`, `partial_blocked`) |
| `GET` | `/api/v1/source-explorer/files?engagement={id}` | Return read-only list of backend-verified snapshot files with SHA-256 checksums (`SourceFileNode[]`) |
| `GET` | `/api/v1/source-explorer/file?engagement={id}&path={path}` | Return verified read-only source content; MUST reject path traversal (`..`) and return honest `unavailable` metadata for obfuscated/redacted files |

### Reporting, Toolchain, Users & Audit Logs
| Method | Endpoint | Purpose |
| :--- | :--- | :--- |
| `GET` | `/api/v1/reports` | List generated report artifacts (`ready`, `draft_pending_validation`, `generation_failed`) |
| `POST` | `/api/v1/reports` | Generate executive/technical/developer/WSTG report excluding unvalidated candidates by default |
| `GET` | `/api/v1/coverage/wstg?engagement={id}` | Return OWASP WSTG v4.2 & MASVS coverage matrix rows |
| `GET` | `/api/v1/tools` | Return read-only verification status from `05-config/toolchain-baseline.json`, `05-config/container-images.json`, and worker heartbeats |
| `GET` | `/api/v1/users` | Admin-only user directory with roles and MFA status |
| `PATCH` | `/api/v1/users/{userId}/role` | Admin-only role assignment (audited) |
| `GET` | `/api/v1/audit-logs` | Append-only audit log query (`AuditLogEntry[]`) |

---

## 4. Reference Verification & Mapping Confidence Contract

Every item in `VulnerabilityFinding.references` MUST be validated by the backend before sending to the frontend:

- **`backend_verified`:** Path exists in the pinned read-only engagement snapshot, hash matches the indexed manifest, and line span is within file bounds (or URL origin matches `scope.json` `allowed_origins`). Rendered as a clickable link into `/source-explorer` or `/scope`.
- **`unverified`:** Heuristic or lockfile reference without confirmed reachability or snapshot checksum. Displayed with a dashed warning badge.
- **`unavailable`:** Third-party obfuscated binary (e.g., R8 AAR), out-of-scope infrastructure repo, or policy-redacted test fixture. MUST include a plain-text `unavailableReason` and is rendered non-clickable so users are never sent to broken or fabricated links.

---

## 5. Replacing the Mock Client

To switch `frontend/` from the in-memory demonstration store to FastAPI:

1. Create `src/services/http-client.ts` wrapping `fetch` with `credentials: 'include'`, `AbortSignal`, and `PlatformApiError` parsing.
2. Implement the same method signatures exported by `vaptApi` in `src/services/api-client.ts` against `import.meta.env.VITE_API_BASE_URL ?? '/api/v1'`.
3. Configure Vite `server.proxy['/api']` during local development so cookies remain same-origin without permissive CORS wildcards.
4. Remove the demonstration banner & state simulator when `provenance === 'live_fastapi'`.
