import { z } from 'zod';
import {
  backendRequest,
  BackendApiError,
} from '@/services/backend-api';

const authorizationStatus = z.enum([
  'approved',
  'pending_approval',
  'rejected',
  'expired',
]);

export const engagementSchema = z.object({
  id: z.string(),
  code: z.string(),
  name: z.string(),
  application: z.string(),
  organization: z.string(),
  stack: z.string(),
  environment: z.string(),
  modules: z.array(z.enum(['web', 'android'])),
  status: z.string(),
  authorizationStatus,
  leadPentester: z.string(),
  leadPentesterId: z.string(),
  ownerDeveloper: z.string(),
  ownerDeveloperId: z.string(),
  approver: z.string(),
  approverId: z.string(),
  startDate: z.string(),
  targetEndDate: z.string(),
  scopeDigest: z.string().regex(/^[a-f0-9]{64}$/),
  scopePolicy: z.object({
    sourceSnapshot: z.object({
      id: z.string().uuid(),
    }).passthrough().optional(),
    allowedOrigins: z.array(z.string()),
    excludedPaths: z.array(z.string()),
    allowedAssessmentModes: z.array(z.string()),
    allowCrossOriginRedirects: z.boolean(),
    authorization: z.object({
      approved: z.boolean(),
      approvalReference: z.string(),
      expiresAt: z.string(),
      status: authorizationStatus,
    }),
    sourceSnapshotStatus: z.enum([
      'unavailable',
      'verified_available',
    ]),
    sourceSnapshotNote: z.string(),
  }),
}).refine(
  (entry) =>
    entry.authorizationStatus ===
      entry.scopePolicy.authorization.status &&
    entry.scopePolicy.authorization.approved ===
      (entry.authorizationStatus === 'approved'),
  { message: 'Inconsistent authorization status.' },
);

export type BackendEngagement = z.infer<
  typeof engagementSchema
>;

export const engagementApi = {
  async list() {
    const response = await backendRequest<unknown>(
      '/engagements',
    );

    const parsed = z.array(
      engagementSchema,
    ).safeParse(response.data);

    if (!parsed.success) {
      throw new BackendApiError(
        'Invalid backend engagement response.',
        502,
      );
    }

    return {
      ...response,
      data: parsed.data,
    };
  },
};

function validLabOrigins(value: string): boolean {
  const lines = value.split(/\r?\n/)
    .map((line) => line.trim())
    .filter(Boolean);

  return lines.length > 0 && lines.every((line) => {
    const match = line.match(
      /^https?:\/\/(?:localhost|127\.0\.0\.1)(?::([0-9]{1,5}))?$/i,
    );

    if (!match) return false;

    return !match[1] || (
      Number(match[1]) >= 1 &&
      Number(match[1]) <= 65535
    );
  });
}

function validExpiry(value: string): boolean {
  const date = new Date(`${value}T00:00:00Z`);

  return Number.isFinite(date.getTime()) &&
    date.toISOString().slice(0, 10) === value &&
    value >= new Date().toISOString().slice(0, 10);
}

export const liveCreateEngagementSchema = z.object({
  name: z.string().trim().min(4).max(150),
  application: z.string().trim().min(3).max(150),
  organization: z.string().trim().min(2).max(150),
  stack: z.string().trim().min(3).max(200),
  environment: z.literal('lab'),
  modules: z.tuple([z.literal('web')]),
  allowedOriginsText: z.string()
    .trim()
    .min(1)
    .max(2048)
    .refine(validLabOrigins, 'Enter valid local-lab origins.'),
  androidPackageId: z.literal(''),
  approvalReference: z.string().trim().min(4).max(150),
  expiresAt: z.string()
    .regex(/^\d{4}-\d{2}-\d{2}$/)
    .refine(validExpiry, 'Enter a valid, non-expired UTC date.'),
  leadPentester: z.string().uuid(),
  ownerDeveloper: z.string().uuid(),
  approver: z.string().uuid(),
  allowCrossOriginRedirects: z.literal(false),
}).refine(
  (value) => new Set([
    value.leadPentester,
    value.ownerDeveloper,
    value.approver,
  ]).size === 3,
  { message: 'Separate team identities are required.' },
);

export type LiveCreateEngagement = z.infer<
  typeof liveCreateEngagementSchema
>;

const teamOptionsSchema = z.array(z.object({
  id: z.string().uuid(),
  name: z.string(),
  role: z.enum([
    'pentester',
    'developer',
    'approver',
  ]),
}));

export const engagementCreationApi = {
  async teamOptions() {
    const response = await backendRequest<unknown>(
      '/engagements/team-options',
    );

    const parsed = teamOptionsSchema.safeParse(
      response.data,
    );

    if (!parsed.success) {
      throw new BackendApiError(
        'Invalid team options response.',
        502,
      );
    }

    return parsed.data;
  },

  async create(payload: LiveCreateEngagement) {
    const input = liveCreateEngagementSchema.parse(
      payload,
    );

    const response = await backendRequest<unknown>(
      '/engagements',
      {
        method: 'POST',
        body: input,
      },
    );

    const parsed = engagementSchema.safeParse(
      response.data,
    );

    if (!parsed.success) {
      throw new BackendApiError(
        'Creation response could not be verified. Check the engagement inventory before retrying.',
        502,
      );
    }

    return parsed.data;
  },
};
