import type {
  ApprovalRequest,
  AssessmentRun,
  AuditLogEntry,
  Engagement,
  PlatformNotification,
  PlatformUser,
  ReportArtifact,
  RetestAttempt,
  SourceFileNode,
  ToolchainEntry,
  VulnerabilityFinding,
  WstgCoverageRow,
} from '@/types/domain';

export const DEMO_USERS: PlatformUser[] = [
  {
    id: 'usr-admin-01',
    name: 'Aarav Mehta',
    email: 'aarav.mehta@vapt-demo.example',
    role: 'administrator',
    team: 'AppSec Platform Engineering',
    status: 'active',
    assignedEngagements: ['ENG-WEB-01', 'ENG-WEB-02', 'ENG-AND-01', 'ENG-WEB-03'],
    mfaEnrolled: true,
    lastActiveAt: '2026-12-22T09:42:00Z',
  },
  {
    id: 'usr-pentest-01',
    name: 'Maya Lin',
    email: 'maya.lin@vapt-demo.example',
    role: 'pentester',
    team: 'Offensive Security Guild',
    status: 'active',
    assignedEngagements: ['ENG-WEB-01', 'ENG-WEB-02', 'ENG-AND-01'],
    mfaEnrolled: true,
    lastActiveAt: '2026-12-22T10:08:00Z',
  },
  {
    id: 'usr-pentest-02',
    name: 'Rohan Kulkarni',
    email: 'rohan.kulkarni@vapt-demo.example',
    role: 'pentester',
    team: 'Mobile & API Security',
    status: 'active',
    assignedEngagements: ['ENG-AND-01', 'ENG-WEB-03'],
    mfaEnrolled: true,
    lastActiveAt: '2026-12-22T08:55:00Z',
  },
  {
    id: 'usr-dev-01',
    name: 'Elena Rostova',
    email: 'elena.rostova@vapt-demo.example',
    role: 'developer',
    team: 'Core Billing & Portal Engineering',
    status: 'active',
    assignedEngagements: ['ENG-WEB-01', 'ENG-WEB-02'],
    mfaEnrolled: true,
    lastActiveAt: '2026-12-22T09:31:00Z',
  },
  {
    id: 'usr-dev-02',
    name: 'Marcus Vance',
    email: 'marcus.vance@vapt-demo.example',
    role: 'developer',
    team: 'Android Clinical Apps',
    status: 'active',
    assignedEngagements: ['ENG-AND-01'],
    mfaEnrolled: false,
    lastActiveAt: '2026-12-21T17:19:00Z',
  },
  {
    id: 'usr-approver-01',
    name: 'Priya Nair',
    email: 'priya.nair@vapt-demo.example',
    role: 'approver',
    team: 'Security Governance & Risk',
    status: 'active',
    assignedEngagements: ['ENG-WEB-01', 'ENG-WEB-02', 'ENG-AND-01', 'ENG-WEB-03'],
    mfaEnrolled: true,
    lastActiveAt: '2026-12-22T09:12:00Z',
  },
  {
    id: 'usr-mgmt-01',
    name: 'David Chen',
    email: 'david.chen@vapt-demo.example',
    role: 'management',
    team: 'VP Engineering & CISO Office',
    status: 'active',
    assignedEngagements: ['ENG-WEB-01', 'ENG-WEB-02', 'ENG-AND-01', 'ENG-WEB-03'],
    mfaEnrolled: true,
    lastActiveAt: '2026-12-22T07:45:00Z',
  },
];

export const INITIAL_ENGAGEMENTS: Engagement[] = [
  {
    id: 'ENG-WEB-01',
    code: 'VAPT-2026-Q4-01',
    name: 'FinLedger Portal Q4 Web & API Assessment',
    application: 'FinLedger Merchant Portal',
    organization: 'Northstar FinTech (Synthetic)',
    stack: 'PHP 8.4 (Laravel) + React 19',
    modules: ['web'],
    environment: 'staging',
    status: 'active',
    authorizationStatus: 'approved',
    leadPentester: 'Maya Lin',
    ownerDeveloper: 'Elena Rostova',
    approver: 'Priya Nair',
    startDate: '2026-12-10',
    targetEndDate: '2026-12-29',
    candidateCount: 4,
    validatedCount: 3,
    criticalHighValidated: 2,
    remediatedCount: 1,
    coveragePercent: 78,
    coverageNote: 'SAST, SCA, Noir API map, and ZAP baseline completed; manual BOLA & business logic in progress.',
    scopePolicy: {
      schemaVersion: 1,
      engagementId: 'ENG-WEB-01',
      environment: 'staging',
      authorization: {
        approved: true,
        approvalReference: 'CAB-2026-0891-SIGNED',
        approverName: 'Priya Nair',
        approvedAt: '2026-12-09T14:20:00Z',
        expiresAt: '2027-01-10T23:59:00Z',
        status: 'approved',
      },
      allowedOrigins: [
        'https://staging-finledger.internal.example',
        'https://api-staging-finledger.internal.example:8443',
      ],
      excludedPaths: ['/api/v1/webhooks/billing-live', '/internal/metrics'],
      allowedAssessmentModes: ['source_sast', 'sca_dependencies', 'api_discovery', 'dast_baseline_isolated', 'manual_api_bruno'],
      allowCrossOriginRedirects: false,
      androidPackageIds: [],
      sourceSnapshotStatus: 'verified_available',
      sourceSnapshotNote: 'Read-only Git snapshot commit 9a4f21c indexed and checksum-verified by backend.',
    },
  },
  {
    id: 'ENG-WEB-02',
    code: 'VAPT-2026-Q4-02',
    name: 'ShopPulse Storefront & Checkout API',
    application: 'ShopPulse Commerce Suite',
    organization: 'Beacon Retail Group (Synthetic)',
    stack: 'MERN (MongoDB, Express, React, Node.js)',
    modules: ['web'],
    environment: 'lab',
    status: 'in_remediation',
    authorizationStatus: 'approved',
    leadPentester: 'Maya Lin',
    ownerDeveloper: 'Elena Rostova',
    approver: 'Priya Nair',
    startDate: '2026-12-01',
    targetEndDate: '2026-12-26',
    candidateCount: 2,
    validatedCount: 3,
    criticalHighValidated: 2,
    remediatedCount: 2,
    coveragePercent: 86,
    coverageNote: 'Latest DAST rerun failed due to isolated network check; static & manual verification complete.',
    scopePolicy: {
      schemaVersion: 1,
      engagementId: 'ENG-WEB-02',
      environment: 'lab',
      authorization: {
        approved: true,
        approvalReference: 'SEC-AUTH-2026-0744',
        approverName: 'Priya Nair',
        approvedAt: '2026-11-30T11:05:00Z',
        expiresAt: '2027-01-05T23:59:00Z',
        status: 'approved',
      },
      allowedOrigins: ['http://shoppulse-lab.internal.example:3000'],
      excludedPaths: ['/healthz'],
      allowedAssessmentModes: ['source_sast', 'sca_dependencies', 'api_discovery', 'dast_baseline_isolated', 'manual_proxy'],
      allowCrossOriginRedirects: false,
      androidPackageIds: [],
      sourceSnapshotStatus: 'verified_available',
      sourceSnapshotNote: 'Local lab source snapshot commit 4d81e09 indexed with backend path mapping.',
    },
  },
  {
    id: 'ENG-AND-01',
    code: 'VAPT-2026-Q4-03',
    name: 'CareTrack Patient Android Mobile VAPT',
    application: 'CareTrack Patient Android',
    organization: 'Helios Digital Health (Synthetic)',
    stack: 'Android (Kotlin 2.1, Jetpack Compose, Retrofit)',
    modules: ['android'],
    environment: 'lab',
    status: 'active',
    authorizationStatus: 'approved',
    leadPentester: 'Rohan Kulkarni',
    ownerDeveloper: 'Marcus Vance',
    approver: 'Priya Nair',
    startDate: '2026-12-12',
    targetEndDate: '2026-12-30',
    candidateCount: 3,
    validatedCount: 3,
    criticalHighValidated: 2,
    remediatedCount: 1,
    coveragePercent: 64,
    coverageNote: 'Static APK, Manifest, and Kotlin decompilation complete; dynamic emulator lab unavailable for SSL pinning check.',
    scopePolicy: {
      schemaVersion: 1,
      engagementId: 'ENG-AND-01',
      environment: 'lab',
      authorization: {
        approved: true,
        approvalReference: 'MOB-ROE-2026-0219',
        approverName: 'Priya Nair',
        approvedAt: '2026-12-11T16:40:00Z',
        expiresAt: '2027-01-15T23:59:00Z',
        status: 'approved',
      },
      allowedOrigins: ['https://mobile-api-lab.caretrack.internal.example'],
      excludedPaths: ['/telemetry/crashlytics'],
      allowedAssessmentModes: ['android_manifest', 'android_static_sast', 'android_jadx_mapping', 'android_sca'],
      allowCrossOriginRedirects: false,
      androidPackageIds: ['com.caretrack.patient.demo'],
      sourceSnapshotStatus: 'partial_decompiled',
      sourceSnapshotNote: 'First-party Kotlin sources verified; third-party payment SDK classes are R8-obfuscated and unavailable for source linking.',
    },
  },
  {
    id: 'ENG-WEB-03',
    code: 'VAPT-2026-Q4-04',
    name: 'VaultGate Partner API Onboarding Review',
    application: 'VaultGate Partner Gateway',
    organization: 'Northstar FinTech (Synthetic)',
    stack: 'PHP 8.3 API + React Admin Console',
    modules: ['web'],
    environment: 'pre-production',
    status: 'awaiting_approval',
    authorizationStatus: 'pending_approval',
    leadPentester: 'Rohan Kulkarni',
    ownerDeveloper: 'Elena Rostova',
    approver: 'Priya Nair',
    startDate: '2026-12-23',
    targetEndDate: '2027-01-12',
    candidateCount: 0,
    validatedCount: 0,
    criticalHighValidated: 0,
    remediatedCount: 0,
    coveragePercent: 0,
    coverageNote: 'Blocked until written scope authorization is approved and source snapshot is uploaded.',
    scopePolicy: {
      schemaVersion: 1,
      engagementId: 'ENG-WEB-03',
      environment: 'pre-production',
      authorization: {
        approved: false,
        approvalReference: 'CAB-2026-0948-DRAFT',
        approverName: null,
        approvedAt: null,
        expiresAt: '2027-01-20T23:59:00Z',
        status: 'pending_approval',
      },
      allowedOrigins: ['https://preprod-vaultgate.internal.example'],
      excludedPaths: ['/sso/saml/live'],
      allowedAssessmentModes: ['source_sast', 'api_discovery', 'sca_dependencies'],
      allowCrossOriginRedirects: false,
      androidPackageIds: [],
      sourceSnapshotStatus: 'unavailable',
      sourceSnapshotNote: 'Source archive has not yet been registered by the backend ingestion worker.',
    },
  },
];

export const INITIAL_APPROVALS: ApprovalRequest[] = [
  {
    id: 'APR-2026-104',
    engagementId: 'ENG-WEB-03',
    engagementName: 'VaultGate Partner API Onboarding Review',
    type: 'scope_authorization',
    requestedBy: 'Rohan Kulkarni',
    requestedAt: '2026-12-21T16:15:00Z',
    approverName: 'Priya Nair',
    status: 'pending',
    riskLevel: 'medium',
    summary: 'Authorize read-only static analysis, Noir endpoint discovery, and dependency scanning for pre-production VaultGate API.',
    scopeDigest: 'sha256:9f2c8d11...44b0 (1 origin, 0 redirects, SAST/SCA/Noir only)',
    expiresAt: '2027-01-20T23:59:00Z',
    decisionNote: '',
  },
  {
    id: 'APR-2026-103',
    engagementId: 'ENG-AND-01',
    engagementName: 'CareTrack Patient Android Mobile VAPT',
    type: 'android_dynamic_lab',
    requestedBy: 'Rohan Kulkarni',
    requestedAt: '2026-12-22T07:30:00Z',
    approverName: 'Priya Nair',
    status: 'pending',
    riskLevel: 'high',
    summary: 'Enable isolated Android emulator dynamic instrumentation window against staging mock API for MASVS-NETWORK TLS verification.',
    scopeDigest: 'sha256:41a7e03c...9d12 (com.caretrack.patient.demo, lab emulator isolated)',
    expiresAt: '2026-12-30T18:00:00Z',
    decisionNote: '',
  },
  {
    id: 'APR-2026-102',
    engagementId: 'ENG-WEB-01',
    engagementName: 'FinLedger Portal Q4 Web & API Assessment',
    type: 'active_dast_window',
    requestedBy: 'Maya Lin',
    requestedAt: '2026-12-18T09:00:00Z',
    approverName: 'Priya Nair',
    status: 'approved',
    riskLevel: 'medium',
    summary: 'Approve ZAP baseline container scan inside internal vapt-lab network for staging FinLedger endpoints.',
    scopeDigest: 'sha256:d810a94b...c7e1 (Internal: true Docker network enforced)',
    expiresAt: '2026-12-29T23:59:00Z',
    decisionNote: 'Approved for isolated staging window only. Active fuzzing of billing webhooks remains prohibited.',
  },
  {
    id: 'APR-2026-101',
    engagementId: 'ENG-WEB-02',
    engagementName: 'ShopPulse Storefront & Checkout API',
    type: 'risk_acceptance',
    requestedBy: 'Elena Rostova',
    requestedAt: '2026-12-19T13:20:00Z',
    approverName: 'Priya Nair',
    status: 'changes_requested',
    riskLevel: 'low',
    summary: 'Temporary 30-day risk acceptance request for legacy promo-banner CORS wildcard header on static CDN route.',
    scopeDigest: 'Finding VAPT-FND-008 (Low severity, public read-only metadata)',
    expiresAt: '2027-01-19T23:59:00Z',
    decisionNote: 'Provide compensating header validation test confirming no authenticated cookies are accepted on that host.',
  },
];

export const INITIAL_RUNS: AssessmentRun[] = [
  {
    id: 'RUN-2026-1222-WEB01',
    engagementId: 'ENG-WEB-01',
    engagementName: 'FinLedger Portal Q4 Web & API Assessment',
    module: 'web',
    workflowPreset: 'professional',
    profileLabel: 'Web Full Baseline (Noir + Opengrep + Trivy + Leak Check + Isolated ZAP)',
    status: 'running',
    startedAt: '2026-12-22T09:58:00Z',
    finishedAt: null,
    triggeredBy: 'Maya Lin',
    isMockDemonstration: true,
    coverageSummary: '4 of 5 stages complete (synthetic demo stream). 2 Opengrep parser warnings require manual coverage check.',
    failureOrWarningReason: 'Synthetic live state: ZAP isolated baseline container is simulated in progress; automated entries are candidates only.',
    totals: {
      endpointsOrComponents: 47,
      candidateFindings: 19,
      analysisErrors: 2,
      redactedLeakSignals: 1,
    },
    stages: [
      {
        id: 'st-1',
        name: 'API Endpoint Discovery',
        tool: 'OWASP Noir 1.6.0',
        category: 'Attack Surface',
        status: 'completed',
        progressPercent: 100,
        durationSec: 14,
        candidateEntries: 47,
        analysisErrors: 0,
        message: 'Mapped 47 PHP Laravel & React API endpoints from verified snapshot 9a4f21c.',
      },
      {
        id: 'st-2',
        name: 'Static Application Security Testing',
        tool: 'Opengrep 2.2.0 (p/security-audit)',
        category: 'SAST',
        status: 'completed_with_warnings',
        progressPercent: 100,
        durationSec: 41,
        candidateEntries: 9,
        analysisErrors: 2,
        message: '9 candidate rules matched; 2 minified vendor bundles skipped with parser warnings.',
      },
      {
        id: 'st-3',
        name: 'Dependency Vulnerability Scan',
        tool: 'Trivy 0.77.0 (fs --scanners vuln)',
        category: 'SCA',
        status: 'completed',
        progressPercent: 100,
        durationSec: 19,
        candidateEntries: 6,
        analysisErrors: 0,
        message: 'Scanned composer.lock and package-lock.json; 6 advisory entries queued for triage.',
      },
      {
        id: 'st-4',
        name: 'Hardcoded Token & Leak Detection',
        tool: 'Gitleaks 8.30.1 (--redact=100)',
        category: 'Leak Hygiene',
        status: 'completed',
        progressPercent: 100,
        durationSec: 8,
        candidateEntries: 1,
        analysisErrors: 0,
        message: '1 redacted test fixture pattern matched; raw values excluded from output.',
      },
      {
        id: 'st-5',
        name: 'Isolated Container DAST Baseline',
        tool: 'OWASP ZAP (ghcr.io/zaproxy/zaproxy@sha256:d0fa70b1)',
        category: 'DAST',
        status: 'running',
        progressPercent: 68,
        durationSec: null,
        candidateEntries: 3,
        analysisErrors: 0,
        message: 'Running passive baseline spider inside internal-only vapt-lab Docker network (demo progress).',
      },
    ],
  },
  {
    id: 'RUN-2026-1221-AND01',
    engagementId: 'ENG-AND-01',
    engagementName: 'CareTrack Patient Android Mobile VAPT',
    module: 'android',
    workflowPreset: 'beginner',
    profileLabel: 'Android Guided Static + Manifest + Source Mapping (MASVS-L2)',
    status: 'partial_coverage',
    startedAt: '2026-12-21T14:10:00Z',
    finishedAt: '2026-12-21T14:16:42Z',
    triggeredBy: 'Rohan Kulkarni',
    isMockDemonstration: true,
    coverageSummary: 'Partial Coverage: Static APK & manifest checks finished, but dynamic emulator verification and 2 obfuscated SDK modules were unavailable.',
    failureOrWarningReason: 'Dynamic Android emulator worker is awaiting approval APR-2026-103; R8-obfuscated payment SDK classes could not be mapped to source.',
    totals: {
      endpointsOrComponents: 23,
      candidateFindings: 11,
      analysisErrors: 3,
      redactedLeakSignals: 0,
    },
    stages: [
      {
        id: 'ast-1',
        name: 'APK Manifest & Component Extraction',
        tool: 'Apktool 2.11 + Manifest Analyzer',
        category: 'Android Components',
        status: 'completed',
        progressPercent: 100,
        durationSec: 11,
        candidateEntries: 23,
        analysisErrors: 0,
        message: 'Enumerated 11 activities, 4 services, 5 broadcast receivers, and 3 content providers.',
      },
      {
        id: 'ast-2',
        name: 'Decompilation & Source Reference Mapping',
        tool: 'JADX 1.5.1',
        category: 'Source Mapping',
        status: 'completed_with_warnings',
        progressPercent: 100,
        durationSec: 63,
        candidateEntries: 4,
        analysisErrors: 3,
        message: 'Mapped first-party Kotlin packages; 3 obfuscated native/SDK classes marked source-unavailable.',
      },
      {
        id: 'ast-3',
        name: 'Mobile SAST & MASVS Static Rules',
        tool: 'MobSF Static + Opengrep Android',
        category: 'Mobile SAST',
        status: 'completed',
        progressPercent: 100,
        durationSec: 49,
        candidateEntries: 5,
        analysisErrors: 0,
        message: 'Flagged exported deep-link activity, WebView JS interface, and unencrypted preference storage.',
      },
      {
        id: 'ast-4',
        name: 'Gradle Dependency Advisory Check',
        tool: 'Trivy 0.77.0',
        category: 'SCA',
        status: 'completed',
        progressPercent: 100,
        durationSec: 18,
        candidateEntries: 2,
        analysisErrors: 0,
        message: '2 library advisories identified; pending exploitability validation.',
      },
      {
        id: 'ast-5',
        name: 'Dynamic Emulator TLS & Runtime Check',
        tool: 'Isolated Android AVD Harness',
        category: 'Mobile DAST',
        status: 'unavailable',
        progressPercent: 0,
        durationSec: null,
        candidateEntries: null,
        analysisErrors: 0,
        message: 'Skipped — dynamic emulator lab offline and pending approval APR-2026-103.',
      },
    ],
  },
  {
    id: 'RUN-2026-1220-WEB02',
    engagementId: 'ENG-WEB-02',
    engagementName: 'ShopPulse Storefront & Checkout API',
    module: 'web',
    workflowPreset: 'professional',
    profileLabel: 'Web Retest Baseline + Isolated ZAP',
    status: 'failed',
    startedAt: '2026-12-20T18:02:00Z',
    finishedAt: '2026-12-20T18:03:18Z',
    triggeredBy: 'Maya Lin',
    isMockDemonstration: true,
    coverageSummary: 'Run Aborted: Safety gate prevented DAST execution because isolated Colima network check failed.',
    failureOrWarningReason: 'Safety Guardrail Triggered: Expected Docker network "vapt-lab" with Internal=true, but Colima context was unreachable. No findings were promoted.',
    totals: {
      endpointsOrComponents: 31,
      candidateFindings: 4,
      analysisErrors: 1,
      redactedLeakSignals: 0,
    },
    stages: [
      {
        id: 'fst-1',
        name: 'API Endpoint Discovery',
        tool: 'OWASP Noir 1.6.0',
        category: 'Attack Surface',
        status: 'completed',
        progressPercent: 100,
        durationSec: 12,
        candidateEntries: 31,
        analysisErrors: 0,
        message: 'Mapped 31 Express.js routes.',
      },
      {
        id: 'fst-2',
        name: 'Static Application Security Testing',
        tool: 'Opengrep 2.2.0',
        category: 'SAST',
        status: 'completed',
        progressPercent: 100,
        durationSec: 27,
        candidateEntries: 4,
        analysisErrors: 0,
        message: 'Completed source scan with 4 candidate entries.',
      },
      {
        id: 'fst-3',
        name: 'Isolated Container DAST Baseline',
        tool: 'OWASP ZAP Container',
        category: 'DAST',
        status: 'failed',
        progressPercent: 12,
        durationSec: 3,
        candidateEntries: null,
        analysisErrors: 1,
        message: 'Aborted: Colima Docker daemon unreachable; refused to fall back to non-isolated bridge network.',
      },
    ],
  },
];

export const SOURCE_FILES: SourceFileNode[] = [
  {
    id: 'src-php-invoice',
    engagementId: 'ENG-WEB-01',
    path: 'app/Http/Controllers/InvoiceExportController.php',
    language: 'php',
    module: 'web',
    verificationStatus: 'backend_verified',
    sha256Prefix: '9a4f21c8e2b1',
    lastSyncedAt: '2026-12-21T11:20:00Z',
    linkedFindingIds: ['VAPT-FND-001', 'VAPT-FND-009'],
    highlightLines: [28, 29, 30, 44, 45],
    content: `<?php

declare(strict_types=1);

namespace App\\Http\\Controllers;

use App\\Models\\Invoice;
use Illuminate\\Http\\JsonResponse;
use Illuminate\\Http\\Request;
use Illuminate\\Support\\Facades\\DB;

final class InvoiceExportController extends Controller
{
    /**
     * Retrieve invoice summary by numeric identifier.
     * SYNTHETIC DEMONSTRATION SOURCE — NOT PRODUCTION CODE.
     */
    public function show(Request $request, string $invoiceId): JsonResponse
    {
        $user = $request->user();

        if ($user === null) {
            return response()->json(['error' => 'Unauthorized'], 401);
        }

        // [VAPT-FND-001] Missing tenant ownership check (BOLA / OWASP API1:2023)
        // Authenticated merchant can enumerate any tenant's invoiceId directly.
        $invoice = Invoice::query()
            ->where('id', (int) $invoiceId)
            ->firstOrFail();

        return response()->json([
            'invoice_id' => $invoice->id,
            'merchant_id' => $invoice->merchant_id,
            'settlement_total' => $invoice->settlement_total,
            'tax_reference' => $invoice->tax_reference,
        ]);
    }

    public function searchByReference(Request $request): JsonResponse
    {
        $ref = (string) $request->query('ref', '');
        // [VAPT-FND-009] Candidate SAST alert: raw orderBy fragment pending pentester validation
        $sortDir = (string) $request->query('sort', 'desc');
        $rows = DB::select("SELECT id, ref_code, status FROM invoices WHERE ref_code = ? ORDER BY created_at {$sortDir}", [$ref]);

        return response()->json(['items' => $rows]);
    }
}
`,
  },
  {
    id: 'src-react-audit-banner',
    engagementId: 'ENG-WEB-01',
    path: 'frontend/src/components/MerchantNoticeBanner.tsx',
    language: 'typescript',
    module: 'web',
    verificationStatus: 'backend_verified',
    sha256Prefix: '71c3ab90f412',
    lastSyncedAt: '2026-12-21T11:20:00Z',
    linkedFindingIds: ['VAPT-FND-002'],
    highlightLines: [18, 19, 20],
    content: `import React from 'react';

interface MerchantNoticeProps {
  noticeTitle: string;
  renderedHtmlBody: string;
}

/**
 * SYNTHETIC DEMONSTRATION SOURCE — NOT PRODUCTION CODE.
 */
export function MerchantNoticeBanner({ noticeTitle, renderedHtmlBody }: MerchantNoticeProps) {
  return (
    <section aria-label="Merchant notification" className="notice-card">
      <h2>{noticeTitle}</h2>
      {/* [VAPT-FND-002] Validated Stored XSS: unsanitized partner markdown HTML rendered directly */}
      <div
        className="notice-body"
        dangerouslySetInnerHTML={{
          __html: renderedHtmlBody,
        }}
      />
    </section>
  );
}
`,
  },
  {
    id: 'src-mern-order-route',
    engagementId: 'ENG-WEB-02',
    path: 'server/routes/ordersLookup.js',
    language: 'javascript',
    module: 'web',
    verificationStatus: 'backend_verified',
    sha256Prefix: '4d81e09b7c32',
    lastSyncedAt: '2026-12-20T09:15:00Z',
    linkedFindingIds: ['VAPT-FND-003'],
    highlightLines: [19, 20, 21, 22],
    content: `const express = require('express');
const Order = require('../models/Order');

const router = express.Router();

/**
 * SYNTHETIC DEMONSTRATION SOURCE — NOT PRODUCTION CODE.
 * Express route for customer order receipt lookup.
 */
router.post('/api/v2/orders/lookup', async (req, res) => {
  try {
    const { orderCode, email } = req.body;

    if (!orderCode || !email) {
      return res.status(400).json({ error: 'orderCode and email are required' });
    }

    // [VAPT-FND-003] Validated NoSQL Operator Injection:
    // req.body objects such as {"$ne": null} bypass string type coercion.
    const order = await Order.findOne({
      orderCode: orderCode,
      customerEmail: email,
    }).lean();

    if (!order) {
      return res.status(404).json({ error: 'Order not found' });
    }

    return res.json({
      orderCode: order.orderCode,
      status: order.status,
      shippingCity: order.shippingCity,
    });
  } catch (err) {
    return res.status(500).json({ error: 'Lookup failure' });
  }
});

module.exports = router;
`,
  },
  {
    id: 'src-android-manifest',
    engagementId: 'ENG-AND-01',
    path: 'app/src/main/AndroidManifest.xml',
    language: 'xml',
    module: 'android',
    verificationStatus: 'backend_verified',
    sha256Prefix: '31fe84c0a119',
    lastSyncedAt: '2026-12-21T14:12:00Z',
    linkedFindingIds: ['VAPT-FND-004', 'VAPT-FND-006'],
    highlightLines: [12, 22, 23, 24, 25],
    content: `<?xml version="1.0" encoding="utf-8"?>
<!-- SYNTHETIC DEMONSTRATION MANIFEST — NOT PRODUCTION APP -->
<manifest xmlns:android="http://schemas.android.com/apk/res/android"
    package="com.caretrack.patient.demo">

    <uses-permission android:name="android.permission.INTERNET" />

    <application
        android:name=".CareTrackApp"
        android:label="CareTrack Patient (Demo)"
        android:allowBackup="true"
        android:usesCleartextTraffic="false">

        <activity
            android:name=".ui.MainActivity"
            android:exported="true">
            <intent-filter>
                <action android:name="android.intent.action.MAIN" />
                <category android:name="android.intent.category.LAUNCHER" />
            </intent-filter>
        </activity>

        <!-- [VAPT-FND-004] Exported activity accepts arbitrary deep-link URL into privileged WebView -->
        <activity
            android:name=".ui.PaymentWebViewActivity"
            android:exported="true">
            <intent-filter>
                <action android:name="android.intent.action.VIEW" />
                <category android:name="android.intent.category.DEFAULT" />
                <category android:name="android.intent.category.BROWSABLE" />
                <data android:scheme="caretrack" android:host="billing" />
            </intent-filter>
        </activity>
    </application>
</manifest>
`,
  },
  {
    id: 'src-android-webview',
    engagementId: 'ENG-AND-01',
    path: 'app/src/main/java/com/caretrack/patient/demo/ui/PaymentWebViewActivity.kt',
    language: 'kotlin',
    module: 'android',
    verificationStatus: 'backend_verified',
    sha256Prefix: '88ca129f6d04',
    lastSyncedAt: '2026-12-21T14:12:00Z',
    linkedFindingIds: ['VAPT-FND-004', 'VAPT-FND-011'],
    highlightLines: [21, 22, 26, 27, 28],
    content: `package com.caretrack.patient.demo.ui

import android.annotation.SuppressLint
import android.os.Bundle
import android.webkit.WebView
import androidx.appcompat.app.AppCompatActivity

/**
 * SYNTHETIC DEMONSTRATION SOURCE — NOT PRODUCTION CODE.
 */
class PaymentWebViewActivity : AppCompatActivity() {

    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val webView = WebView(this)
        setContentView(webView)

        webView.settings.javaScriptEnabled = true
        // [VAPT-FND-011] Candidate check: JS bridge exposed to WebView context
        webView.addJavascriptInterface(BillingBridge(this), "CareTrackBridge")

        // [VAPT-FND-004] Validated High: Unvalidated target_url query parameter loaded
        // with bearer session header into an exported browsable activity.
        val redirectUrl = intent?.data?.getQueryParameter("target_url")
            ?: "https://mobile-api-lab.caretrack.internal.example/billing"

        webView.loadUrl(redirectUrl, mapOf("X-Demo-Session" to "REDACTED_SYNTHETIC_SESSION"))
    }
}
`,
  },
  {
    id: 'src-android-auth-repo',
    engagementId: 'ENG-AND-01',
    path: 'app/src/main/java/com/caretrack/patient/demo/data/AuthRepository.kt',
    language: 'kotlin',
    module: 'android',
    verificationStatus: 'backend_verified',
    sha256Prefix: '2bf907e19c88',
    lastSyncedAt: '2026-12-21T14:12:00Z',
    linkedFindingIds: ['VAPT-FND-005'],
    highlightLines: [18, 19, 20, 21],
    content: `package com.caretrack.patient.demo.data

import android.content.Context

/**
 * SYNTHETIC DEMONSTRATION SOURCE — NOT PRODUCTION CODE.
 */
class AuthRepository(private val context: Context) {

    fun persistSyntheticSessionMarker(sessionMarker: String, patientRef: String) {
        // [VAPT-FND-005] Validated Medium: Plaintext SharedPreferences used alongside
        // android:allowBackup="true" instead of Android Keystore EncryptedSharedPreferences.
        val prefs = context.getSharedPreferences("caretrack_session_store", Context.MODE_PRIVATE)
        prefs.edit()
            .putString("session_marker", sessionMarker)
            .putString("patient_ref", patientRef)
            .apply()
    }
}
`,
  },
];

export const INITIAL_FINDINGS: VulnerabilityFinding[] = [
  {
    id: 'VAPT-FND-001',
    engagementId: 'ENG-WEB-01',
    engagementName: 'FinLedger Portal Q4 Web & API Assessment',
    module: 'web',
    title: 'Broken Object Level Authorization (BOLA) on Invoice Export API',
    affectedComponent: 'GET /api/v1/invoices/{invoiceId} — InvoiceExportController::show',
    discoverySource: 'OWASP Noir + Bruno Manual AuthZ Verification',
    ruleId: 'MANUAL-API1-BOLA',
    isValidated: true,
    validationStatus: 'in_remediation',
    scannerSeverity: 'medium',
    assessedSeverity: 'critical',
    owaspCategory: 'OWASP API1:2023 — Broken Object Level Authorization',
    cwe: 'CWE-639',
    cve: null,
    cvssV4Score: 9.1,
    cvssV4Vector: 'CVSS:4.0/AV:N/AC:L/AT:N/PR:L/UI:N/VC:H/VI:N/VA:N/SC:H/SI:N/SA:N',
    mappingConfidence: 'high',
    mappingConfidenceNote: 'Backend verified route mapping via Noir AST + confirmed exact line range in PHP controller.',
    references: [
      {
        id: 'ref-001-src',
        kind: 'source_file',
        label: 'InvoiceExportController.php (lines 28–30)',
        location: 'app/Http/Controllers/InvoiceExportController.php:28',
        engagementId: 'ENG-WEB-01',
        filePath: 'app/Http/Controllers/InvoiceExportController.php',
        lineStart: 28,
        lineEnd: 30,
        verificationStatus: 'backend_verified',
        mappingConfidence: 'high',
        confidenceScore: 98,
        provenanceNote: 'Path and SHA-256 verified against engagement snapshot 9a4f21c.',
      },
      {
        id: 'ref-001-url',
        kind: 'url_endpoint',
        label: 'GET /api/v1/invoices/{invoiceId}',
        location: 'https://api-staging-finledger.internal.example:8443/api/v1/invoices/1042',
        engagementId: 'ENG-WEB-01',
        httpMethod: 'GET',
        verificationStatus: 'backend_verified',
        mappingConfidence: 'high',
        confidenceScore: 96,
        provenanceNote: 'Origin matches approved scope policy CAB-2026-0891-SIGNED.',
      },
    ],
    technicalDescription:
      'The invoice retrieval endpoint verifies that the caller holds a valid authenticated session but queries Invoice::where("id", $invoiceId) without scoping by $user->merchant_id.',
    expectedBehavior:
      'The API must enforce tenant ownership and return HTTP 403 Forbidden or 404 Not Found when a merchant requests an invoice belonging to another tenant.',
    observedBehavior:
      'Synthetic test account Merchant-A successfully retrieved Merchant-B invoice metadata (tax_reference, settlement_total) by incrementing numeric invoiceId.',
    rootCause:
      'Direct primary-key lookup in InvoiceExportController::show omits Laravel Policy authorization and tenant scoping.',
    businessImpact:
      'Any authenticated low-privilege merchant can enumerate cross-tenant financial settlements and tax identifiers across the platform.',
    remediationGuidance:
      'Enforce merchant_id scoping directly in the query (where("merchant_id", $user->merchant_id)) and register an InvoicePolicy verified with $this->authorize("view", $invoice). Add Bruno multi-tenant negative assertions.',
    remediationCodeExample: `$invoice = Invoice::query()
  ->where('id', (int) $invoiceId)
  ->where('merchant_id', $user->merchant_id)
  ->firstOrFail();`,
    validationLimitations:
      'Verified on staging-finledger synthetic test tenants only; production exposure was not tested per scope rules.',
    evidenceArtifacts: [
      {
        id: 'ev-001-1',
        title: 'Redacted Cross-Tenant Replay (Bruno Lab Assertion)',
        kind: 'http_trace',
        redacted: true,
        summary: 'Merchant-A token requested Merchant-B invoice #1042 and received HTTP 200.',
        snippet: `GET /api/v1/invoices/1042 HTTP/1.1
Host: api-staging-finledger.internal.example:8443
Authorization: Bearer [REDACTED_DEMO_MERCHANT_A]

HTTP/1.1 200 OK
{"invoice_id":1042,"merchant_id":"MCH-DEMO-992","settlement_total":"18420.00","tax_reference":"SYNTH-TAX-8821"}`,
        capturedAt: '2026-12-16T11:24:00Z',
      },
    ],
    assignedPentester: 'Maya Lin',
    assignedDeveloper: 'Elena Rostova',
    slaDueDate: '2026-12-24',
    remediationPrUrl: 'PR#418-enforce-invoice-tenant-scope',
    developerNotes: 'Implemented InvoicePolicy + tenant global scope on staging branch; unit tests green, preparing staging deploy.',
    pentesterNotes: 'Validated with two isolated staging merchant test accounts. Upgraded from scanner Medium heuristic to Critical.',
    identifiedAt: '2026-12-16T11:30:00Z',
    updatedAt: '2026-12-21T16:40:00Z',
    timeline: [
      { id: 't-1', timestamp: '2026-12-16T09:10:00Z', actorName: 'OWASP Noir', actorRole: 'automation', action: 'Endpoint Mapped', detail: 'Discovered GET /api/v1/invoices/{invoiceId} in Laravel router.' },
      { id: 't-2', timestamp: '2026-12-16T11:30:00Z', actorName: 'Maya Lin', actorRole: 'pentester', action: 'Validated Vulnerability', detail: 'Confirmed cross-tenant data access via Bruno test suite; assessed Critical (CVSS 4.0 9.1).' },
      { id: 't-3', timestamp: '2026-12-18T14:05:00Z', actorName: 'Elena Rostova', actorRole: 'developer', action: 'Remediation Started', detail: 'Linked PR#418 adding merchant_id query constraint and policy check.' },
    ],
  },
  {
    id: 'VAPT-FND-002',
    engagementId: 'ENG-WEB-01',
    engagementName: 'FinLedger Portal Q4 Web & API Assessment',
    module: 'web',
    title: 'Stored Cross-Site Scripting (XSS) in Merchant Notice Banner',
    affectedComponent: 'MerchantNoticeBanner.tsx — Partner Notice Feed',
    discoverySource: 'Opengrep SAST + Manual Browser Verification',
    ruleId: 'typescript.react.security.audit.react-dangerouslysetinnerhtml',
    isValidated: true,
    validationStatus: 'ready_for_retest',
    scannerSeverity: 'high',
    assessedSeverity: 'high',
    owaspCategory: 'OWASP Top 10 (2025) A03 — Injection / WSTG-INPV-02',
    cwe: 'CWE-79',
    cve: null,
    cvssV4Score: 8.2,
    cvssV4Vector: 'CVSS:4.0/AV:N/AC:L/AT:N/PR:L/UI:P/VC:H/VI:H/VA:N/SC:L/SI:L/SA:N',
    mappingConfidence: 'high',
    mappingConfidenceNote: 'Exact TSX AST line match verified by backend against commit 9a4f21c.',
    references: [
      {
        id: 'ref-002-src',
        kind: 'source_file',
        label: 'MerchantNoticeBanner.tsx (lines 18–20)',
        location: 'frontend/src/components/MerchantNoticeBanner.tsx:18',
        engagementId: 'ENG-WEB-01',
        filePath: 'frontend/src/components/MerchantNoticeBanner.tsx',
        lineStart: 18,
        lineEnd: 20,
        verificationStatus: 'backend_verified',
        mappingConfidence: 'high',
        confidenceScore: 99,
        provenanceNote: 'Backend verified AST span in MerchantNoticeBanner.tsx.',
      },
      {
        id: 'ref-002-url',
        kind: 'url_endpoint',
        label: 'GET /dashboard/notices',
        location: 'https://staging-finledger.internal.example/dashboard/notices',
        engagementId: 'ENG-WEB-01',
        httpMethod: 'GET',
        verificationStatus: 'backend_verified',
        mappingConfidence: 'medium',
        confidenceScore: 81,
        provenanceNote: 'Inferred from SPA route map and verified during manual browser testing.',
      },
    ],
    technicalDescription:
      'Partner-supplied HTML notice content is rendered via React dangerouslySetInnerHTML without HTML sanitization or strict CSP script-src nonces.',
    expectedBehavior:
      'Untrusted rich text must be rendered as sanitized Markdown or sanitized with a strict DOMPurify allowlist before insertion.',
    observedBehavior:
      'Injecting a benign synthetic verification payload (<img src=x onerror="window.__vaptXssProof=true">) executed script inside the admin review view.',
    rootCause:
      'Absence of DOMPurify sanitization on renderedHtmlBody combined with unsafe-inline CSP directive.',
    businessImpact:
      'A compromised partner account can execute arbitrary JavaScript in FinLedger staff sessions, enabling unauthorized state changes.',
    remediationGuidance:
      'Remove dangerouslySetInnerHTML in favor of structured Markdown rendering or sanitize HTML server-side and client-side with DOMPurify using a minimal tag allowlist. Enforce nonce-based CSP.',
    remediationCodeExample: `import DOMPurify from 'dompurify';
const safeHtml = DOMPurify.sanitize(renderedHtmlBody, { ALLOWED_TAGS: ['b', 'i', 'p', 'a'], ALLOWED_ATTR: ['href'] });`,
    validationLimitations:
      'Tested on staging Chromium build; HttpOnly session cookies prevented cookie exfiltration, but DOM API actions remained exposed.',
    evidenceArtifacts: [
      {
        id: 'ev-002-1',
        title: 'Opengrep Rule Match + DOM Execution Proof',
        kind: 'scanner_match',
        redacted: true,
        summary: 'Matched react-dangerouslysetinnerhtml and verified benign proof marker in isolated Firefox lab profile.',
        snippet: `Rule: typescript.react.security.audit.react-dangerouslysetinnerhtml
File: frontend/src/components/MerchantNoticeBanner.tsx:18
Proof: window.__vaptXssProof === true (benign lab probe)`,
        capturedAt: '2026-12-17T10:05:00Z',
      },
    ],
    assignedPentester: 'Maya Lin',
    assignedDeveloper: 'Elena Rostova',
    slaDueDate: '2026-12-25',
    remediationPrUrl: 'PR#422-sanitize-merchant-notice-html',
    developerNotes: 'Replaced raw HTML injection with DOMPurify allowlist + server-side bleach filter. Deployed to staging build #884.',
    pentesterNotes: 'Confirmed exploitable stored XSS in staging UI. Ready for retest queue.',
    identifiedAt: '2026-12-17T10:12:00Z',
    updatedAt: '2026-12-22T08:15:00Z',
    timeline: [
      { id: 't-201', timestamp: '2026-12-17T08:00:00Z', actorName: 'Opengrep', actorRole: 'automation', action: 'Candidate Raised', detail: 'Flagged dangerouslySetInnerHTML usage.' },
      { id: 't-202', timestamp: '2026-12-17T10:12:00Z', actorName: 'Maya Lin', actorRole: 'pentester', action: 'Validated Vulnerability', detail: 'Verified stored execution via partner notice feed.' },
      { id: 't-203', timestamp: '2026-12-22T08:15:00Z', actorName: 'Elena Rostova', actorRole: 'developer', action: 'Requested Retest', detail: 'Merged PR#422 to staging build #884.' },
    ],
  },
  {
    id: 'VAPT-FND-003',
    engagementId: 'ENG-WEB-02',
    engagementName: 'ShopPulse Storefront & Checkout API',
    module: 'web',
    title: 'NoSQL Query Operator Injection in Order Receipt Lookup',
    affectedComponent: 'POST /api/v2/orders/lookup — server/routes/ordersLookup.js',
    discoverySource: 'Opengrep SAST + Caido Request Replay',
    ruleId: 'javascript.express.mongodb.nosql-injection',
    isValidated: true,
    validationStatus: 'verified_fixed',
    scannerSeverity: 'high',
    assessedSeverity: 'critical',
    owaspCategory: 'OWASP Top 10 (2025) A03 — Injection / WSTG-INPV-05',
    cwe: 'CWE-943',
    cve: null,
    cvssV4Score: 8.7,
    cvssV4Vector: 'CVSS:4.0/AV:N/AC:L/AT:N/PR:N/UI:N/VC:H/VI:N/VA:N/SC:N/SI:N/SA:N',
    mappingConfidence: 'high',
    mappingConfidenceNote: 'Verified route and line range 19–22 in Express backend snapshot 4d81e09.',
    references: [
      {
        id: 'ref-003-src',
        kind: 'source_file',
        label: 'ordersLookup.js (lines 19–22)',
        location: 'server/routes/ordersLookup.js:19',
        engagementId: 'ENG-WEB-02',
        filePath: 'server/routes/ordersLookup.js',
        lineStart: 19,
        lineEnd: 22,
        verificationStatus: 'backend_verified',
        mappingConfidence: 'high',
        confidenceScore: 97,
        provenanceNote: 'SHA-256 verified against lab repository commit 4d81e09.',
      },
      {
        id: 'ref-003-url',
        kind: 'url_endpoint',
        label: 'POST /api/v2/orders/lookup',
        location: 'http://shoppulse-lab.internal.example:3000/api/v2/orders/lookup',
        engagementId: 'ENG-WEB-02',
        httpMethod: 'POST',
        verificationStatus: 'backend_verified',
        mappingConfidence: 'high',
        confidenceScore: 95,
        provenanceNote: 'Verified inside local lab engagement ENG-WEB-02.',
      },
    ],
    technicalDescription:
      'Express JSON body fields orderCode and email are passed directly to Mongoose Order.findOne() without schema validation, permitting MongoDB operator objects.',
    expectedBehavior:
      'Validate request payload strictly with Zod strings and reject nested object keys starting with $.',
    observedBehavior:
      'Sending {"orderCode":{"$ne":""},"email":{"$regex":"@example"}} returned an arbitrary synthetic customer order without knowing the order code.',
    rootCause:
      'Unvalidated JSON object passed straight into Mongoose filter object.',
    businessImpact:
      'Unauthenticated disclosure of customer order status and shipping metadata.',
    remediationGuidance:
      'Validate req.body using Zod z.object({ orderCode: z.string(), email: z.string().email() }) and enable Mongoose sanitizeFilter.',
    remediationCodeExample: `const parsed = lookupSchema.safeParse(req.body);
if (!parsed.success) return res.status(400).json({ error: 'Invalid input' });`,
    validationLimitations: 'Verified inside isolated lab Docker container only.',
    evidenceArtifacts: [
      {
        id: 'ev-003-1',
        title: 'Synthetic Operator Injection Proof & Post-Fix 400 Verification',
        kind: 'retest_log',
        redacted: true,
        summary: 'Retest on build 2.4.1 returned HTTP 400 Bad Request for MongoDB operator payloads.',
        snippet: `POST /api/v2/orders/lookup
{"orderCode":{"$ne":""},"email":{"$ne":""}}
-- Before fix: HTTP 200 OK (returned synthetic order SP-8841)
-- Retest 2026-12-19: HTTP 400 {"error":"orderCode must be a string"}`,
        capturedAt: '2026-12-19T15:02:00Z',
      },
    ],
    assignedPentester: 'Maya Lin',
    assignedDeveloper: 'Elena Rostova',
    slaDueDate: '2026-12-18',
    remediationPrUrl: 'PR#191-zod-validate-order-lookup',
    developerNotes: 'Added strict Zod string parsing and Mongoose sanitizeFilter globally.',
    pentesterNotes: 'Retest confirmed HTTP 400 rejection on all operator payloads. Marked Verified Fixed.',
    identifiedAt: '2026-12-06T13:10:00Z',
    updatedAt: '2026-12-19T15:10:00Z',
    timeline: [
      { id: 't-301', timestamp: '2026-12-06T13:10:00Z', actorName: 'Maya Lin', actorRole: 'pentester', action: 'Validated Vulnerability', detail: 'Confirmed NoSQL operator bypass in lab environment.' },
      { id: 't-302', timestamp: '2026-12-14T16:00:00Z', actorName: 'Elena Rostova', actorRole: 'developer', action: 'Requested Retest', detail: 'Submitted PR#191 with Zod validation.' },
      { id: 't-303', timestamp: '2026-12-19T15:10:00Z', actorName: 'Maya Lin', actorRole: 'pentester', action: 'Verified Fixed', detail: 'Retest passed across 12 operator injection cases.' },
    ],
  },
  {
    id: 'VAPT-FND-004',
    engagementId: 'ENG-AND-01',
    engagementName: 'CareTrack Patient Android Mobile VAPT',
    module: 'android',
    title: 'Exported Deep-Link Activity Loads Arbitrary URL with Session Header in WebView',
    affectedComponent: 'com.caretrack.patient.demo.ui.PaymentWebViewActivity',
    discoverySource: 'Apktool Manifest Analysis + JADX Static Review',
    ruleId: 'MASVS-PLATFORM-1-EXPORTED-WEBVIEW',
    isValidated: true,
    validationStatus: 'validated',
    scannerSeverity: 'high',
    assessedSeverity: 'critical',
    owaspCategory: 'OWASP MASVS-PLATFORM-1 / M8 Security Misconfiguration',
    cwe: 'CWE-939',
    cve: null,
    cvssV4Score: 8.8,
    cvssV4Vector: 'CVSS:4.0/AV:L/AC:L/AT:N/PR:N/UI:A/VC:H/VI:H/VA:N/SC:H/SI:N/SA:N',
    mappingConfidence: 'high',
    mappingConfidenceNote: 'Both AndroidManifest.xml export flag and Kotlin loadUrl() sink verified by backend.',
    references: [
      {
        id: 'ref-004-manifest',
        kind: 'android_component',
        label: 'AndroidManifest.xml — PaymentWebViewActivity (line 24)',
        location: 'app/src/main/AndroidManifest.xml:24',
        engagementId: 'ENG-AND-01',
        filePath: 'app/src/main/AndroidManifest.xml',
        lineStart: 23,
        lineEnd: 31,
        componentType: 'Exported Activity (BROWSABLE)',
        verificationStatus: 'backend_verified',
        mappingConfidence: 'high',
        confidenceScore: 99,
        provenanceNote: 'Extracted from signed demo APK manifest.',
      },
      {
        id: 'ref-004-kt',
        kind: 'source_file',
        label: 'PaymentWebViewActivity.kt (lines 25–28)',
        location: 'app/src/main/java/com/caretrack/patient/demo/ui/PaymentWebViewActivity.kt:25',
        engagementId: 'ENG-AND-01',
        filePath: 'app/src/main/java/com/caretrack/patient/demo/ui/PaymentWebViewActivity.kt',
        lineStart: 25,
        lineEnd: 28,
        verificationStatus: 'backend_verified',
        mappingConfidence: 'high',
        confidenceScore: 96,
        provenanceNote: 'Matched first-party Kotlin source synced to engagement ENG-AND-01.',
      },
    ],
    technicalDescription:
      'PaymentWebViewActivity is marked android:exported="true" with a BROWSABLE deep-link filter and forwards the untrusted target_url query parameter directly to webView.loadUrl() along with custom session headers.',
    expectedBehavior:
      'Deep-link URLs must be validated against an explicit HTTPS origin allowlist before loading in WebView, and session headers must never be attached to unverified origins.',
    observedBehavior:
      'Static trace and manifest inspection confirm any malicious app or webpage invoking caretrack://billing?target_url=https://attacker.example can force the WebView to transmit the session header.',
    rootCause:
      'Missing strict Uri host/scheme allowlist on incoming browsable Intent extras.',
    businessImpact:
      'Session hijacking and unauthorized access to patient billing data via malicious browser links or installed third-party apps.',
    remediationGuidance:
      'Validate Uri.parse(redirectUrl) ensuring scheme == "https" and host == "mobile-api-lab.caretrack.internal.example", remove JavascriptInterface from untrusted pages, or migrate billing checkout to Chrome Custom Tabs.',
    remediationCodeExample: `val uri = Uri.parse(redirectUrl)
require(uri.scheme == "https" && uri.host == ALLOWED_BILLING_HOST) { "Blocked untrusted redirect" }`,
    validationLimitations:
      'Static validation complete; live runtime ADB intent replay awaits dynamic emulator approval APR-2026-103.',
    evidenceArtifacts: [
      {
        id: 'ev-004-1',
        title: 'Manifest Intent-Filter & Sink Trace',
        kind: 'manifest_excerpt',
        redacted: true,
        summary: 'Browsable caretrack://billing intent resolves directly to loadUrl(redirectUrl, headers).',
        snippet: `<activity android:name=".ui.PaymentWebViewActivity" android:exported="true">
  <data android:scheme="caretrack" android:host="billing" />
</activity>
Sink: webView.loadUrl(redirectUrl, mapOf("X-Demo-Session" to "[REDACTED]"))`,
        capturedAt: '2026-12-21T14:40:00Z',
      },
    ],
    assignedPentester: 'Rohan Kulkarni',
    assignedDeveloper: 'Marcus Vance',
    slaDueDate: '2026-12-26',
    remediationPrUrl: null,
    developerNotes: 'Acknowledged; evaluating switch to Android Custom Tabs for billing flow.',
    pentesterNotes: 'High-confidence exploitable path even prior to emulator replay. Prioritized for immediate engineering remediation.',
    identifiedAt: '2026-12-21T14:45:00Z',
    updatedAt: '2026-12-22T07:50:00Z',
    timeline: [
      { id: 't-401', timestamp: '2026-12-21T14:15:00Z', actorName: 'MobSF Static', actorRole: 'automation', action: 'Candidate Raised', detail: 'Detected exported browsable activity with WebView.' },
      { id: 't-402', timestamp: '2026-12-21T14:45:00Z', actorName: 'Rohan Kulkarni', actorRole: 'pentester', action: 'Validated Vulnerability', detail: 'Verified unsanitized target_url sink carrying session header.' },
    ],
  },
  {
    id: 'VAPT-FND-005',
    engagementId: 'ENG-AND-01',
    engagementName: 'CareTrack Patient Android Mobile VAPT',
    module: 'android',
    title: 'Unencrypted Session Marker in SharedPreferences with android:allowBackup="true"',
    affectedComponent: 'AuthRepository.kt + AndroidManifest.xml',
    discoverySource: 'MobSF Static + Manual Kotlin Review',
    ruleId: 'MASVS-STORAGE-1-PLAINTEXT-PREFS',
    isValidated: true,
    validationStatus: 'in_remediation',
    scannerSeverity: 'medium',
    assessedSeverity: 'high',
    owaspCategory: 'OWASP MASVS-STORAGE-1 / M9 Insecure Data Storage',
    cwe: 'CWE-312',
    cve: null,
    cvssV4Score: 6.9,
    cvssV4Vector: 'CVSS:4.0/AV:L/AC:L/AT:N/PR:L/UI:N/VC:H/VI:N/VA:N/SC:N/SI:N/SA:N',
    mappingConfidence: 'high',
    mappingConfidenceNote: 'Verified in both AuthRepository.kt (lines 18–21) and AndroidManifest.xml (line 11).',
    references: [
      {
        id: 'ref-005-kt',
        kind: 'source_file',
        label: 'AuthRepository.kt (lines 18–21)',
        location: 'app/src/main/java/com/caretrack/patient/demo/data/AuthRepository.kt:18',
        engagementId: 'ENG-AND-01',
        filePath: 'app/src/main/java/com/caretrack/patient/demo/data/AuthRepository.kt',
        lineStart: 18,
        lineEnd: 21,
        verificationStatus: 'backend_verified',
        mappingConfidence: 'high',
        confidenceScore: 98,
        provenanceNote: 'Verified Kotlin source reference.',
      },
      {
        id: 'ref-005-manifest',
        kind: 'android_component',
        label: 'AndroidManifest.xml — allowBackup="true" (line 11)',
        location: 'app/src/main/AndroidManifest.xml:11',
        engagementId: 'ENG-AND-01',
        filePath: 'app/src/main/AndroidManifest.xml',
        lineStart: 11,
        lineEnd: 12,
        componentType: 'Application Manifest Flag',
        verificationStatus: 'backend_verified',
        mappingConfidence: 'high',
        confidenceScore: 99,
        provenanceNote: 'Verified manifest configuration.',
      },
    ],
    technicalDescription:
      'Session markers and patient reference IDs are written to plaintext SharedPreferences while android:allowBackup="true" permits extraction via ADB/cloud backups.',
    expectedBehavior:
      'Store sensitive tokens using Android Keystore-backed encryption and disable backups (android:allowBackup="false") or define strict data_extraction_rules.xml exclusions.',
    observedBehavior:
      'Code inspection confirms MODE_PRIVATE XML storage with no encryption and backup enabled.',
    rootCause:
      'Legacy SharedPreferences helper used without Keystore encryption or backup exclusion rules.',
    businessImpact:
      'Device backups or rooted device access expose active patient session markers and identifiers.',
    remediationGuidance:
      'Set android:allowBackup="false", configure dataExtractionRules, and encrypt local session tokens with Android Keystore / Tink.',
    validationLimitations: 'Static source verification complete; post-fix backup extraction check scheduled for retest.',
    evidenceArtifacts: [
      {
        id: 'ev-005-1',
        title: 'SharedPreferences Write Call',
        kind: 'code_excerpt',
        redacted: true,
        summary: 'Plaintext putString() write to caretrack_session_store.xml.',
        snippet: `val prefs = context.getSharedPreferences("caretrack_session_store", Context.MODE_PRIVATE)
prefs.edit().putString("session_marker", sessionMarker).apply()`,
        capturedAt: '2026-12-21T15:00:00Z',
      },
    ],
    assignedPentester: 'Rohan Kulkarni',
    assignedDeveloper: 'Marcus Vance',
    slaDueDate: '2026-12-28',
    remediationPrUrl: 'PR#88-keystore-session-storage',
    developerNotes: 'Migrating storage wrapper to Tink + Android Keystore and setting allowBackup=false.',
    pentesterNotes: 'Validated across manifest and repository code.',
    identifiedAt: '2026-12-21T15:05:00Z',
    updatedAt: '2026-12-22T08:40:00Z',
    timeline: [
      { id: 't-501', timestamp: '2026-12-21T15:05:00Z', actorName: 'Rohan Kulkarni', actorRole: 'pentester', action: 'Validated Vulnerability', detail: 'Confirmed insecure local storage + backup enabled.' },
      { id: 't-502', timestamp: '2026-12-22T08:40:00Z', actorName: 'Marcus Vance', actorRole: 'developer', action: 'Remediation Started', detail: 'Opened PR#88 for Keystore migration.' },
    ],
  },
  {
    id: 'VAPT-FND-006',
    engagementId: 'ENG-AND-01',
    engagementName: 'CareTrack Patient Android Mobile VAPT',
    module: 'android',
    title: 'Obfuscated Third-Party Payment SDK Uses Deprecated Weak Cipher Suite',
    affectedComponent: 'libpaymentsdk_r8.aar (Obfuscated Class a.b.c.CryptoBridge)',
    discoverySource: 'MobSF Bytecode Heuristic + Trivy SCA',
    ruleId: 'ANDROID-CRYPTO-ECB-HEURISTIC',
    isValidated: true,
    validationStatus: 'validated',
    scannerSeverity: 'medium',
    assessedSeverity: 'medium',
    owaspCategory: 'OWASP MASVS-CRYPTO-1 / M10 Insufficient Cryptography',
    cwe: 'CWE-327',
    cve: null,
    cvssV4Score: 5.4,
    cvssV4Vector: 'CVSS:4.0/AV:L/AC:H/AT:P/PR:N/UI:N/VC:H/VI:N/VA:N/SC:N/SI:N/SA:N',
    mappingConfidence: 'unavailable',
    mappingConfidenceNote: 'Source mapping unavailable: vendor AAR is distributed compiled and R8-obfuscated without debug symbols.',
    references: [
      {
        id: 'ref-006-unavail',
        kind: 'source_file',
        label: 'a/b/c/CryptoBridge.class (Source Unavailable)',
        location: 'third_party/libpaymentsdk_r8.aar!/a/b/c/CryptoBridge.class',
        engagementId: 'ENG-AND-01',
        verificationStatus: 'unavailable',
        mappingConfidence: 'unavailable',
        provenanceNote: 'Decompiler output cannot be verified against first-party source control.',
        unavailableReason: 'Third-party binary SDK is R8-obfuscated and excluded from first-party source snapshots. Request vendor advisory or upgrade SDK to v4.2+.',
      },
    ],
    technicalDescription:
      'Bytecode inspection inside the bundled third-party payment AAR detected Cipher.getInstance("AES/ECB/PKCS5Padding").',
    expectedBehavior:
      'Symmetric encryption must use authenticated encryption (AES-GCM) with unique random IVs.',
    observedBehavior:
      'Bytecode constant pool confirms AES/ECB invocation inside obfuscated vendor helper.',
    rootCause:
      'Outdated vendor payment SDK v3.8.1 bundled via Gradle dependency.',
    businessImpact:
      'Deterministic ECB ciphertext leaks block-level patterns if used on locally cached payment metadata.',
    remediationGuidance:
      'Upgrade com.vendor-payments.example:sdk-android from 3.8.1 to 4.2.0 and confirm AES/GCM migration in vendor release notes.',
    validationLimitations:
      'Because vendor source code is unavailable, exact call-site data sensitivity could only be partially assessed from bytecode.',
    evidenceArtifacts: [
      {
        id: 'ev-006-1',
        title: 'Bytecode Constant Match (Redacted)',
        kind: 'scanner_match',
        redacted: true,
        summary: 'Found AES/ECB/PKCS5Padding string constant inside third-party AAR.',
        snippet: `Artifact: libpaymentsdk_r8.aar (v3.8.1)
Method: a.b.c.CryptoBridge.encryptPayload([B)[B
Instruction: const-string v0, "AES/ECB/PKCS5Padding"`,
        capturedAt: '2026-12-21T15:30:00Z',
      },
    ],
    assignedPentester: 'Rohan Kulkarni',
    assignedDeveloper: 'Marcus Vance',
    slaDueDate: '2027-01-04',
    remediationPrUrl: null,
    developerNotes: '',
    pentesterNotes: 'Honest mapping limitation documented: source explorer cannot open vendor AAR.',
    identifiedAt: '2026-12-21T15:35:00Z',
    updatedAt: '2026-12-21T16:10:00Z',
    timeline: [
      { id: 't-601', timestamp: '2026-12-21T15:35:00Z', actorName: 'Rohan Kulkarni', actorRole: 'pentester', action: 'Validated with Limitations', detail: 'Verified bytecode ECB usage; flagged source reference unavailable.' },
    ],
  },
  {
    id: 'VAPT-FND-007',
    engagementId: 'ENG-WEB-02',
    engagementName: 'ShopPulse Storefront & Checkout API',
    module: 'web',
    title: 'Missing Rate Limiting on Password Reset & Coupon Enumeration Endpoint',
    affectedComponent: 'POST /api/v2/auth/reset-request',
    discoverySource: 'Bruno API Verification Suite',
    ruleId: 'OWASP-API4-RATE-LIMIT',
    isValidated: true,
    validationStatus: 'ready_for_retest',
    scannerSeverity: 'low',
    assessedSeverity: 'medium',
    owaspCategory: 'OWASP API4:2023 — Unrestricted Resource Consumption',
    cwe: 'CWE-770',
    cve: null,
    cvssV4Score: 5.8,
    cvssV4Vector: 'CVSS:4.0/AV:N/AC:L/AT:N/PR:N/UI:N/VC:N/VI:N/VA:M/SC:N/SI:N/SA:L',
    mappingConfidence: 'medium',
    mappingConfidenceNote: 'Endpoint confirmed via runtime replay; rate-limit middleware lives in reverse-proxy config outside app repo.',
    references: [
      {
        id: 'ref-007-url',
        kind: 'url_endpoint',
        label: 'POST /api/v2/auth/reset-request',
        location: 'http://shoppulse-lab.internal.example:3000/api/v2/auth/reset-request',
        engagementId: 'ENG-WEB-02',
        httpMethod: 'POST',
        verificationStatus: 'backend_verified',
        mappingConfidence: 'medium',
        confidenceScore: 76,
        provenanceNote: 'Verified against allowed lab origin; gateway rate-limit source repository not linked.',
      },
      {
        id: 'ref-007-unavail',
        kind: 'source_file',
        label: 'gateway/nginx-rate-limit.conf (Infrastructure Repo Not Linked)',
        location: 'infra/gateway/nginx-rate-limit.conf',
        engagementId: 'ENG-WEB-02',
        verificationStatus: 'unavailable',
        mappingConfidence: 'unavailable',
        provenanceNote: 'Infrastructure repository is outside this application snapshot.',
        unavailableReason: 'Reverse-proxy configuration resides in a separate infrastructure repository not mounted in the engagement source snapshot.',
      },
    ],
    technicalDescription:
      'The password reset request endpoint accepted 50 consecutive synthetic requests in 10 seconds with HTTP 200 and no 429 throttling headers.',
    expectedBehavior:
      'Apply sliding-window rate limits per IP and normalized account identifier returning HTTP 429 Too Many Requests with Retry-After.',
    observedBehavior:
      '50/50 requests succeeded with identical 200 responses and no rate-limit headers.',
    rootCause:
      'express-rate-limit middleware omitted from auth route group.',
    businessImpact:
      'Enables email-flooding abuse and automated account targeting.',
    remediationGuidance:
      'Apply express-rate-limit (e.g., 5 requests / 15 minutes per key) backed by Redis in staging/production.',
    validationLimitations: 'Tested at controlled low burst (50 req / 10s) inside local lab only.',
    evidenceArtifacts: [
      {
        id: 'ev-007-1',
        title: 'Bruno Controlled Burst Summary',
        kind: 'http_trace',
        redacted: true,
        summary: '50 consecutive POST requests returned 200 OK; 0 HTTP 429 responses.',
        snippet: `Target: http://shoppulse-lab.internal.example:3000/api/v2/auth/reset-request
Burst: 50 requests / 10s -> 50x HTTP 200, 0x HTTP 429`,
        capturedAt: '2026-12-10T10:20:00Z',
      },
    ],
    assignedPentester: 'Maya Lin',
    assignedDeveloper: 'Elena Rostova',
    slaDueDate: '2026-12-23',
    remediationPrUrl: 'PR#205-auth-rate-limiter',
    developerNotes: 'Added express-rate-limit on /api/v2/auth/* returning 429 + RateLimit headers.',
    pentesterNotes: 'Queued for retest verification.',
    identifiedAt: '2026-12-10T10:30:00Z',
    updatedAt: '2026-12-21T12:00:00Z',
    timeline: [
      { id: 't-701', timestamp: '2026-12-10T10:30:00Z', actorName: 'Maya Lin', actorRole: 'pentester', action: 'Validated Vulnerability', detail: 'Confirmed missing rate limits on auth reset endpoint.' },
      { id: 't-702', timestamp: '2026-12-21T12:00:00Z', actorName: 'Elena Rostova', actorRole: 'developer', action: 'Requested Retest', detail: 'Merged PR#205 into lab container image.' },
    ],
  },
  {
    id: 'VAPT-FND-008',
    engagementId: 'ENG-WEB-02',
    engagementName: 'ShopPulse Storefront & Checkout API',
    module: 'web',
    title: 'Permissive Wildcard Access-Control-Allow-Origin on Public Promo Metadata',
    affectedComponent: 'GET /api/v2/public/promos',
    discoverySource: 'OWASP ZAP Baseline',
    ruleId: 'ZAP-10098-CORS-WILDCARD',
    isValidated: true,
    validationStatus: 'risk_accepted',
    scannerSeverity: 'medium',
    assessedSeverity: 'low',
    owaspCategory: 'OWASP WSTG-CLNT-07 — Cross-Origin Resource Sharing',
    cwe: 'CWE-942',
    cve: null,
    cvssV4Score: 2.3,
    cvssV4Vector: 'CVSS:4.0/AV:N/AC:L/AT:N/PR:N/UI:N/VC:L/VI:N/VA:N/SC:N/SI:N/SA:N',
    mappingConfidence: 'medium',
    mappingConfidenceNote: 'Verified via ZAP response header trace; Access-Control-Allow-Credentials is absent.',
    references: [
      {
        id: 'ref-008-url',
        kind: 'url_endpoint',
        label: 'GET /api/v2/public/promos',
        location: 'http://shoppulse-lab.internal.example:3000/api/v2/public/promos',
        engagementId: 'ENG-WEB-02',
        httpMethod: 'GET',
        verificationStatus: 'backend_verified',
        mappingConfidence: 'medium',
        confidenceScore: 84,
        provenanceNote: 'Observed on public unauthenticated catalog route.',
      },
    ],
    technicalDescription:
      'Public promotional banner endpoint returns Access-Control-Allow-Origin: * without credentials.',
    expectedBehavior:
      'Restrict CORS origins to explicit storefront domains where feasible.',
    observedBehavior:
      'Wildcard CORS header present on unauthenticated marketing JSON.',
    rootCause: 'Global CORS helper applied to public marketing route.',
    businessImpact:
      'Negligible — data is intentionally public and credentials are not permitted.',
    remediationGuidance: 'Restrict to storefront origins during next API gateway release.',
    validationLimitations: 'Verified no Set-Cookie or Allow-Credentials headers on endpoint.',
    evidenceArtifacts: [],
    assignedPentester: 'Maya Lin',
    assignedDeveloper: 'Elena Rostova',
    slaDueDate: null,
    remediationPrUrl: null,
    developerNotes: 'Public catalog data; tracked under APR-2026-101.',
    pentesterNotes: 'Downgraded from ZAP Medium to Low; pending formal compensating check.',
    identifiedAt: '2026-12-09T11:00:00Z',
    updatedAt: '2026-12-19T13:20:00Z',
    timeline: [
      { id: 't-801', timestamp: '2026-12-09T11:00:00Z', actorName: 'Maya Lin', actorRole: 'pentester', action: 'Assessed Low', detail: 'Confirmed public-only data without credentialed CORS.' },
    ],
  },
  // --- AUTOMATED CANDIDATE FINDINGS (UNVERIFIED — CLEARLY DISTINGUISHED) ---
  {
    id: 'VAPT-CND-009',
    engagementId: 'ENG-WEB-01',
    engagementName: 'FinLedger Portal Q4 Web & API Assessment',
    module: 'web',
    title: 'Candidate: Dynamic ORDER BY Fragment Interpolation in Raw SQL Query',
    affectedComponent: 'InvoiceExportController.php::searchByReference (line 44)',
    discoverySource: 'Opengrep SAST (Automated Candidate)',
    ruleId: 'php.lang.security.injection.tainted-sql-string',
    isValidated: false,
    validationStatus: 'candidate_unverified',
    scannerSeverity: 'high',
    assessedSeverity: null,
    owaspCategory: 'OWASP Top 10 (2025) A03 — Injection (Candidate)',
    cwe: 'CWE-89',
    cve: null,
    cvssV4Score: null,
    cvssV4Vector: null,
    mappingConfidence: 'high',
    mappingConfidenceNote: 'Exact PHP AST line match verified by backend; exploitability still requires pentester validation.',
    references: [
      {
        id: 'ref-009-src',
        kind: 'source_file',
        label: 'InvoiceExportController.php (lines 44–45)',
        location: 'app/Http/Controllers/InvoiceExportController.php:44',
        engagementId: 'ENG-WEB-01',
        filePath: 'app/Http/Controllers/InvoiceExportController.php',
        lineStart: 44,
        lineEnd: 45,
        verificationStatus: 'backend_verified',
        mappingConfidence: 'high',
        confidenceScore: 95,
        provenanceNote: 'Backend verified source span; scanner finding has NOT yet been manually validated.',
      },
    ],
    technicalDescription:
      'Automated Opengrep rule matched string interpolation of $sortDir inside DB::select() ORDER BY clause. Requires manual validation to verify middleware allowlisting and exploitability.',
    expectedBehavior:
      'Sort direction must be strictly allowlisted to "asc" or "desc" before query execution.',
    observedBehavior:
      'Unverified — automated static match only. Manual testing not yet executed.',
    rootCause:
      'Pending pentester review of route middleware and query builder usage.',
    businessImpact:
      'Potentially High (SQL injection in ORDER BY) if $sortDir is not constrained by upstream request validation.',
    remediationGuidance:
      'Replace string interpolation with explicit allowlist ($sortDir === "asc" ? "ASC" : "DESC") or Eloquent orderBy().',
    validationLimitations:
      'Automated SAST candidate only; do not include in final validated report until manually verified.',
    evidenceArtifacts: [
      {
        id: 'ev-009-1',
        title: 'Opengrep Candidate Rule Output',
        kind: 'scanner_match',
        redacted: true,
        summary: 'Interpolated $sortDir variable passed to DB::select().',
        snippet: `Rule: php.lang.security.injection.tainted-sql-string
Line 45: DB::select("SELECT id, ref_code, status FROM invoices WHERE ref_code = ? ORDER BY created_at {$sortDir}", [$ref]);`,
        capturedAt: '2026-12-22T09:59:00Z',
      },
    ],
    assignedPentester: 'Maya Lin',
    assignedDeveloper: null,
    slaDueDate: null,
    remediationPrUrl: null,
    developerNotes: '',
    pentesterNotes: '',
    identifiedAt: '2026-12-22T09:59:00Z',
    updatedAt: '2026-12-22T09:59:00Z',
    timeline: [
      { id: 't-901', timestamp: '2026-12-22T09:59:00Z', actorName: 'Opengrep', actorRole: 'automation', action: 'Automated Candidate Created', detail: 'Awaiting pentester triage in review workspace.' },
    ],
  },
  {
    id: 'VAPT-CND-010',
    engagementId: 'ENG-WEB-01',
    engagementName: 'FinLedger Portal Q4 Web & API Assessment',
    module: 'web',
    title: 'Candidate: Transitive Dependency Advisory in symfony/http-foundation',
    affectedComponent: 'composer.lock — symfony/http-foundation@6.4.8',
    discoverySource: 'Trivy SCA (Automated Candidate)',
    ruleId: 'TRIVY-COMPOSER-CVE-2026-0001-DEMO',
    isValidated: false,
    validationStatus: 'candidate_unverified',
    scannerSeverity: 'high',
    assessedSeverity: null,
    owaspCategory: 'OWASP Top 10 (2025) A06 — Vulnerable & Outdated Components (Candidate)',
    cwe: 'CWE-444',
    cve: 'CVE-2026-00001-DEMO',
    cvssV4Score: null,
    cvssV4Vector: null,
    mappingConfidence: 'medium',
    mappingConfidenceNote: 'Package version matched in composer.lock; reachability from FinLedger routes not yet verified.',
    references: [
      {
        id: 'ref-010-dep',
        kind: 'dependency',
        label: 'composer.lock — symfony/http-foundation@6.4.8',
        location: 'composer.lock#symfony/http-foundation',
        engagementId: 'ENG-WEB-01',
        verificationStatus: 'unverified',
        mappingConfidence: 'medium',
        confidenceScore: 72,
        provenanceNote: 'Lockfile match only; code reachability unverified.',
      },
    ],
    technicalDescription:
      'Synthetic Trivy SCA candidate reporting a header parsing advisory in symfony/http-foundation 6.4.8. Reachability depends on trusted proxy configuration.',
    expectedBehavior: 'Keep framework dependencies patched to supported maintenance releases.',
    observedBehavior: 'Unverified — lockfile version match only.',
    rootCause: 'Pinned composer.lock dependency behind latest patch release.',
    businessImpact: 'Pending reachability validation against trusted proxy configuration.',
    remediationGuidance: 'Verify reachability and upgrade symfony/http-foundation to patched version.',
    validationLimitations: 'Dependency lockfile match does not automatically prove runtime exploitability.',
    evidenceArtifacts: [],
    assignedPentester: 'Maya Lin',
    assignedDeveloper: null,
    slaDueDate: null,
    remediationPrUrl: null,
    developerNotes: '',
    pentesterNotes: '',
    identifiedAt: '2026-12-22T10:00:00Z',
    updatedAt: '2026-12-22T10:00:00Z',
    timeline: [
      { id: 't-1001', timestamp: '2026-12-22T10:00:00Z', actorName: 'Trivy SCA', actorRole: 'automation', action: 'Automated Candidate Created', detail: 'Advisory flagged in composer.lock.' },
    ],
  },
  {
    id: 'VAPT-CND-011',
    engagementId: 'ENG-AND-01',
    engagementName: 'CareTrack Patient Android Mobile VAPT',
    module: 'android',
    title: 'Candidate: JavaScript Interface Exposed to Payment WebView',
    affectedComponent: 'PaymentWebViewActivity.kt — CareTrackBridge (line 21)',
    discoverySource: 'Opengrep Android SAST (Automated Candidate)',
    ruleId: 'kotlin.android.webview.add-javascript-interface',
    isValidated: false,
    validationStatus: 'in_review',
    scannerSeverity: 'high',
    assessedSeverity: null,
    owaspCategory: 'OWASP MASVS-PLATFORM-2 — WebViews (Candidate)',
    cwe: 'CWE-749',
    cve: null,
    cvssV4Score: null,
    cvssV4Vector: null,
    mappingConfidence: 'high',
    mappingConfidenceNote: 'Exact Kotlin call site verified by backend; exposed @JavascriptInterface methods still under manual audit.',
    references: [
      {
        id: 'ref-011-kt',
        kind: 'source_file',
        label: 'PaymentWebViewActivity.kt (line 21)',
        location: 'app/src/main/java/com/caretrack/patient/demo/ui/PaymentWebViewActivity.kt:21',
        engagementId: 'ENG-AND-01',
        filePath: 'app/src/main/java/com/caretrack/patient/demo/ui/PaymentWebViewActivity.kt',
        lineStart: 20,
        lineEnd: 22,
        verificationStatus: 'backend_verified',
        mappingConfidence: 'high',
        confidenceScore: 94,
        provenanceNote: 'Backend verified Kotlin AST reference.',
      },
    ],
    technicalDescription:
      'Automated mobile SAST flagged addJavascriptInterface(BillingBridge(this), "CareTrackBridge") inside PaymentWebViewActivity. Reviewing which @JavascriptInterface methods are exposed if chained with VAPT-FND-004.',
    expectedBehavior: 'Avoid exposing native bridges to untrusted or externally controllable WebView URLs.',
    observedBehavior: 'In review — auditing BillingBridge method surface.',
    rootCause: 'Native JS bridge attached unconditionally before origin validation.',
    businessImpact: 'Could escalate WebView redirect into native Android bridge invocation if privileged methods exist.',
    remediationGuidance: 'Restrict bridge registration strictly to verified internal origins or remove addJavascriptInterface entirely.',
    validationLimitations: 'Currently under manual pentester inspection; not yet promoted to validated vulnerability.',
    evidenceArtifacts: [],
    assignedPentester: 'Rohan Kulkarni',
    assignedDeveloper: null,
    slaDueDate: null,
    remediationPrUrl: null,
    developerNotes: '',
    pentesterNotes: 'Reviewing BillingBridge.kt methods to determine standalone vs chained impact with VAPT-FND-004.',
    identifiedAt: '2026-12-21T14:16:00Z',
    updatedAt: '2026-12-22T09:05:00Z',
    timeline: [
      { id: 't-1101', timestamp: '2026-12-21T14:16:00Z', actorName: 'Opengrep Android', actorRole: 'automation', action: 'Automated Candidate Created', detail: 'Matched addJavascriptInterface call.' },
      { id: 't-1102', timestamp: '2026-12-22T09:05:00Z', actorName: 'Rohan Kulkarni', actorRole: 'pentester', action: 'Started Manual Review', detail: 'Checking bridge methods and chaining with VAPT-FND-004.' },
    ],
  },
  {
    id: 'VAPT-CND-012',
    engagementId: 'ENG-WEB-01',
    engagementName: 'FinLedger Portal Q4 Web & API Assessment',
    module: 'web',
    title: 'Candidate: Redacted High-Entropy String in Unit Test Fixture',
    affectedComponent: 'tests/Fixtures/MockWebhookPayload.php (Redacted)',
    discoverySource: 'Gitleaks 8.30.1 (--redact=100)',
    ruleId: 'generic-api-key-fixture',
    isValidated: false,
    validationStatus: 'false_positive',
    scannerSeverity: 'high',
    assessedSeverity: 'informational',
    owaspCategory: 'OWASP WSTG-CONF-04 — Backup & Unreferenced Files',
    cwe: 'CWE-798',
    cve: null,
    cvssV4Score: 0.0,
    cvssV4Vector: null,
    mappingConfidence: 'low',
    mappingConfidenceNote: 'Fixture path confirmed outside production deployment bundle; raw string redacted by scanner.',
    references: [
      {
        id: 'ref-012-unavail',
        kind: 'source_file',
        label: 'tests/Fixtures/MockWebhookPayload.php (Excluded Test Fixture)',
        location: 'tests/Fixtures/MockWebhookPayload.php:14',
        engagementId: 'ENG-WEB-01',
        verificationStatus: 'unavailable',
        mappingConfidence: 'low',
        confidenceScore: 42,
        provenanceNote: 'Test fixtures are redacted and excluded from browser code preview by evidence hygiene policy.',
        unavailableReason: 'Redacted by Gitleaks --redact=100 and withheld from Source Explorer by platform evidence-hygiene policy.',
      },
    ],
    technicalDescription:
      'Gitleaks flagged a placeholder signing string in a PHPUnit fixture. Pentester verified it is a synthetic test constant not accepted by staging or production.',
    expectedBehavior: 'Use clearly marked dummy test constants that do not resemble live API keys.',
    observedBehavior: 'Confirmed non-functional unit test fixture; rejected as False Positive.',
    rootCause: 'Synthetic test fixture matched generic entropy rule.',
    businessImpact: 'None — non-functional mock string.',
    remediationGuidance: 'Optional: replace fixture string with explicit DUMMY_TEST_KEY placeholder to reduce scanner noise.',
    validationLimitations: 'Verified via backend fixture metadata without exposing raw token material.',
    evidenceArtifacts: [],
    assignedPentester: 'Maya Lin',
    assignedDeveloper: null,
    slaDueDate: null,
    remediationPrUrl: null,
    developerNotes: '',
    pentesterNotes: 'Closed as False Positive after confirming synthetic PHPUnit mock.',
    identifiedAt: '2026-12-21T10:12:00Z',
    updatedAt: '2026-12-21T11:45:00Z',
    timeline: [
      { id: 't-1201', timestamp: '2026-12-21T10:12:00Z', actorName: 'Gitleaks', actorRole: 'automation', action: 'Automated Candidate Created', detail: 'Redacted entropy match in test fixture.' },
      { id: 't-1202', timestamp: '2026-12-21T11:45:00Z', actorName: 'Maya Lin', actorRole: 'pentester', action: 'Marked False Positive', detail: 'Verified dummy unit test constant.' },
    ],
  },
];

export const INITIAL_RETESTS: RetestAttempt[] = [
  {
    id: 'RT-2026-041',
    findingId: 'VAPT-FND-002',
    requestedBy: 'Elena Rostova',
    requestedAt: '2026-12-22T08:15:00Z',
    assignedTester: 'Maya Lin',
    completedAt: null,
    targetBuild: 'FinLedger Staging #884',
    commitOrPrRef: 'PR#422-sanitize-merchant-notice-html',
    status: 'queued',
    notes: 'Developer deployed DOMPurify sanitization + server-side HTML stripping. Ready for payload replay.',
    verificationChecklist: [
      { id: 'chk-1', label: 'Confirm benign onerror/svg XSS probes are neutralized in DOM', checked: false },
      { id: 'chk-2', label: 'Verify server-side API also strips scriptable attributes', checked: false },
      { id: 'chk-3', label: 'Check CSP response headers on /dashboard/notices', checked: false },
    ],
  },
  {
    id: 'RT-2026-040',
    findingId: 'VAPT-FND-007',
    requestedBy: 'Elena Rostova',
    requestedAt: '2026-12-21T12:00:00Z',
    assignedTester: 'Maya Lin',
    completedAt: null,
    targetBuild: 'ShopPulse Lab 2.4.3',
    commitOrPrRef: 'PR#205-auth-rate-limiter',
    status: 'in_progress',
    notes: 'Validating HTTP 429 threshold and Retry-After header via Bruno regression suite.',
    verificationChecklist: [
      { id: 'chk-4', label: 'Confirm requests 1–5 succeed and request 6 returns HTTP 429', checked: true },
      { id: 'chk-5', label: 'Verify X-Forwarded-For spoofing does not bypass limiter', checked: false },
    ],
  },
  {
    id: 'RT-2026-039',
    findingId: 'VAPT-FND-003',
    requestedBy: 'Elena Rostova',
    requestedAt: '2026-12-14T16:00:00Z',
    assignedTester: 'Maya Lin',
    completedAt: '2026-12-19T15:10:00Z',
    targetBuild: 'ShopPulse Lab 2.4.1',
    commitOrPrRef: 'PR#191-zod-validate-order-lookup',
    status: 'verified_fixed',
    notes: 'All 12 NoSQL operator injection payloads cleanly rejected with HTTP 400.',
    verificationChecklist: [
      { id: 'chk-6', label: 'Test $ne, $gt, $regex object payloads on orderCode & email', checked: true },
      { id: 'chk-7', label: 'Verify normal string order lookup still succeeds', checked: true },
    ],
  },
  {
    id: 'RT-2026-038',
    findingId: 'VAPT-FND-005',
    requestedBy: 'Marcus Vance',
    requestedAt: '2026-12-20T17:10:00Z',
    assignedTester: 'Rohan Kulkarni',
    completedAt: '2026-12-21T10:00:00Z',
    targetBuild: 'CareTrack Android 1.9.1-rc1',
    commitOrPrRef: 'PR#84-disable-backup-draft',
    status: 'partial_blocked',
    notes: 'allowBackup was changed to false, but AuthRepository still wrote plaintext SharedPreferences. Returned to developer.',
    verificationChecklist: [
      { id: 'chk-8', label: 'Verify android:allowBackup="false" in merged manifest', checked: true },
      { id: 'chk-9', label: 'Verify session_marker encrypted via Android Keystore', checked: false },
    ],
  },
];

export const TOOLCHAIN_INVENTORY: ToolchainEntry[] = [
  {
    id: 'tool-noir',
    name: 'OWASP Noir',
    module: 'web',
    category: 'Attack Surface & API Discovery',
    version: '1.6.0',
    provenanceDigest: 'sha256:b75ff132b3aca1a4...7dc034581e62b9a87a',
    runtime: 'host_cli',
    status: 'verified',
    lastVerifiedAt: '2026-12-21T10:47:46Z',
    policyNote: 'Matches 05-config/toolchain-baseline.json on Darwin arm64.',
  },
  {
    id: 'tool-opengrep',
    name: 'Opengrep',
    module: 'web',
    category: 'Static Application Security Testing (SAST)',
    version: '2.2.0',
    provenanceDigest: 'sha256:d7883ca87e3f6370...52ed513b4e55f26618',
    runtime: 'host_cli',
    status: 'verified',
    lastVerifiedAt: '2026-12-21T10:47:46Z',
    policyNote: 'Pinned ruleset p/security-audit via 05-config/sast-ruleset.json.',
  },
  {
    id: 'tool-trivy',
    name: 'Trivy FS Scanner',
    module: 'web',
    category: 'Software Composition Analysis (SCA)',
    version: '0.77.0',
    provenanceDigest: 'sha256:4bace0bdadc0985c...760db993f16c2118d1',
    runtime: 'host_cli',
    status: 'verified',
    lastVerifiedAt: '2026-12-21T10:47:46Z',
    policyNote: 'Used across PHP Composer, Node npm, and Android Gradle manifests.',
  },
  {
    id: 'tool-gitleaks',
    name: 'Gitleaks',
    module: 'web',
    category: 'Hardcoded Token & Leak Hygiene',
    version: '8.30.1',
    provenanceDigest: 'sha256:052d18829513f92e...761fe26cd462eb3c77',
    runtime: 'host_cli',
    status: 'verified',
    lastVerifiedAt: '2026-12-21T10:47:46Z',
    policyNote: 'Enforces --redact=100 so raw values never enter JSON artifacts.',
  },
  {
    id: 'tool-zap',
    name: 'OWASP ZAP Container',
    module: 'web',
    category: 'Dynamic Application Security Testing (DAST)',
    version: 'stable (arm64 digest pinned)',
    provenanceDigest: 'sha256:d0fa70b1d435b883...fbaeef80a8884293c8',
    runtime: 'isolated_container',
    status: 'verified',
    lastVerifiedAt: '2026-12-21T10:47:46Z',
    policyNote: 'Colima Docker isolated network (Internal: true) enforced by backend guardrail.',
  },
  {
    id: 'tool-bruno',
    name: 'Bruno + Caido / Burp Suite',
    module: 'web',
    category: 'Manual API & Proxy Verification',
    version: 'Desktop Suite',
    provenanceDigest: 'Operator Workstation Verified',
    runtime: 'desktop_manual',
    status: 'verified',
    lastVerifiedAt: '2026-12-21T10:47:46Z',
    policyNote: 'Required for manual confirmation before promoting candidates to validated findings.',
  },
  {
    id: 'tool-mobsf',
    name: 'MobSF Static Engine',
    module: 'android',
    category: 'Android APK / AAB Static Analyzer',
    version: '4.3.1 (Demo Spec)',
    provenanceDigest: 'sha256:6c40b211fa84e901...18aa004f92be7012c1',
    runtime: 'isolated_container',
    status: 'verified',
    lastVerifiedAt: '2026-12-21T14:00:00Z',
    policyNote: 'Analyzes AndroidManifest.xml, signing certs, permissions, and MASVS rules.',
  },
  {
    id: 'tool-jadx',
    name: 'JADX + Apktool',
    module: 'android',
    category: 'Android Decompilation & Source Mapper',
    version: 'JADX 1.5.1 / Apktool 2.11',
    provenanceDigest: 'sha256:a9103f77cc2e45d0...901b42a8e110dc7f4e',
    runtime: 'isolated_container',
    status: 'degraded',
    lastVerifiedAt: '2026-12-21T14:12:00Z',
    policyNote: 'Degraded on R8-obfuscated third-party AAR binaries; unmapped classes marked unavailable.',
  },
  {
    id: 'tool-avd-lab',
    name: 'Isolated Android AVD Harness',
    module: 'android',
    category: 'Android Dynamic Runtime Lab',
    version: 'API 35 Lab Image',
    provenanceDigest: 'Offline / Pending Approval',
    runtime: 'isolated_container',
    status: 'offline',
    lastVerifiedAt: null,
    policyNote: 'Dynamic emulator worker currently offline pending APR-2026-103.',
  },
  {
    id: 'tool-network-future',
    name: 'Network Discovery & Port Scanner Suite',
    module: 'network',
    category: 'Network VAPT (Future Module)',
    version: 'Not Provisioned',
    provenanceDigest: 'Disabled by Platform Policy',
    runtime: 'future_module',
    status: 'disabled_future',
    lastVerifiedAt: null,
    policyNote: 'Network VAPT is a future module and remains intentionally disabled in this release.',
  },
];

export const INITIAL_REPORTS: ReportArtifact[] = [
  {
    id: 'RPT-2026-014',
    engagementId: 'ENG-WEB-01',
    engagementName: 'FinLedger Portal Q4 Web & API Assessment',
    title: 'FinLedger Portal — Executive & Technical VAPT Report (Interim)',
    audience: 'technical',
    version: 'v0.9-interim',
    generatedAt: '2026-12-21T17:30:00Z',
    generatedBy: 'Maya Lin',
    status: 'draft_pending_validation',
    validatedFindingsIncluded: 2,
    unvalidatedCandidatesExcluded: 2,
    summary: 'Includes 2 validated vulnerabilities (1 Critical BOLA, 1 High Stored XSS); 2 unvalidated automated candidates explicitly excluded pending triage.',
  },
  {
    id: 'RPT-2026-013',
    engagementId: 'ENG-WEB-02',
    engagementName: 'ShopPulse Storefront & Checkout API',
    title: 'ShopPulse Commerce — Executive Risk & Remediation Summary',
    audience: 'executive',
    version: 'v1.1',
    generatedAt: '2026-12-20T16:00:00Z',
    generatedBy: 'Maya Lin',
    status: 'ready',
    validatedFindingsIncluded: 3,
    unvalidatedCandidatesExcluded: 0,
    summary: 'Critical NoSQL injection verified fixed; Medium rate-limit finding queued for retest; Low public CORS risk accepted.',
  },
  {
    id: 'RPT-2026-012',
    engagementId: 'ENG-AND-01',
    engagementName: 'CareTrack Patient Android Mobile VAPT',
    title: 'CareTrack Android — Developer Remediation Action Pack',
    audience: 'developer_remediation',
    version: 'v0.8-partial',
    generatedAt: '2026-12-21T16:45:00Z',
    generatedBy: 'Rohan Kulkarni',
    status: 'ready',
    validatedFindingsIncluded: 3,
    unvalidatedCandidatesExcluded: 1,
    summary: 'Actionable Kotlin/Manifest patches for exported WebView activity and SharedPreferences; notes partial dynamic emulator coverage.',
  },
  {
    id: 'RPT-2026-011',
    engagementId: 'ENG-WEB-03',
    engagementName: 'VaultGate Partner API Onboarding Review',
    title: 'VaultGate Pre-Assessment WSTG Compliance Baseline',
    audience: 'compliance_wstg',
    version: 'v0.1-failed',
    generatedAt: '2026-12-21T16:20:00Z',
    generatedBy: 'Rohan Kulkarni',
    status: 'generation_failed',
    validatedFindingsIncluded: 0,
    unvalidatedCandidatesExcluded: 0,
    summary: 'Generation blocked by backend policy.',
    failureReason: 'Scope authorization APR-2026-104 is not yet approved and no verified assessment runs exist for ENG-WEB-03.',
  },
];

export const WSTG_COVERAGE_MATRIX: WstgCoverageRow[] = [
  { category: 'Information Gathering & API Surface', standardRef: 'WSTG-INFO', module: 'web', tools: 'OWASP Noir, Manual Proxy', status: 'Pass', notes: '47 endpoints mapped from verified commit 9a4f21c.' },
  { category: 'Configuration & Deployment Management', standardRef: 'WSTG-CONF', module: 'web', tools: 'ZAP Baseline, Trivy', status: 'Partial', notes: '2 vendor bundles emitted Opengrep parser warnings.' },
  { category: 'Authentication & Session Management', standardRef: 'WSTG-ATHN / SESS', module: 'web', tools: 'Bruno, Burp Suite', status: 'Pass', notes: 'HttpOnly/SameSite verified; MFA checks passed in staging.' },
  { category: 'Authorization (BOLA / BFLA)', standardRef: 'WSTG-ATHZ / API1', module: 'web', tools: 'Bruno, Caido', status: 'Fail', notes: 'Validated Critical BOLA (VAPT-FND-001) in remediation.' },
  { category: 'Input Validation (XSS / Injection)', standardRef: 'WSTG-INPV', module: 'web', tools: 'Opengrep, Bruno', status: 'Fail', notes: 'Validated Stored XSS (VAPT-FND-002) ready for retest; SQLi candidate under triage.' },
  { category: 'Android Platform & Exported Components', standardRef: 'MASVS-PLATFORM', module: 'android', tools: 'Apktool, JADX, MobSF', status: 'Fail', notes: 'Validated exported WebView deep-link (VAPT-FND-004).' },
  { category: 'Android Local Data Storage', standardRef: 'MASVS-STORAGE', module: 'android', tools: 'MobSF, Manual Kotlin Review', status: 'Fail', notes: 'Plaintext SharedPreferences + allowBackup=true (VAPT-FND-005).' },
  { category: 'Android Cryptography', standardRef: 'MASVS-CRYPTO', module: 'android', tools: 'MobSF Bytecode', status: 'Inconclusive', notes: 'Third-party R8-obfuscated SDK source unavailable (VAPT-FND-006).' },
  { category: 'Android Network Communication (TLS Pinning)', standardRef: 'MASVS-NETWORK', module: 'android', tools: 'Isolated AVD Harness', status: 'Not Tested', notes: 'Blocked pending dynamic emulator approval APR-2026-103.' },
];

export const INITIAL_AUDIT_LOGS: AuditLogEntry[] = [
  {
    id: 'AUD-9012',
    timestamp: '2026-12-22T09:58:04Z',
    actorName: 'Maya Lin',
    actorRole: 'pentester',
    category: 'assessment',
    action: 'assessment.run.started',
    resource: 'RUN-2026-1222-WEB01 (ENG-WEB-01)',
    outcome: 'allowed',
    detail: 'Queued Web Full Baseline against approved scope CAB-2026-0891-SIGNED (synthetic demo run).',
    sourceIp: '10.24.0.18',
  },
  {
    id: 'AUD-9011',
    timestamp: '2026-12-22T08:15:22Z',
    actorName: 'Elena Rostova',
    actorRole: 'developer',
    category: 'finding_lifecycle',
    action: 'finding.retest.requested',
    resource: 'VAPT-FND-002',
    outcome: 'allowed',
    detail: 'Linked PR#422-sanitize-merchant-notice-html and transitioned finding to ready_for_retest.',
    sourceIp: '10.24.4.91',
  },
  {
    id: 'AUD-9010',
    timestamp: '2026-12-21T16:20:09Z',
    actorName: 'Rohan Kulkarni',
    actorRole: 'pentester',
    category: 'reporting',
    action: 'report.generate.blocked',
    resource: 'ENG-WEB-03',
    outcome: 'blocked',
    detail: 'Blocked report export: scope authorization APR-2026-104 is still pending approval.',
    sourceIp: '10.24.0.44',
  },
  {
    id: 'AUD-9009',
    timestamp: '2026-12-21T14:45:11Z',
    actorName: 'Rohan Kulkarni',
    actorRole: 'pentester',
    category: 'finding_lifecycle',
    action: 'finding.validated',
    resource: 'VAPT-FND-004',
    outcome: 'allowed',
    detail: 'Promoted candidate to Validated Vulnerability (Critical, CVSS 4.0 8.8) with backend-verified Manifest & Kotlin links.',
    sourceIp: '10.24.0.44',
  },
  {
    id: 'AUD-9008',
    timestamp: '2026-12-20T18:03:18Z',
    actorName: 'Policy Guardrail',
    actorRole: 'system',
    category: 'policy',
    action: 'dast.network.isolation.failed',
    resource: 'RUN-2026-1220-WEB02',
    outcome: 'blocked',
    detail: 'Aborted ZAP container launch: Colima Docker internal network vapt-lab was unavailable.',
    sourceIp: '127.0.0.1',
  },
  {
    id: 'AUD-9007',
    timestamp: '2026-12-19T15:10:40Z',
    actorName: 'Maya Lin',
    actorRole: 'pentester',
    category: 'finding_lifecycle',
    action: 'retest.verified_fixed',
    resource: 'RT-2026-039 / VAPT-FND-003',
    outcome: 'allowed',
    detail: 'Verified NoSQL operator injection remediated across 12 replay cases.',
    sourceIp: '10.24.0.18',
  },
  {
    id: 'AUD-9006',
    timestamp: '2026-12-18T09:14:02Z',
    actorName: 'Priya Nair',
    actorRole: 'approver',
    category: 'authorization',
    action: 'approval.granted',
    resource: 'APR-2026-102 (ENG-WEB-01)',
    outcome: 'allowed',
    detail: 'Approved isolated ZAP baseline window with webhook exclusions intact.',
    sourceIp: '10.24.1.12',
  },
  {
    id: 'AUD-9005',
    timestamp: '2026-12-17T11:02:19Z',
    actorName: 'Aarav Mehta',
    actorRole: 'administrator',
    category: 'rbac',
    action: 'module.network.locked',
    resource: 'module:network-vapt',
    outcome: 'warning',
    detail: 'Confirmed Network VAPT module remains disabled pending phase-2 backend release.',
    sourceIp: '10.24.0.5',
  },
];

export const INITIAL_NOTIFICATIONS: PlatformNotification[] = [
  {
    id: 'ntf-1',
    title: 'Retest Requested: VAPT-FND-002',
    message: 'Elena Rostova submitted PR#422 for Stored XSS in MerchantNoticeBanner.tsx.',
    severity: 'info',
    timestamp: '2026-12-22T08:15:00Z',
    read: false,
    linkTo: '/retests',
  },
  {
    id: 'ntf-2',
    title: '2 Authorizations Awaiting Sign-Off',
    message: 'APR-2026-104 (VaultGate Scope) and APR-2026-103 (CareTrack Android Lab) require approver review.',
    severity: 'warning',
    timestamp: '2026-12-22T07:30:00Z',
    read: false,
    linkTo: '/approvals',
  },
  {
    id: 'ntf-3',
    title: 'Partial Coverage: Android Run RUN-2026-1221-AND01',
    message: 'Dynamic emulator harness unavailable and 3 R8-obfuscated SDK classes unmapped.',
    severity: 'warning',
    timestamp: '2026-12-21T14:16:00Z',
    read: false,
    linkTo: '/assessments/RUN-2026-1221-AND01',
  },
  {
    id: 'ntf-4',
    title: 'Safety Gate Aborted DAST Run RUN-2026-1220-WEB02',
    message: 'Colima internal lab network check failed; scan cleanly aborted without partial promotion.',
    severity: 'critical',
    timestamp: '2026-12-20T18:03:00Z',
    read: true,
    linkTo: '/assessments/RUN-2026-1220-WEB02',
  },
];

export const SEVERITY_TREND_SERIES = [
  { period: 'W46', candidates: 24, validated: 6, fixed: 2 },
  { period: 'W47', candidates: 31, validated: 9, fixed: 4 },
  { period: 'W48', candidates: 19, validated: 8, fixed: 6 },
  { period: 'W49', candidates: 28, validated: 10, fixed: 7 },
  { period: 'W50', candidates: 22, validated: 7, fixed: 8 },
  { period: 'W51', candidates: 15, validated: 6, fixed: 9 },
];
