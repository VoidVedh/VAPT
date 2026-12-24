import { z } from 'zod';

import {
  backendRequest,
  BackendApiError,
} from '@/services/backend-api';

import {
  engagementSchema,
} from '@/services/engagement-api';

import type {
  BackendEngagement,
} from '@/services/engagement-api';

const digestSchema = z.string().regex(
  /^[a-f0-9]{64}$/,
);

const snapshotSchema = z.object({
  id: z.string().uuid(),
  engagementId: z.string().uuid(),
  gitCommit: z.string().regex(
    /^(?:[a-f0-9]{40}|[a-f0-9]{64})$/,
  ),
  archiveSha256: digestSchema,
  archiveSizeBytes: z.number().int().positive(),
  createdById: z.string().uuid(),
  createdAt: z.string(),
});

const registrationSchema = z.object({
  snapshotId: z.string().uuid(),
  expectedScopeDigest: digestSchema,
});

const bindingSchema = z.object({
  sourceSnapshotId: z.string().uuid(),
  expectedScopeDigest: digestSchema,
  approvalReference: z.string().trim().min(3).max(200),
  expiresAt: z.string().regex(/^\d{4}-\d{2}-\d{2}$/),
  allowedOrigins: z.array(z.string()).min(1).max(20),
});

export type SourceSnapshot = z.infer<
  typeof snapshotSchema
>;

function endpoint(engagementId: string): string {
  const id = z.string().uuid().parse(engagementId);

  return `/engagements/${encodeURIComponent(id)}`;
}

export const sourceSnapshotApi = {
  async list(engagementId: string) {
    const response = await backendRequest<unknown>(
      `${endpoint(engagementId)}/source-snapshots`,
    );

    const parsed = z.array(snapshotSchema).safeParse(
      response.data,
    );

    if (
      !parsed.success ||
      parsed.data.some(
        (snapshot) => snapshot.engagementId !== engagementId,
      )
    ) {
      throw new BackendApiError(
        'Invalid source snapshot response.',
        502,
      );
    }

    return parsed.data;
  },

  async register(
    engagement: BackendEngagement,
    snapshotId: string,
  ) {
    const payload = registrationSchema.parse({
      snapshotId: snapshotId.trim(),
      expectedScopeDigest: engagement.scopeDigest,
    });

    const response = await backendRequest<unknown>(
      `${endpoint(engagement.id)}/source-snapshots`,
      {
        method: 'POST',
        body: payload,
      },
    );

    const parsed = snapshotSchema.safeParse(
      response.data,
    );

    if (
      !parsed.success ||
      parsed.data.id !== payload.snapshotId ||
      parsed.data.engagementId !== engagement.id
    ) {
      throw new BackendApiError(
        'Snapshot registration could not be confirmed. Refresh before retrying.',
        502,
      );
    }

    return parsed.data;
  },

  async stage(engagement: BackendEngagement) {
    const payload = {
      expectedScopeDigest: digestSchema.parse(
        engagement.scopeDigest,
      ),
    };

    const response = await backendRequest<unknown>(
      `${endpoint(engagement.id)}/source-snapshots/stage`,
      {
        method: 'POST',
        body: payload,
      },
    );

    const parsed = snapshotSchema.safeParse(
      response.data,
    );

    if (
      !parsed.success ||
      parsed.data.engagementId !== engagement.id
    ) {
      throw new BackendApiError(
        'Source registration could not be confirmed. Refresh before retrying.',
        502,
      );
    }

    return parsed.data;
  },

  async bind(
    engagement: BackendEngagement,
    snapshot: SourceSnapshot,
  ) {
    if (snapshot.engagementId !== engagement.id) {
      throw new BackendApiError(
        'Snapshot does not belong to this engagement.',
        400,
      );
    }

    const payload = bindingSchema.parse({
      sourceSnapshotId: snapshot.id,
      expectedScopeDigest: engagement.scopeDigest,
      approvalReference:
        engagement.scopePolicy.authorization.approvalReference,
      expiresAt:
        engagement.scopePolicy.authorization.expiresAt.slice(0, 10),
      allowedOrigins: engagement.scopePolicy.allowedOrigins,
    });

    const response = await backendRequest<unknown>(
      `${endpoint(engagement.id)}/scope`,
      {
        method: 'PATCH',
        body: payload,
      },
    );

    const parsed = engagementSchema.safeParse(
      response.data,
    );

    if (
      !parsed.success ||
      parsed.data.id !== engagement.id ||
      parsed.data.scopeDigest === engagement.scopeDigest ||
      parsed.data.authorizationStatus !== 'pending_approval' ||
      parsed.data.scopePolicy.sourceSnapshot?.id !== snapshot.id
    ) {
      throw new BackendApiError(
        'Scope binding could not be confirmed. Refresh before retrying.',
        502,
      );
    }

    return parsed.data;
  },
};
