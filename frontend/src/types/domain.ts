export type UserRole =
  | 'administrator'
  | 'pentester'
  | 'developer'
  | 'approver'
  | 'management';

export type WorkflowExperienceMode = 'beginner' | 'professional';

export type ThemePreference = 'system' | 'light' | 'dark';

export type AssessmentModuleType = 'web' | 'android' | 'network';

export type SeverityLevel = 'critical' | 'high' | 'medium' | 'low' | 'informational';

export type FindingLifecycleStatus =
  | 'candidate_unverified'
  | 'in_review'
  | 'validated'
  | 'in_remediation'
  | 'ready_for_retest'
  | 'verified_fixed'
  | 'false_positive'
  | 'risk_accepted';

export type ReferenceVerificationStatus =
  | 'backend_verified'
  | 'unverified'
  | 'unavailable';

export type MappingConfidence = 'high' | 'medium' | 'low' | 'unavailable';

export type ReferenceKind =
  | 'source_file'
  | 'url_endpoint'
  | 'android_component'
  | 'dependency';

export interface VerifiedReference {
  id: string;
  kind: ReferenceKind;
  label: string;
  location: string;
  engagementId: string;
  filePath?: string;
  lineStart?: number;
  lineEnd?: number;
  httpMethod?: string;
  componentType?: string;
  verificationStatus: ReferenceVerificationStatus;
  mappingConfidence: MappingConfidence;
  confidenceScore?: number;
  provenanceNote: string;
  unavailableReason?: string;
}

export interface EvidenceArtifact {
  id: string;
  title: string;
  kind: 'http_trace' | 'scanner_match' | 'code_excerpt' | 'manifest_excerpt' | 'retest_log';
  redacted: boolean;
  summary: string;
  snippet: string;
  capturedAt: string;
}

export interface FindingTimelineEvent {
  id: string;
  timestamp: string;
  actorName: string;
  actorRole: UserRole | 'automation';
  action: string;
  detail: string;
}

export interface RetestAttempt {
  id: string;
  findingId: string;
  requestedBy: string;
  requestedAt: string;
  assignedTester: string;
  completedAt: string | null;
  targetBuild: string;
  commitOrPrRef: string;
  status: 'queued' | 'in_progress' | 'verified_fixed' | 'still_vulnerable' | 'partial_blocked';
  notes: string;
  verificationChecklist: {
    id: string;
    label: string;
    checked: boolean;
  }[];
}

export interface VulnerabilityFinding {
  id: string;
  engagementId: string;
  engagementName: string;
  module: 'web' | 'android';
  title: string;
  affectedComponent: string;
  discoverySource: string;
  ruleId: string;
  /** Strictly separates raw automated outputs from pentester-validated vulnerabilities */
  isValidated: boolean;
  validationStatus: FindingLifecycleStatus;
  scannerSeverity: SeverityLevel;
  assessedSeverity: SeverityLevel | null;
  owaspCategory: string;
  cwe: string;
  cve: string | null;
  cvssV4Score: number | null;
  cvssV4Vector: string | null;
  mappingConfidence: MappingConfidence;
  mappingConfidenceNote: string;
  references: VerifiedReference[];
  technicalDescription: string;
  expectedBehavior: string;
  observedBehavior: string;
  rootCause: string;
  businessImpact: string;
  remediationGuidance: string;
  remediationCodeExample?: string;
  validationLimitations: string;
  evidenceArtifacts: EvidenceArtifact[];
  assignedPentester: string;
  assignedDeveloper: string | null;
  slaDueDate: string | null;
  remediationPrUrl: string | null;
  developerNotes: string;
  pentesterNotes: string;
  identifiedAt: string;
  updatedAt: string;
  timeline: FindingTimelineEvent[];
}

export type EngagementEnvironment = 'lab' | 'staging' | 'pre-production' | 'production-readonly';

export type AuthorizationStatus = 'approved' | 'pending_approval' | 'changes_requested' | 'expired' | 'draft';

export interface ScopeAuthorizationPolicy {
  schemaVersion: 1;
  engagementId: string;
  environment: EngagementEnvironment;
  authorization: {
    approved: boolean;
    approvalReference: string;
    approverName: string | null;
    approvedAt: string | null;
    expiresAt: string | null;
    status: AuthorizationStatus;
  };
  allowedOrigins: string[];
  excludedPaths: string[];
  allowedAssessmentModes: string[];
  allowCrossOriginRedirects: boolean;
  androidPackageIds: string[];
  sourceSnapshotStatus: 'verified_available' | 'partial_decompiled' | 'unavailable';
  sourceSnapshotNote: string;
}

export interface Engagement {
  id: string;
  code: string;
  name: string;
  application: string;
  organization: string;
  stack: string;
  modules: AssessmentModuleType[];
  environment: EngagementEnvironment;
  status: 'active' | 'awaiting_approval' | 'in_remediation' | 'completed' | 'paused';
  authorizationStatus: AuthorizationStatus;
  leadPentester: string;
  ownerDeveloper: string;
  approver: string;
  startDate: string;
  targetEndDate: string;
  candidateCount: number;
  validatedCount: number;
  criticalHighValidated: number;
  remediatedCount: number;
  coveragePercent: number;
  coverageNote: string;
  scopePolicy: ScopeAuthorizationPolicy;
}

export interface ApprovalRequest {
  id: string;
  engagementId: string;
  engagementName: string;
  type: 'scope_authorization' | 'active_dast_window' | 'android_dynamic_lab' | 'risk_acceptance';
  requestedBy: string;
  requestedAt: string;
  approverName: string;
  status: 'pending' | 'approved' | 'rejected' | 'changes_requested';
  riskLevel: 'low' | 'medium' | 'high';
  summary: string;
  scopeDigest: string;
  expiresAt: string;
  decisionNote: string;
}

export type RunStageStatus =
  | 'completed'
  | 'completed_with_warnings'
  | 'running'
  | 'queued'
  | 'failed'
  | 'skipped'
  | 'unavailable';

export interface AssessmentRunStage {
  id: string;
  name: string;
  tool: string;
  category: string;
  status: RunStageStatus;
  progressPercent: number;
  durationSec: number | null;
  candidateEntries: number | null;
  analysisErrors: number;
  message: string;
}

export interface AssessmentRun {
  id: string;
  engagementId: string;
  engagementName: string;
  module: 'web' | 'android';
  workflowPreset: WorkflowExperienceMode;
  profileLabel: string;
  status: 'running' | 'completed' | 'partial_coverage' | 'failed' | 'unavailable';
  startedAt: string;
  finishedAt: string | null;
  triggeredBy: string;
  isMockDemonstration: true;
  coverageSummary: string;
  failureOrWarningReason: string | null;
  stages: AssessmentRunStage[];
  totals: {
    endpointsOrComponents: number;
    candidateFindings: number;
    analysisErrors: number;
    redactedLeakSignals: number;
  };
}

export interface SourceFileNode {
  id: string;
  engagementId: string;
  path: string;
  language: 'php' | 'typescript' | 'javascript' | 'kotlin' | 'xml' | 'json';
  module: 'web' | 'android';
  verificationStatus: ReferenceVerificationStatus;
  sha256Prefix: string;
  lastSyncedAt: string;
  linkedFindingIds: string[];
  highlightLines: number[];
  content: string;
  unavailableReason?: string;
}

export interface ToolchainEntry {
  id: string;
  name: string;
  module: AssessmentModuleType;
  category: string;
  version: string;
  provenanceDigest: string;
  runtime: 'host_cli' | 'isolated_container' | 'desktop_manual' | 'future_module';
  status: 'verified' | 'degraded' | 'offline' | 'disabled_future';
  lastVerifiedAt: string | null;
  policyNote: string;
}

export interface PlatformUser {
  id: string;
  name: string;
  email: string;
  role: UserRole;
  team: string;
  status: 'active' | 'invited' | 'disabled';
  assignedEngagements: string[];
  mfaEnrolled: boolean;
  lastActiveAt: string;
}

export interface AuditLogEntry {
  id: string;
  timestamp: string;
  actorName: string;
  actorRole: UserRole | 'system';
  category: 'authorization' | 'assessment' | 'finding_lifecycle' | 'reporting' | 'rbac' | 'policy';
  action: string;
  resource: string;
  outcome: 'allowed' | 'blocked' | 'warning';
  detail: string;
  sourceIp: string;
}

export interface WstgCoverageRow {
  category: string;
  standardRef: string;
  module: 'web' | 'android';
  tools: string;
  status: 'Not Tested' | 'Partial' | 'Pass' | 'Fail' | 'Inconclusive' | 'N/A';
  notes: string;
}

export interface ReportArtifact {
  id: string;
  engagementId: string;
  engagementName: string;
  title: string;
  audience: 'executive' | 'technical' | 'developer_remediation' | 'compliance_wstg';
  version: string;
  generatedAt: string;
  generatedBy: string;
  status: 'ready' | 'draft_pending_validation' | 'generation_failed';
  validatedFindingsIncluded: number;
  unvalidatedCandidatesExcluded: number;
  summary: string;
  failureReason?: string;
}

export interface PlatformNotification {
  id: string;
  title: string;
  message: string;
  severity: 'info' | 'warning' | 'critical' | 'success';
  timestamp: string;
  read: boolean;
  linkTo: string;
}

export interface DemoSimulationConfig {
  simulateNetworkLatencyMs: number;
  simulateBackendUnavailable: boolean;
  simulateEmptyInventory: boolean;
}
