import { z } from 'zod';
import { backendRequest } from './backend-api';

const uuid = z.string().uuid();
const sha256 = z.string().regex(/^[a-f0-9]{64}$/);
const nullableString = z.string().nullable();

const severity = z.enum([
  'critical', 'high', 'medium', 'low', 'info',
]);

export const findingSchema = z.object({
  id: uuid,
  engagementId: uuid,
  jobId: uuid,
  snapshotId: uuid,
  fingerprint: sha256,
  scanner: z.string(),
  category: z.string(),
  ruleId: z.string(),
  file: z.string(),
  startLine: z.number().int().nullable(),
  endLine: z.number().int().nullable(),
  candidateSeverity: z.string(),
  scannerSeverity: nullableString,
  validatedSeverity: severity.nullable(),
  reviewStatus: z.string(),
  reviewRevision: z.number().int().nonnegative(),
  reviewerId: uuid.nullable(),
  assignedDeveloperId: uuid.nullable(),
  reviewedAt: nullableString,
  ecosystem: nullableString,
  package: nullableString,
  installedVersion: nullableString,
  fixedVersion: nullableString,
  remediation: z.string(),
  coverageStatus: z.string(),
  evidence: z.object({
    file: z.string(),
    sha256,
    manifestSha256: sha256,
  }),
});

const detailSchema = findingSchema.extend({
  reviewNote: nullableString,
});

const listSchema = z.object({
  items: z.array(findingSchema),
  total: z.number().int().nonnegative(),
  limit: z.number().int().positive(),
  offset: z.number().int().nonnegative(),
});

const reviewRequestSchema = z.object({
  expectedRevision: z.number().int().nonnegative(),
  decision: z.enum([
    'confirmed', 'false_positive', 'reopened',
  ]),
  severity: severity.nullable(),
  note: z.string().trim().min(10).max(4000)
    .refine(value => !value.includes('\0')),
}).strict().refine(
  value => value.decision === 'confirmed'
    ? value.severity !== null
    : value.severity === null,
);

const reviewResponseSchema = z.object({
  id: uuid,
  candidateId: uuid,
  reviewRevision: z.number().int().positive(),
  reviewStatus: z.string(),
  validatedSeverity: severity.nullable(),
  assignedDeveloperId: uuid.nullable(),
  reviewerId: uuid,
  reviewedAt: z.string(),
});

export type Finding = z.infer<typeof findingSchema>;
export type FindingDetail = z.infer<typeof detailSchema>;
export type ReviewRequest = z.infer<typeof reviewRequestSchema>;

function base(engagementId: string) {
  return `/engagements/${uuid.parse(engagementId)}/findings`;
}

export const findingApi = {
  async list(engagementId: string, jobId: string, offset = 0) {
    const query = new URLSearchParams({
      jobId: uuid.parse(jobId),
      limit: '50',
      offset: String(offset),
    });

    const response = await backendRequest<unknown>(
      `${base(engagementId)}?${query}`,
    );

    const result = listSchema.parse(response.data);

    if (
      result.offset !== offset ||
      result.items.some(item =>
        item.engagementId !== engagementId ||
        item.jobId !== jobId
      )
    ) {
      throw new Error('Unexpected finding inventory.');
    }

    return result;
  },

  async detail(engagementId: string, candidateId: string) {
    const response = await backendRequest<unknown>(
      `${base(engagementId)}/${uuid.parse(candidateId)}`,
    );

    const result = detailSchema.parse(response.data);

    if (
      result.id !== candidateId ||
      result.engagementId !== engagementId
    ) {
      throw new Error('Unexpected finding identity.');
    }

    return result;
  },

  async review(
    engagementId: string,
    candidateId: string,
    payload: ReviewRequest,
  ) {
    const input = reviewRequestSchema.parse(payload);

    const response = await backendRequest<unknown>(
      `${base(engagementId)}/${uuid.parse(candidateId)}/reviews`,
      { method: 'POST', body: input },
    );

    const result = reviewResponseSchema.parse(response.data);

    if (
      result.candidateId !== candidateId ||
      result.reviewRevision !== input.expectedRevision + 1 ||
      result.validatedSeverity !== input.severity ||
      (
        input.decision === 'confirmed' &&
        !result.assignedDeveloperId
      )
    ) {
      throw new Error('Unexpected review response.');
    }

    return result;
  },
};
