import { z } from 'zod';
import { backendRequest } from './backend-api';

const uuid = z.string().uuid();
const digest = z.string().regex(/^[a-f0-9]{64}$/);

export const assessmentJobSchema = z.object({
  id: uuid,
  engagementId: uuid,
  snapshotId: uuid,
  approvalId: uuid,
  requestedById: uuid,
  scopeDigest: digest,
  mode: z.literal('web_source'),
  status: z.enum([
    'queued', 'running', 'completed',
    'failed', 'cancelled', 'blocked',
  ]),
  createdAt: z.string(),
  startedAt: z.string().nullable(),
  finishedAt: z.string().nullable(),
  failureCode: z.string().nullable(),
});

export type AssessmentJob = z.infer<typeof assessmentJobSchema>;

const createSchema = z.object({
  snapshotId: uuid,
  expectedScopeDigest: digest,
  mode: z.literal('web_source'),
}).strict();

function base(engagementId: string) {
  return `/engagements/${uuid.parse(engagementId)}/assessment-jobs`;
}

export const assessmentApi = {
  async list(engagementId: string) {
    const response = await backendRequest<unknown>(
      `${base(engagementId)}?limit=50`,
    );

    const jobs = z.array(assessmentJobSchema).parse(response.data);

    if (jobs.some(job => job.engagementId !== engagementId)) {
      throw new Error('Unexpected assessment engagement.');
    }

    return jobs;
  },

  async create(
    engagementId: string,
    payload: z.infer<typeof createSchema>,
  ) {
    const input = createSchema.parse(payload);

    const response = await backendRequest<unknown>(
      base(engagementId),
      { method: 'POST', body: input },
    );

    const job = assessmentJobSchema.parse(response.data);

    if (
      job.engagementId !== engagementId ||
      job.snapshotId !== input.snapshotId ||
      job.scopeDigest !== input.expectedScopeDigest ||
      job.status !== 'queued'
    ) {
      throw new Error('Unexpected assessment response.');
    }

    return job;
  },

  async cancel(engagementId: string, jobId: string) {
    const response = await backendRequest<unknown>(
      `${base(engagementId)}/${uuid.parse(jobId)}/cancel`,
      { method: 'POST' },
    );

    const job = assessmentJobSchema.parse(response.data);

    if (
      job.engagementId !== engagementId ||
      job.id !== jobId ||
      job.status !== 'cancelled'
    ) {
      throw new Error('Unexpected cancellation response.');
    }

    return job;
  },
};
