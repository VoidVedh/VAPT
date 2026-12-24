import { z } from 'zod';

import {
  backendRequest,
  BackendApiError,
} from '@/services/backend-api';

import {
  engagementSchema,
} from '@/services/engagement-api';

const digestSchema = z.string().regex(
  /^[a-f0-9]{64}$/,
);

const approvalSchema = z.object({
  id: z.string().uuid(),
  engagementId: z.string().uuid(),
  engagementName: z.string(),
  requestedBy: z.string(),
  requestedAt: z.string(),
  approverName: z.string(),
  status: z.enum([
    'pending',
    'approved',
    'rejected',
  ]),
  scopeDigest: digestSchema,
  expiresAt: z.string(),
  decisionNote: z.string().nullable(),
});

const decisionSchema = z.object({
  decision: z.enum(['approved', 'rejected']),
  expectedScopeDigest: digestSchema,
  decisionNote: z.string().trim().min(10).max(1000),
});

const decisionResponseSchema = z.object({
  approvalId: z.string().uuid(),
  status: z.enum(['approved', 'rejected']),
  scopeDigest: digestSchema,
  engagement: engagementSchema,
});

export type ScopeDecision = z.infer<
  typeof decisionSchema
>;

export const approvalApi = {
  async list() {
    const response = await backendRequest<unknown>(
      '/approvals',
    );

    const parsed = z.array(
      approvalSchema,
    ).safeParse(response.data);

    if (!parsed.success) {
      throw new BackendApiError(
        'Invalid approval inventory response.',
        502,
      );
    }

    return parsed.data;
  },

  async scope(engagementId: string) {
    const response = await backendRequest<unknown>(
      `/engagements/${encodeURIComponent(engagementId)}`,
    );

    const parsed = engagementSchema.safeParse(
      response.data,
    );

    if (!parsed.success) {
      throw new BackendApiError(
        'Unable to verify scope details.',
        502,
      );
    }

    return parsed.data;
  },

  async decide(
    approvalId: string,
    payload: ScopeDecision,
  ) {
    const input = decisionSchema.parse(payload);

    const response = await backendRequest<unknown>(
      `/approvals/${encodeURIComponent(approvalId)}/decision`,
      {
        method: 'POST',
        body: input,
      },
    );

    const parsed = decisionResponseSchema.safeParse(
      response.data,
    );

    if (
      !parsed.success ||
      parsed.data.approvalId !== approvalId ||
      parsed.data.scopeDigest !== input.expectedScopeDigest ||
      parsed.data.status !== input.decision
    ) {
      throw new BackendApiError(
        'Decision response could not be verified. Refresh the approval inventory.',
        502,
      );
    }

    return parsed.data;
  },
};
