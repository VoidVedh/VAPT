import { z } from 'zod';
import { backendRequest } from './backend-api';

const uuid = z.string().uuid();
const commit = z.string().regex(/^(?:[a-f0-9]{40}|[a-f0-9]{64})$/);

const recordSchema = z.object({
  id: uuid,
  candidateId: uuid,
  reviewId: uuid,
  reviewRevision: z.number().int().positive(),
  remediationRevision: z.number().int().positive(),
  developerId: uuid,
  proposedGitCommit: commit,
  note: z.string(),
  status: z.literal('submitted'),
  createdAt: z.string(),
});

const listSchema = z.object({
  currentReviewRevision: z.number().int().nonnegative(),
  currentRemediationRevision: z.number().int().nonnegative(),
  items: z.array(recordSchema),
});

const inputSchema = z.object({
  expectedReviewRevision: z.number().int().positive(),
  expectedRemediationRevision: z.number().int().nonnegative(),
  proposedGitCommit: commit,
  note: z.string().trim().min(10).max(4000),
}).strict();

export type RemediationInput = z.infer<typeof inputSchema>;

function base(engagementId: string, candidateId: string) {
  return `/engagements/${uuid.parse(engagementId)}/findings/${uuid.parse(candidateId)}/remediations`;
}

export const remediationApi = {
  async list(engagementId: string, candidateId: string) {
    const response = await backendRequest<unknown>(
      base(engagementId, candidateId),
    );

    const result = listSchema.parse(response.data);

    if (result.items.some(item =>
      item.candidateId !== candidateId ||
      item.reviewRevision !== result.currentReviewRevision
    )) {
      throw new Error('Unexpected remediation identity.');
    }

    return result;
  },

  async submit(
    engagementId: string,
    candidateId: string,
    payload: RemediationInput,
  ) {
    const input = inputSchema.parse(payload);

    const response = await backendRequest<unknown>(
      base(engagementId, candidateId),
      { method: 'POST', body: input },
    );

    const record = recordSchema.parse(response.data);

    if (
      record.candidateId !== candidateId ||
      record.reviewRevision !== input.expectedReviewRevision ||
      record.remediationRevision !== input.expectedRemediationRevision + 1 ||
      record.proposedGitCommit !== input.proposedGitCommit
    ) {
      throw new Error('Unexpected remediation response.');
    }

    return record;
  },
};
