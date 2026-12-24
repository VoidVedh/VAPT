import { z } from 'zod';

import { backendRequest } from './backend-api';
import { assessmentJobSchema } from './assessment-api';
import { findingSchema } from './finding-api';

const uuid = z.string().uuid();
const digest = z.string().regex(/^[a-f0-9]{64}$/);
const count = z.number().int().nonnegative();

const reportFindingSchema = findingSchema.extend({
  reviewNote: z.string().nullable(),

  remediationStatus: z.enum([
    'not_submitted',
    'awaiting_retest',
    'remediation_verified',
    'still_present',
    'inconclusive',
  ]),

  remediationSubmission: z.object({
    remediationRevision: count,
    proposedGitCommit: z.string(),
    note: z.string(),
    createdAt: z.string(),
  }).nullable(),

  retest: z.object({
    retestRevision: count,
    retestJobId: uuid,
    decision: z.string(),
    verificationMethod: z.string(),
    originalManifestSha256: digest,
    retestManifestSha256: digest,
    proof: z.object({
      retest_coverage: z.string(),
      matching_candidate_count: count,
    }).passthrough(),
    note: z.string(),
    createdAt: z.string(),
  }).nullable(),
});

export const assessmentReportSchema = z.object({
  schemaVersion: z.literal(1),
  generatedAt: z.string(),

  engagement: z.object({
    id: uuid,
    name: z.string(),
    environment: z.string(),
  }),

  assessment: assessmentJobSchema.extend({
    gitCommit: z.string(),
    archiveSha256: digest,
    archiveSizeBytes: count,
    coverageStatus: z.string(),
    evidenceManifestSha256: digest,
    evidenceArtifactCount: count,
  }),

  summary: z.object({
    totalCandidates: count,
    pendingReview: count,
    confirmedHistorically: count,
    falsePositive: count,
    verifiedRemediations: count,
    confirmedOpen: count,
    remediationCounts: z.record(z.string(), count),
  }),

  scanners: z.array(z.object({
    scanner: z.enum([
      'noir', 'opengrep', 'trivy', 'gitleaks',
    ]),
    status: z.string(),
    exitCode: z.number().int(),
    durationMs: count,
    reportSha256: digest,
    reportSizeBytes: count,
    metrics: z.record(
      z.string(),
      z.union([
        z.string(),
        z.number(),
        z.boolean(),
        z.null(),
      ]),
    ),
  })),

  endpointInventory: z.object({
    coverageStatus: z.string(),
    reportedEndpointCount: count,
    omittedEndpointCount: count,
    duplicateEndpointCount: count,
    unmappedEndpointCount: count,
    rejectedSourceReferenceCount: count,
    analysisErrorCount: count,
    total: count,

    items: z.array(z.object({
      fingerprint: digest,
      method: z.string(),
      route: z.string(),
      protocol: z.string(),
      sourceFiles: z.array(z.string()),
      discoveryType: z.literal('static'),
    })),
  }),

  findings: z.array(reportFindingSchema),
  limitations: z.array(z.string()),
});

export type AssessmentReport = z.infer<
  typeof assessmentReportSchema
>;

export const reportApi = {
  async get(engagementId: string, jobId: string) {
    const response = await backendRequest<unknown>(
      `/engagements/${uuid.parse(engagementId)}/assessment-jobs/${uuid.parse(jobId)}/report`,
    );

    const report = assessmentReportSchema.parse(
      response.data,
    );

    if (
      report.engagement.id !== engagementId ||
      report.assessment.id !== jobId ||
      report.assessment.engagementId !== engagementId ||
      report.assessment.status !== 'completed' ||
      report.summary.totalCandidates !== report.findings.length ||
      report.endpointInventory.total !== report.endpointInventory.items.length ||
      report.findings.some(
        item =>
          item.jobId !== jobId ||
          item.engagementId !== engagementId,
      )
    ) {
      throw new Error('Report evidence identity mismatch.');
    }

    return report;
  },
};
