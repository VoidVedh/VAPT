import {
  DEMO_USERS,
  INITIAL_APPROVALS,
  INITIAL_AUDIT_LOGS,
  INITIAL_ENGAGEMENTS,
  INITIAL_FINDINGS,
  INITIAL_NOTIFICATIONS,
  INITIAL_REPORTS,
  INITIAL_RETESTS,
  INITIAL_RUNS,
  SOURCE_FILES,
  TOOLCHAIN_INVENTORY,
  WSTG_COVERAGE_MATRIX,
} from '@/data/demo-dataset';
import type {
  AndroidAssessmentWizardValues,
  CreateEngagementFormValues,
  WebAssessmentWizardValues,
} from '@/schemas/vapt';
import type {
  ApprovalRequest,
  AssessmentRun,
  AuditLogEntry,
  DemoSimulationConfig,
  Engagement,
  FindingLifecycleStatus,
  MappingConfidence,
  PlatformNotification,
  PlatformUser,
  ReportArtifact,
  RetestAttempt,
  SeverityLevel,
  SourceFileNode,
  ToolchainEntry,
  UserRole,
  VulnerabilityFinding,
  WstgCoverageRow,
} from '@/types/domain';

/**
 * Typed API Service Layer prepared for FastAPI backend integration.
 * Currently backed by an in-memory synthetic demonstration store.
 * No real scanners are executed and no credentials are stored in browser storage.
 */

export const FASTAPI_CONTRACT_BASE_URL = '/api/v1';

export class PlatformApiError extends Error {
  status: number;
  code: string;
  retryable: boolean;

  constructor(message: string, status = 503, code = 'BACKEND_UNAVAILABLE', retryable = true) {
    super(message);
    this.name = 'PlatformApiError';
    this.status = status;
    this.code = code;
    this.retryable = retryable;
  }
}

export interface ApiEnvelope<T> {
  data: T;
  provenance: 'synthetic_demo';
  fetchedAt: string;
}

interface MockStore {
  engagements: Engagement[];
  approvals: ApprovalRequest[];
  runs: AssessmentRun[];
  findings: VulnerabilityFinding[];
  retests: RetestAttempt[];
  sourceFiles: SourceFileNode[];
  tools: ToolchainEntry[];
  users: PlatformUser[];
  auditLogs: AuditLogEntry[];
  reports: ReportArtifact[];
  notifications: PlatformNotification[];
  wstgCoverage: WstgCoverageRow[];
  simulation: DemoSimulationConfig;
}

function deepClone<T>(value: T): T {
  return structuredClone(value);
}

const store: MockStore = {
  engagements: deepClone(INITIAL_ENGAGEMENTS),
  approvals: deepClone(INITIAL_APPROVALS),
  runs: deepClone(INITIAL_RUNS),
  findings: deepClone(INITIAL_FINDINGS),
  retests: deepClone(INITIAL_RETESTS),
  sourceFiles: deepClone(SOURCE_FILES),
  tools: deepClone(TOOLCHAIN_INVENTORY),
  users: deepClone(DEMO_USERS),
  auditLogs: deepClone(INITIAL_AUDIT_LOGS),
  reports: deepClone(INITIAL_REPORTS),
  notifications: deepClone(INITIAL_NOTIFICATIONS),
  wstgCoverage: deepClone(WSTG_COVERAGE_MATRIX),
  simulation: {
    simulateNetworkLatencyMs: 180,
    simulateBackendUnavailable: false,
    simulateEmptyInventory: false,
  },
};

async function withMockTransport<T>(producer: () => T): Promise<ApiEnvelope<T>> {
  const delay = store.simulation.simulateNetworkLatencyMs;
  if (delay > 0) {
    await new Promise((resolve) => setTimeout(resolve, delay));
  }
  if (store.simulation.simulateBackendUnavailable) {
    throw new PlatformApiError(
      'Simulated FastAPI backend unreachable (HTTP 503). Disable "Simulate Backend Error" in the Demo Controls bar to resume synthetic data.',
      503,
      'SIMULATED_FASTAPI_OFFLINE',
      true,
    );
  }
  return {
    data: deepClone(producer()),
    provenance: 'synthetic_demo',
    fetchedAt: new Date().toISOString(),
  };
}

function appendAudit(entry: Omit<AuditLogEntry, 'id' | 'timestamp' | 'sourceIp'>) {
  store.auditLogs.unshift({
    ...entry,
    id: `AUD-${9013 + store.auditLogs.length}`,
    timestamp: new Date().toISOString(),
    sourceIp: '127.0.0.1 (demo-session)',
  });
}

export const vaptApi = {
  getSimulationConfig(): DemoSimulationConfig {
    return { ...store.simulation };
  },

  updateSimulationConfig(patch: Partial<DemoSimulationConfig>): DemoSimulationConfig {
    store.simulation = { ...store.simulation, ...patch };
    return { ...store.simulation };
  },

  // GET /api/v1/engagements
  listEngagements: () =>
    withMockTransport(() => (store.simulation.simulateEmptyInventory ? [] : store.engagements)),

  // GET /api/v1/engagements/{id}
  getEngagement: (id: string) =>
    withMockTransport(() => {
      const found = store.engagements.find((e) => e.id === id);
      if (!found) {
        throw new PlatformApiError(`Engagement ${id} not found.`, 404, 'NOT_FOUND', false);
      }
      return found;
    }),

  // POST /api/v1/engagements
  createEngagement: (payload: CreateEngagementFormValues, actorName: string, actorRole: UserRole) =>
    withMockTransport(() => {
      const nextNum = store.engagements.length + 1;
      const primaryPrefix = payload.modules.includes('android') && !payload.modules.includes('web') ? 'AND' : 'WEB';
      const id = `ENG-${primaryPrefix}-0${nextNum}`;
      const allowedOrigins = payload.allowedOriginsText
        .split('\n')
        .map((line) => line.trim())
        .filter(Boolean);
      const androidPackageIds = payload.androidPackageId ? [payload.androidPackageId] : [];
      const created: Engagement = {
        id,
        code: `VAPT-2026-Q4-0${nextNum}`,
        name: payload.name,
        application: payload.application,
        organization: payload.organization,
        stack: payload.stack,
        modules: payload.modules,
        environment: payload.environment,
        status: 'awaiting_approval',
        authorizationStatus: 'pending_approval',
        leadPentester: payload.leadPentester,
        ownerDeveloper: payload.ownerDeveloper,
        approver: payload.approver,
        startDate: new Date().toISOString().slice(0, 10),
        targetEndDate: payload.expiresAt.slice(0, 10),
        candidateCount: 0,
        validatedCount: 0,
        criticalHighValidated: 0,
        remediatedCount: 0,
        coveragePercent: 0,
        coverageNote: 'Draft created; assessment launch locked until scope authorization approval is signed.',
        scopePolicy: {
          schemaVersion: 1,
          engagementId: id,
          environment: payload.environment,
          authorization: {
            approved: false,
            approvalReference: payload.approvalReference,
            approverName: null,
            approvedAt: null,
            expiresAt: `${payload.expiresAt}T23:59:00Z`,
            status: 'pending_approval',
          },
          allowedOrigins,
          excludedPaths: ['/healthz'],
          allowedAssessmentModes: payload.modules.includes('android')
            ? ['android_manifest', 'android_static_sast', 'android_jadx_mapping']
            : ['source_sast', 'sca_dependencies', 'api_discovery'],
          allowCrossOriginRedirects: payload.allowCrossOriginRedirects,
          androidPackageIds,
          sourceSnapshotStatus: 'unavailable',
          sourceSnapshotNote: 'Awaiting backend source archive or APK ingestion.',
        },
      };
      store.engagements.unshift(created);
      store.approvals.unshift({
        id: `APR-2026-${105 + store.approvals.length}`,
        engagementId: id,
        engagementName: created.name,
        type: 'scope_authorization',
        requestedBy: actorName,
        requestedAt: new Date().toISOString(),
        approverName: payload.approver,
        status: 'pending',
        riskLevel: payload.environment === 'production-readonly' ? 'high' : 'medium',
        summary: `Authorize scope policy ${payload.approvalReference} for ${payload.application} (${payload.modules.join(', ').toUpperCase()}).`,
        scopeDigest: `sha256:demo-${id.toLowerCase()} (${allowedOrigins.length} origins, ${androidPackageIds.length} APK IDs)`,
        expiresAt: `${payload.expiresAt}T23:59:00Z`,
        decisionNote: '',
      });
      appendAudit({
        actorName,
        actorRole,
        category: 'authorization',
        action: 'engagement.created',
        resource: id,
        outcome: 'allowed',
        detail: `Created engagement ${created.name} and queued scope authorization for ${payload.approver}.`,
      });
      return created;
    }),

  // PATCH /api/v1/engagements/{id}/scope
  updateScopePolicy: (
    engagementId: string,
    patch: {
      environment: Engagement['environment'];
      approvalReference: string;
      expiresAt: string;
      allowedOrigins: string[];
      excludedPaths: string[];
      allowedAssessmentModes: string[];
      allowCrossOriginRedirects: boolean;
    },
    actorName: string,
    actorRole: UserRole,
  ) =>
    withMockTransport(() => {
      const target = store.engagements.find((e) => e.id === engagementId);
      if (!target) throw new PlatformApiError('Engagement not found', 404, 'NOT_FOUND', false);
      target.environment = patch.environment;
      target.scopePolicy.environment = patch.environment;
      target.scopePolicy.allowedOrigins = patch.allowedOrigins;
      target.scopePolicy.excludedPaths = patch.excludedPaths;
      target.scopePolicy.allowedAssessmentModes = patch.allowedAssessmentModes;
      target.scopePolicy.allowCrossOriginRedirects = patch.allowCrossOriginRedirects;
      target.scopePolicy.authorization.approvalReference = patch.approvalReference;
      target.scopePolicy.authorization.expiresAt = patch.expiresAt;
      appendAudit({
        actorName,
        actorRole,
        category: 'authorization',
        action: 'scope.policy.updated',
        resource: engagementId,
        outcome: 'allowed',
        detail: `Updated scope policy (${patch.allowedOrigins.length} origins, ${patch.allowedAssessmentModes.length} modes).`,
      });
      return target;
    }),

  // GET /api/v1/approvals
  listApprovals: () =>
    withMockTransport(() => (store.simulation.simulateEmptyInventory ? [] : store.approvals)),

  // POST /api/v1/approvals/{id}/decision
  decideApproval: (
    approvalId: string,
    decision: 'approved' | 'rejected' | 'changes_requested',
    decisionNote: string,
    actorName: string,
    actorRole: UserRole,
  ) =>
    withMockTransport(() => {
      const req = store.approvals.find((a) => a.id === approvalId);
      if (!req) throw new PlatformApiError('Approval request not found', 404, 'NOT_FOUND', false);
      req.status = decision;
      req.decisionNote = decisionNote;
      const eng = store.engagements.find((e) => e.id === req.engagementId);
      if (eng && req.type === 'scope_authorization') {
        eng.authorizationStatus = decision === 'approved' ? 'approved' : decision === 'changes_requested' ? 'changes_requested' : 'draft';
        eng.scopePolicy.authorization.approved = decision === 'approved';
        eng.scopePolicy.authorization.status = eng.authorizationStatus;
        if (decision === 'approved') {
          eng.status = 'active';
          eng.scopePolicy.authorization.approverName = actorName;
          eng.scopePolicy.authorization.approvedAt = new Date().toISOString();
        }
      }
      appendAudit({
        actorName,
        actorRole,
        category: 'authorization',
        action: `approval.${decision}`,
        resource: `${approvalId} (${req.engagementId})`,
        outcome: decision === 'rejected' ? 'blocked' : 'allowed',
        detail: decisionNote || `Marked approval ${approvalId} as ${decision}.`,
      });
      return req;
    }),

  // GET /api/v1/assessments/runs
  listRuns: () => withMockTransport(() => (store.simulation.simulateEmptyInventory ? [] : store.runs)),

  // GET /api/v1/assessments/runs/{id}
  getRun: (runId: string) =>
    withMockTransport(() => {
      const found = store.runs.find((r) => r.id === runId);
      if (!found) throw new PlatformApiError(`Assessment run ${runId} not found.`, 404, 'NOT_FOUND', false);
      return found;
    }),

  // POST /api/v1/assessments/web/runs (SYNTHETIC DEMO QUEUE ONLY — DOES NOT EXECUTE SCANNERS)
  createWebAssessmentRun: (payload: WebAssessmentWizardValues, actorName: string, actorRole: UserRole) =>
    withMockTransport(() => {
      const eng = store.engagements.find((e) => e.id === payload.engagementId);
      if (!eng) throw new PlatformApiError('Selected engagement not found.', 404, 'NOT_FOUND', false);
      if (!eng.scopePolicy.authorization.approved) {
        appendAudit({
          actorName,
          actorRole,
          category: 'policy',
          action: 'assessment.web.blocked_unapproved',
          resource: eng.id,
          outcome: 'blocked',
          detail: 'Blocked Web VAPT run creation: engagement scope authorization is not approved.',
        });
        throw new PlatformApiError(
          `Engagement ${eng.id} does not have an approved scope authorization. Approve scope in Approval Center before launching.`,
          403,
          'SCOPE_NOT_APPROVED',
          false,
        );
      }

      const id = `RUN-${new Date().toISOString().slice(0, 10).replace(/-/g, '')}-WEB${store.runs.length + 1}`;
      const stages: AssessmentRun['stages'] = [];
      if (payload.runNoirDiscovery) {
        stages.push({
          id: `${id}-noir`,
          name: 'API Endpoint Discovery',
          tool: 'OWASP Noir 1.6.0',
          category: 'Attack Surface',
          status: 'running',
          progressPercent: 35,
          durationSec: null,
          candidateEntries: null,
          analysisErrors: 0,
          message: `Demo queue created for snapshot ${payload.sourceSnapshotRef} (no live scanner executed).`,
        });
      }
      if (payload.runOpengrepSast) {
        stages.push({
          id: `${id}-sast`,
          name: 'Static Application Security Testing',
          tool: `Opengrep 2.2.0 (${payload.sastRulesetProfile})`,
          category: 'SAST',
          status: 'queued',
          progressPercent: 0,
          durationSec: null,
          candidateEntries: null,
          analysisErrors: 0,
          message: 'Queued in mock FastAPI orchestrator.',
        });
      }
      if (payload.runTrivySca) {
        stages.push({
          id: `${id}-sca`,
          name: 'Dependency Vulnerability Scan',
          tool: 'Trivy 0.77.0',
          category: 'SCA',
          status: 'queued',
          progressPercent: 0,
          durationSec: null,
          candidateEntries: null,
          analysisErrors: 0,
          message: 'Queued for filesystem manifest analysis.',
        });
      }
      if (payload.runLeakDetection) {
        stages.push({
          id: `${id}-leak`,
          name: 'Hardcoded Token & Leak Detection',
          tool: 'Gitleaks 8.30.1 (--redact=100)',
          category: 'Leak Hygiene',
          status: 'queued',
          progressPercent: 0,
          durationSec: null,
          candidateEntries: null,
          analysisErrors: 0,
          message: 'Queued with strict --redact=100 output policy.',
        });
      }
      if (payload.runIsolatedZapBaseline) {
        stages.push({
          id: `${id}-dast`,
          name: 'Isolated Container DAST Baseline',
          tool: 'OWASP ZAP Container',
          category: 'DAST',
          status: eng.environment === 'lab' || eng.environment === 'staging' ? 'queued' : 'unavailable',
          progressPercent: 0,
          durationSec: null,
          candidateEntries: null,
          analysisErrors: 0,
          message:
            eng.environment === 'lab' || eng.environment === 'staging'
              ? `Awaiting isolated vapt-lab network preflight for ${payload.targetOrigin}.`
              : 'Unavailable on production-readonly environment by platform policy.',
        });
      }

      const run: AssessmentRun = {
        id,
        engagementId: eng.id,
        engagementName: eng.name,
        module: 'web',
        workflowPreset: payload.profileMode,
        profileLabel: `Web ${payload.profileMode === 'beginner' ? 'Guided' : 'Custom Pro'} (${payload.sastRulesetProfile})`,
        status: 'running',
        startedAt: new Date().toISOString(),
        finishedAt: null,
        triggeredBy: actorName,
        isMockDemonstration: true,
        coverageSummary: 'Demonstration run queued in mock API service. Connect FastAPI backend to execute real containerized scanners.',
        failureOrWarningReason: 'Demonstration Mode: No real security scanner is executing in the browser.',
        stages,
        totals: {
          endpointsOrComponents: 0,
          candidateFindings: 0,
          analysisErrors: 0,
          redactedLeakSignals: 0,
        },
      };
      store.runs.unshift(run);
      appendAudit({
        actorName,
        actorRole,
        category: 'assessment',
        action: 'assessment.web.queued_demo',
        resource: `${id} (${eng.id})`,
        outcome: 'allowed',
        detail: `Queued synthetic Web VAPT run for ${payload.targetOrigin} (${stages.length} stages).`,
      });
      return run;
    }),

  // POST /api/v1/assessments/android/runs (SYNTHETIC DEMO QUEUE ONLY)
  createAndroidAssessmentRun: (payload: AndroidAssessmentWizardValues, actorName: string, actorRole: UserRole) =>
    withMockTransport(() => {
      const eng = store.engagements.find((e) => e.id === payload.engagementId);
      if (!eng) throw new PlatformApiError('Selected engagement not found.', 404, 'NOT_FOUND', false);
      if (!eng.scopePolicy.authorization.approved) {
        throw new PlatformApiError(
          `Engagement ${eng.id} lacks an approved scope authorization.`,
          403,
          'SCOPE_NOT_APPROVED',
          false,
        );
      }
      const id = `RUN-${new Date().toISOString().slice(0, 10).replace(/-/g, '')}-AND${store.runs.length + 1}`;
      const stages: AssessmentRun['stages'] = [
        {
          id: `${id}-manifest`,
          name: 'APK Manifest & Component Extraction',
          tool: 'Apktool 2.11',
          category: 'Android Components',
          status: payload.runManifestAnalysis ? 'running' : 'skipped',
          progressPercent: payload.runManifestAnalysis ? 40 : 0,
          durationSec: null,
          candidateEntries: null,
          analysisErrors: 0,
          message: payload.runManifestAnalysis
            ? `Queued demonstration manifest parse for ${payload.artifactName} (${payload.packageId}).`
            : 'Skipped by wizard profile.',
        },
        {
          id: `${id}-jadx`,
          name: 'Decompilation & Source Mapping',
          tool: 'JADX 1.5.1',
          category: 'Source Mapping',
          status: payload.runJadxSourceMapping ? 'queued' : 'skipped',
          progressPercent: 0,
          durationSec: null,
          candidateEntries: null,
          analysisErrors: 0,
          message: payload.runJadxSourceMapping ? 'Queued for Kotlin/Java source verification.' : 'Skipped by profile.',
        },
        {
          id: `${id}-static`,
          name: `Mobile Static Analysis (${payload.masvsProfile})`,
          tool: 'MobSF Static + Opengrep Android',
          category: 'Mobile SAST',
          status: payload.runStaticRules ? 'queued' : 'skipped',
          progressPercent: 0,
          durationSec: null,
          candidateEntries: null,
          analysisErrors: 0,
          message: payload.runStaticRules ? `Queued against ${payload.masvsProfile} baseline.` : 'Skipped by profile.',
        },
        {
          id: `${id}-dynamic`,
          name: 'Dynamic Emulator Harness',
          tool: 'Isolated Android AVD Harness',
          category: 'Mobile DAST',
          status: payload.runDynamicEmulatorLab ? 'unavailable' : 'skipped',
          progressPercent: 0,
          durationSec: null,
          candidateEntries: null,
          analysisErrors: 0,
          message: payload.runDynamicEmulatorLab
            ? 'Unavailable — Android AVD worker offline in demo mode; static coverage only.'
            : 'Not requested.',
        },
      ];
      const run: AssessmentRun = {
        id,
        engagementId: eng.id,
        engagementName: eng.name,
        module: 'android',
        workflowPreset: payload.profileMode,
        profileLabel: `Android ${payload.masvsProfile} (${payload.packageId})`,
        status: payload.runDynamicEmulatorLab ? 'partial_coverage' : 'running',
        startedAt: new Date().toISOString(),
        finishedAt: null,
        triggeredBy: actorName,
        isMockDemonstration: true,
        coverageSummary: payload.runDynamicEmulatorLab
          ? 'Partial Coverage expected: Dynamic AVD worker is currently offline in this demonstration environment.'
          : 'Demonstration Android static assessment queued in mock API service.',
        failureOrWarningReason: 'Demonstration Mode: No real APK decompilation or mobile scan executes in the browser.',
        stages,
        totals: {
          endpointsOrComponents: 0,
          candidateFindings: 0,
          analysisErrors: 0,
          redactedLeakSignals: 0,
        },
      };
      store.runs.unshift(run);
      appendAudit({
        actorName,
        actorRole,
        category: 'assessment',
        action: 'assessment.android.queued_demo',
        resource: `${id} (${payload.packageId})`,
        outcome: 'allowed',
        detail: `Queued synthetic Android VAPT run for ${payload.artifactName} (${payload.masvsProfile}).`,
      });
      return run;
    }),

  // GET /api/v1/findings
  listFindings: () =>
    withMockTransport(() => (store.simulation.simulateEmptyInventory ? [] : store.findings)),

  // GET /api/v1/findings/{id}
  getFinding: (findingId: string) =>
    withMockTransport(() => {
      const found = store.findings.find((f) => f.id === findingId);
      if (!found) {
        throw new PlatformApiError(`Finding ${findingId} not found.`, 404, 'NOT_FOUND', false);
      }
      return found;
    }),

  // PATCH /api/v1/findings/{id}/review
  submitPentesterReview: (
    payload: {
      findingId: string;
      validationStatus: FindingLifecycleStatus;
      assessedSeverity: SeverityLevel | null;
      cvssV4Score: number | null;
      mappingConfidence: MappingConfidence;
      pentesterNotes: string;
      assignedDeveloper: string | null;
    },
    actorName: string,
    actorRole: UserRole,
  ) =>
    withMockTransport(() => {
      const finding = store.findings.find((f) => f.id === payload.findingId);
      if (!finding) throw new PlatformApiError('Finding not found.', 404, 'NOT_FOUND', false);
      finding.validationStatus = payload.validationStatus;
      finding.isValidated =
        payload.validationStatus === 'validated' ||
        payload.validationStatus === 'in_remediation' ||
        payload.validationStatus === 'ready_for_retest' ||
        payload.validationStatus === 'verified_fixed' ||
        payload.validationStatus === 'risk_accepted';
      finding.assessedSeverity = payload.assessedSeverity;
      finding.cvssV4Score = payload.cvssV4Score;
      finding.mappingConfidence = payload.mappingConfidence;
      finding.pentesterNotes = payload.pentesterNotes;
      finding.assignedDeveloper = payload.assignedDeveloper;
      finding.updatedAt = new Date().toISOString();
      finding.timeline.unshift({
        id: `tl-${Date.now()}`,
        timestamp: finding.updatedAt,
        actorName,
        actorRole,
        action: `Review Status → ${payload.validationStatus}`,
        detail: payload.pentesterNotes,
      });
      appendAudit({
        actorName,
        actorRole,
        category: 'finding_lifecycle',
        action: 'finding.review.submitted',
        resource: finding.id,
        outcome: 'allowed',
        detail: `Status set to ${payload.validationStatus}; assessed severity: ${payload.assessedSeverity ?? 'unassessed'}.`,
      });
      return finding;
    }),

  // PATCH /api/v1/findings/{id}/remediation
  submitDeveloperRemediation: (
    payload: {
      findingId: string;
      status: 'in_remediation' | 'ready_for_retest';
      remediationPrUrl: string;
      developerNotes: string;
    },
    actorName: string,
    actorRole: UserRole,
  ) =>
    withMockTransport(() => {
      const finding = store.findings.find((f) => f.id === payload.findingId);
      if (!finding) throw new PlatformApiError('Finding not found.', 404, 'NOT_FOUND', false);
      finding.validationStatus = payload.status;
      finding.remediationPrUrl = payload.remediationPrUrl || null;
      finding.developerNotes = payload.developerNotes;
      finding.updatedAt = new Date().toISOString();
      finding.timeline.unshift({
        id: `tl-${Date.now()}`,
        timestamp: finding.updatedAt,
        actorName,
        actorRole,
        action: payload.status === 'ready_for_retest' ? 'Retest Requested' : 'Remediation Updated',
        detail: `${payload.developerNotes}${payload.remediationPrUrl ? ` (${payload.remediationPrUrl})` : ''}`,
      });
      if (payload.status === 'ready_for_retest') {
        const existingOpen = store.retests.find(
          (r) => r.findingId === finding.id && (r.status === 'queued' || r.status === 'in_progress'),
        );
        if (!existingOpen) {
          store.retests.unshift({
            id: `RT-2026-0${42 + store.retests.length}`,
            findingId: finding.id,
            requestedBy: actorName,
            requestedAt: finding.updatedAt,
            assignedTester: finding.assignedPentester,
            completedAt: null,
            targetBuild: 'Staging Verification Build',
            commitOrPrRef: payload.remediationPrUrl || 'PR-pending-ref',
            status: 'queued',
            notes: payload.developerNotes,
            verificationChecklist: [
              { id: `c-${Date.now()}-1`, label: 'Replay original reproduction steps against patched build', checked: false },
              { id: 'c-2', label: 'Confirm no bypass via alternate encoding or parameter variants', checked: false },
            ],
          });
        }
      }
      appendAudit({
        actorName,
        actorRole,
        category: 'finding_lifecycle',
        action: `finding.${payload.status}`,
        resource: finding.id,
        outcome: 'allowed',
        detail: payload.developerNotes,
      });
      return finding;
    }),

  // GET /api/v1/retests
  listRetests: () =>
    withMockTransport(() => (store.simulation.simulateEmptyInventory ? [] : store.retests)),

  // POST /api/v1/retests/{id}/verdict
  submitRetestVerdict: (
    payload: {
      retestId: string;
      status: 'verified_fixed' | 'still_vulnerable' | 'partial_blocked';
      notes: string;
    },
    actorName: string,
    actorRole: UserRole,
  ) =>
    withMockTransport(() => {
      const rt = store.retests.find((r) => r.id === payload.retestId);
      if (!rt) throw new PlatformApiError('Retest record not found.', 404, 'NOT_FOUND', false);
      rt.status = payload.status;
      rt.notes = payload.notes;
      rt.completedAt = new Date().toISOString();
      const finding = store.findings.find((f) => f.id === rt.findingId);
      if (finding) {
        finding.validationStatus =
          payload.status === 'verified_fixed' ? 'verified_fixed' : 'in_remediation';
        finding.updatedAt = rt.completedAt;
        finding.timeline.unshift({
          id: `tl-${Date.now()}`,
          timestamp: rt.completedAt,
          actorName,
          actorRole,
          action: `Retest Result → ${payload.status}`,
          detail: payload.notes,
        });
      }
      appendAudit({
        actorName,
        actorRole,
        category: 'finding_lifecycle',
        action: `retest.${payload.status}`,
        resource: `${rt.id} / ${rt.findingId}`,
        outcome: payload.status === 'verified_fixed' ? 'allowed' : 'warning',
        detail: payload.notes,
      });
      return rt;
    }),

  // GET /api/v1/source-explorer/files
  listSourceFiles: () => withMockTransport(() => store.sourceFiles),

  // GET /api/v1/tools
  listTools: () => withMockTransport(() => store.tools),

  // GET /api/v1/reports
  listReports: () =>
    withMockTransport(() => (store.simulation.simulateEmptyInventory ? [] : store.reports)),

  // GET /api/v1/coverage/wstg
  listWstgCoverage: () => withMockTransport(() => store.wstgCoverage),

  // POST /api/v1/reports
  generateReport: (
    payload: {
      engagementId: string;
      audience: ReportArtifact['audience'];
      includeCandidatesAppendix: boolean;
    },
    actorName: string,
    actorRole: UserRole,
  ) =>
    withMockTransport(() => {
      const eng = store.engagements.find((e) => e.id === payload.engagementId);
      if (!eng) throw new PlatformApiError('Engagement not found.', 404, 'NOT_FOUND', false);
      if (!eng.scopePolicy.authorization.approved) {
        throw new PlatformApiError(
          `Cannot generate formal report for ${eng.id}: scope authorization is not approved.`,
          400,
          'UNAPPROVED_ENGAGEMENT',
          false,
        );
      }
      const engFindings = store.findings.filter((f) => f.engagementId === eng.id);
      const validatedCount = engFindings.filter((f) => f.isValidated).length;
      const candidateCount = engFindings.filter((f) => !f.isValidated).length;
      const report: ReportArtifact = {
        id: `RPT-2026-0${15 + store.reports.length}`,
        engagementId: eng.id,
        engagementName: eng.name,
        title: `${eng.application} — ${payload.audience.replace('_', ' ').toUpperCase()} Report (Synthetic Demo)`,
        audience: payload.audience,
        version: `v1.${store.reports.length}`,
        generatedAt: new Date().toISOString(),
        generatedBy: actorName,
        status: candidateCount > 0 ? 'draft_pending_validation' : 'ready',
        validatedFindingsIncluded: validatedCount,
        unvalidatedCandidatesExcluded: payload.includeCandidatesAppendix ? 0 : candidateCount,
        summary: `Generated synthetic demonstration export with ${validatedCount} validated vulnerabilities (${candidateCount} unvalidated candidates ${payload.includeCandidatesAppendix ? 'segregated in appendix' : 'excluded'}).`,
      };
      store.reports.unshift(report);
      appendAudit({
        actorName,
        actorRole,
        category: 'reporting',
        action: 'report.generated',
        resource: report.id,
        outcome: 'allowed',
        detail: report.summary,
      });
      return report;
    }),

  // GET /api/v1/users
  listUsers: () => withMockTransport(() => store.users),

  // PATCH /api/v1/users/{id}/role
  updateUserRole: (userId: string, role: UserRole, actorName: string, actorRole: UserRole) =>
    withMockTransport(() => {
      const user = store.users.find((u) => u.id === userId);
      if (!user) throw new PlatformApiError('User not found', 404, 'NOT_FOUND', false);
      const previousRole = user.role;
      user.role = role;
      appendAudit({
        actorName,
        actorRole,
        category: 'rbac',
        action: 'user.role.updated_demo',
        resource: user.email,
        outcome: 'allowed',
        detail: `Demo role preview updated from ${previousRole} to ${role} (real RBAC enforced server-side in FastAPI).`,
      });
      return user;
    }),

  // GET /api/v1/audit-logs
  listAuditLogs: () =>
    withMockTransport(() => (store.simulation.simulateEmptyInventory ? [] : store.auditLogs)),

  // GET /api/v1/notifications
  listNotifications: () => withMockTransport(() => store.notifications),

  markAllNotificationsRead: () =>
    withMockTransport(() => {
      for (const item of store.notifications) {
        item.read = true;
      }
      return store.notifications;
    }),
};
