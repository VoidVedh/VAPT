import { z } from 'zod';
import { backendRequest } from './backend-api';

const uuid = z.string().uuid();
const digest = z.string().regex(/^[a-f0-9]{64}$/);

const decision = z.enum([
  'remediation_verified',
  'still_present',
  'inconclusive',
]);

const proofSchema = z.object({
  method: z.string(),
  matching_candidate_count: z.number().int().nonnegative(),
  original_coverage: z.string(),
  retest_coverage: z.string(),
}).passthrough();

const recordSchema = z.object({
  id: uuid,
  remediationId: uuid,
  retestJobId: uuid,
  reviewerId: uuid,
  retestRevision: z.number().int().positive(),
  decision,
  verificationMethod: z.string(),
  originalManifestSha256: digest,
  retestManifestSha256: digest,
  proof: proofSchema,
  note: z.string(),
  createdAt: z.string(),
});

const inventorySchema = z.object({
  currentReviewRevision: z.number().int().nonnegative(),
  currentRemediationId: uuid.nullable(),
  currentRetestRevision: z.number().int().nonnegative(),
  status: z.enum([
    'not_submitted',
    'awaiting_retest',
    'remediation_verified',
    'still_present',
    'inconclusive',
  ]),
  items: z.array(recordSchema),
});

const inputSchema = z.object({
  expectedReviewRevision: z.number().int().positive(),
  remediationId: uuid,
  expectedRetestRevision: z.number().int().nonnegative(),
  retestJobId: uuid,
  decision,
  note: z.string().trim().min(10).max(4000),
}).strict();

export type RetestInventory = z.infer<typeof inventorySchema>;
export type RetestInput = z.infer<typeof inputSchema>;

function base(engagementId: string, findingId: string) {
  return `/engagements/${uuid.parse(engagementId)}/findings/${uuid.parse(findingId)}/retests`;
}

export const retestApi = {
  async list(engagementId: string, findingId: string) {
    const response = await backendRequest<unknown>(
      base(engagementId, findingId),
    );

    const result = inventorySchema.parse(response.data);

    if (result.items.some(item =>
      item.remediationId !== result.currentRemediationId
    )) {
      throw new Error('Unexpected retest identity.');
    }

    return result;
  },

  async submit(
    engagementId: string,
    findingId: string,
    payload: RetestInput,
  ) {
    const input = inputSchema.parse(payload);

    const response = await backendRequest<unknown>(
      base(engagementId, findingId),
      { method: 'POST', body: input },
    );

    const result = recordSchema.parse(response.data);

    if (
      result.remediationId !== input.remediationId ||
      result.retestJobId !== input.retestJobId ||
      result.retestRevision !== input.expectedRetestRevision + 1 ||
      result.decision !== input.decision
    ) {
      throw new Error('Unexpected retest decision response.');
    }

    return result;
  },
};
