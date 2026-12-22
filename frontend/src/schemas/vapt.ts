import { z } from 'zod';

const SAFE_ORIGIN_REGEX = /^https?:\/\/[a-zA-Z0-9.-]+(:\d{1,5})?$/;
const ANDROID_PKG_REGEX = /^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)+$/;

export const demoSignInSchema = z.object({
  email: z.string().trim().email('Enter a valid synthetic demonstration email address.'),
  demoPasscode: z
    .string()
    .min(6, 'Enter any 6+ character placeholder value (not stored in browser storage).'),
  role: z.enum(['administrator', 'pentester', 'developer', 'approver', 'management']),
  workflowMode: z.enum(['beginner', 'professional']),
});

export type DemoSignInFormValues = z.infer<typeof demoSignInSchema>;

export const createEngagementSchema = z.object({
  name: z.string().trim().min(4, 'Engagement name must be at least 4 characters.'),
  application: z.string().trim().min(3, 'Application name is required.'),
  organization: z.string().trim().min(2, 'Business unit or organization is required.'),
  stack: z.string().trim().min(3, 'Describe the primary technology stack (e.g., PHP + React or Android Kotlin).'),
  environment: z.enum(['lab', 'staging', 'pre-production', 'production-readonly']),
  modules: z
    .array(z.enum(['web', 'android']))
    .min(1, 'Select at least one enabled module (Web VAPT or Android VAPT).'),
  allowedOriginsText: z
    .string()
    .trim()
    .refine(
      (val) => {
        if (!val) return true;
        return val
          .split('\n')
          .map((line) => line.trim())
          .filter(Boolean)
          .every((origin) => SAFE_ORIGIN_REGEX.test(origin));
      },
      { message: 'Each allowed origin must be a valid http(s)://host[:port] entry.' },
    ),
  androidPackageId: z
    .string()
    .trim()
    .refine((val) => !val || ANDROID_PKG_REGEX.test(val), {
      message: 'Android package ID must follow reverse-DNS format (e.g., com.example.app).',
    }),
  approvalReference: z
    .string()
    .trim()
    .min(4, 'Provide a written authorization or change-ticket reference (e.g., CAB-2026-0412).'),
  expiresAt: z.string().min(8, 'Authorization expiry date is required.'),
  leadPentester: z.string().trim().min(2, 'Assign a lead pentester.'),
  ownerDeveloper: z.string().trim().min(2, 'Assign an application owner or developer.'),
  approver: z.string().trim().min(2, 'Assign a designated security approver.'),
  allowCrossOriginRedirects: z.boolean(),
});

export type CreateEngagementFormValues = z.infer<typeof createEngagementSchema>;

export const scopePolicySchema = z.object({
  engagementId: z.string().min(1),
  environment: z.enum(['lab', 'staging', 'pre-production', 'production-readonly']),
  approvalReference: z.string().trim().min(3, 'Approval reference is required.'),
  expiresAt: z.string().min(8, 'Authorization expiry date is required.'),
  allowedOrigins: z
    .array(z.string().regex(SAFE_ORIGIN_REGEX, 'Must be a valid http(s):// origin'))
    .min(0),
  excludedPaths: z.array(z.string()),
  allowedAssessmentModes: z.array(z.string()).min(1, 'Select at least one authorized mode.'),
  allowCrossOriginRedirects: z.boolean(),
});

export const webAssessmentWizardSchema = z.object({
  engagementId: z.string().min(1, 'Select an authorized engagement.'),
  profileMode: z.enum(['beginner', 'professional']),
  targetOrigin: z
    .string()
    .trim()
    .regex(SAFE_ORIGIN_REGEX, 'Target origin must match an authorized http(s):// origin.'),
  sourceSnapshotRef: z.string().trim().min(3, 'Specify the backend-registered source snapshot ID or branch.'),
  runNoirDiscovery: z.boolean(),
  runOpengrepSast: z.boolean(),
  runTrivySca: z.boolean(),
  runLeakDetection: z.boolean(),
  runIsolatedZapBaseline: z.boolean(),
  sastRulesetProfile: z.enum(['p/security-audit', 'owasp-php-react', 'strict-asvs-l2']),
  authorizationConfirmed: z.boolean().refine((v) => v === true, {
    message: 'You must confirm written authorization and scope boundaries before creating a run.',
  }),
});

export type WebAssessmentWizardValues = z.infer<typeof webAssessmentWizardSchema>;

export const androidAssessmentWizardSchema = z.object({
  engagementId: z.string().min(1, 'Select an authorized Android engagement.'),
  profileMode: z.enum(['beginner', 'professional']),
  packageId: z.string().trim().regex(ANDROID_PKG_REGEX, 'Valid Android package name required (e.g., com.caretrack.patient.demo).'),
  artifactName: z.string().trim().min(4, 'Specify the registered APK or AAB artifact name.'),
  targetSdk: z.string().trim().min(2, 'Specify target Android API level.'),
  runManifestAnalysis: z.boolean(),
  runJadxSourceMapping: z.boolean(),
  runStaticRules: z.boolean(),
  runDependencyCheck: z.boolean(),
  runDynamicEmulatorLab: z.boolean(),
  masvsProfile: z.enum(['MASVS-L1', 'MASVS-L2', 'MASVS-R']),
  authorizationConfirmed: z.boolean().refine((v) => v === true, {
    message: 'Confirm written authorization for this Android package build before queueing.',
  }),
});

export type AndroidAssessmentWizardValues = z.infer<typeof androidAssessmentWizardSchema>;

export const pentesterReviewSchema = z.object({
  findingId: z.string().min(1),
  validationStatus: z.enum([
    'in_review',
    'validated',
    'false_positive',
    'risk_accepted',
    'in_remediation',
  ]),
  assessedSeverity: z.enum(['critical', 'high', 'medium', 'low', 'informational']).nullable(),
  cvssV4Score: z.number().min(0).max(10).nullable(),
  mappingConfidence: z.enum(['high', 'medium', 'low', 'unavailable']),
  pentesterNotes: z.string().trim().min(10, 'Document technical validation rationale (at least 10 characters).'),
  assignedDeveloper: z.string().trim().nullable(),
});

export const developerRemediationSchema = z.object({
  findingId: z.string().min(1),
  status: z.enum(['in_remediation', 'ready_for_retest']),
  remediationPrUrl: z
    .string()
    .trim()
    .refine((v) => !v || /^https?:\/\/|^PR#|^commit:/i.test(v), {
      message: 'Use a valid repository link, PR# reference, or commit: hash.',
    }),
  developerNotes: z.string().trim().min(8, 'Explain what was changed and how to verify the fix.'),
});

export const retestVerdictSchema = z.object({
  retestId: z.string().min(1),
  status: z.enum(['verified_fixed', 'still_vulnerable', 'partial_blocked']),
  notes: z.string().trim().min(10, 'Provide concrete retest observations and evidence reference.'),
});
