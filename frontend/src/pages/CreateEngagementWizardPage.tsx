import type { FormEvent } from 'react';
import { useState } from 'react';
import {
  Link,
  Navigate,
  useNavigate,
} from 'react-router-dom';
import {
  useMutation,
  useQuery,
  useQueryClient,
} from '@tanstack/react-query';

import { Button } from '@/components/ui/button';
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from '@/components/ui/card';
import {
  Input,
  Label,
  Select,
  Textarea,
} from '@/components/ui/input';
import { PageHeader } from '@/components/shared/PageHeader';
import {
  ErrorState,
  LoadingState,
} from '@/components/shared/StatePanels';

import {
  engagementCreationApi,
  liveCreateEngagementSchema,
} from '@/services/engagement-api';

import type {
  LiveCreateEngagement,
} from '@/services/engagement-api';

import { BackendApiError } from '@/services/backend-api';
import { useAppStore } from '@/state/app-store';

const STEPS = [
  'Application and scope',
  'Authorization and team',
  'Review and submit',
];

export function CreateEngagementWizardPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { authenticatedUser } = useAppStore();

  const [step, setStep] = useState(0);
  const [error, setError] = useState('');

  const [form, setForm] = useState({
    name: '',
    application: '',
    organization: '',
    stack: '',
    allowedOriginsText: '',
    approvalReference: '',
    expiresAt: '',
    ownerDeveloper: '',
    approver: '',
  });

  const team = useQuery({
    queryKey: [
      'live-team-options',
      authenticatedUser?.id,
    ],
    queryFn: engagementCreationApi.teamOptions,
    enabled: authenticatedUser?.role === 'pentester',
    retry: false,
  });

  const creation = useMutation({
    mutationFn: engagementCreationApi.create,
    retry: false,
    onSuccess: async () => {
      await queryClient.invalidateQueries({
        queryKey: ['live-engagements'],
      });

      navigate('/engagements', { replace: true });
    },
  });

  if (authenticatedUser?.role !== 'pentester') {
    return <Navigate to="/engagements" replace />;
  }

  const update = (
    field: keyof typeof form,
    value: string,
  ) => {
    setForm((current) => ({
      ...current,
      [field]: value,
    }));
    setError('');
  };

  const developers = team.data?.filter(
    (user) => user.role === 'developer',
  ) ?? [];

  const approvers = team.data?.filter(
    (user) => user.role === 'approver',
  ) ?? [];

  const payload: LiveCreateEngagement = {
    ...form,
    environment: 'lab',
    modules: ['web'],
    androidPackageId: '',
    leadPentester: authenticatedUser.id,
    allowCrossOriginRedirects: false,
  };

  const ambiguousFailure =
    creation.error instanceof BackendApiError &&
    creation.error.status >= 500;

  const handleSubmit = (event: FormEvent) => {
    event.preventDefault();

    if (creation.isPending || ambiguousFailure) return;

    setError('');

    const result = liveCreateEngagementSchema.safeParse(
      payload,
    );

    if (!result.success) {
      const currentFields =
        step === 0
          ? [
              'name',
              'application',
              'organization',
              'stack',
              'allowedOriginsText',
            ]
          : [
              'approvalReference',
              'expiresAt',
              'ownerDeveloper',
              'approver',
              'leadPentester',
            ];

      const issue = result.error.issues.find(
        (item) => step === 2 ||
          currentFields.includes(String(item.path[0])),
      );

      if (issue) {
        setError(
          `${issue.path.join('.') || 'Scope'}: ${issue.message}`,
        );
        return;
      }
    }

    if (step < 2) {
      setStep(step + 1);
      return;
    }

    if (!result.success) return;

    if (
      !developers.some(
        (user) => user.id === result.data.ownerDeveloper,
      ) ||
      !approvers.some(
        (user) => user.id === result.data.approver,
      )
    ) {
      setError('Select active developer and approver accounts.');
      return;
    }

    creation.mutate(result.data);
  };

  return (
    <div className="max-w-4xl space-y-6">

      <PageHeader
        title="Create Engagement"
        description="Register a local-lab Web Source assessment and request scope authorization."
      />

      <nav aria-label="Creation progress">
        <ol className="grid gap-2 sm:grid-cols-3">
          {STEPS.map((label, index) => (
            <li
              key={label}
              aria-current={step === index ? 'step' : undefined}
              className={
                step === index
                  ? 'rounded-lg border border-cyber bg-cyan-500/10 p-3 text-sm'
                  : 'rounded-lg border border-border-subtle bg-card p-3 text-sm'
              }
            >
              {index + 1}. {label}
            </li>
          ))}
        </ol>
      </nav>

      <Card>
        <CardHeader>
          <CardTitle>{STEPS[step]}</CardTitle>
        </CardHeader>

        <CardContent>
          <form
            onSubmit={handleSubmit}
            className="space-y-5"
          >

            {step === 0 && (
              <>
                <div className="grid gap-4 sm:grid-cols-2">

                  {([
                    ['name', 'Engagement name', 4, 150],
                    ['application', 'Target application', 3, 150],
                    ['organization', 'Organization', 2, 150],
                    ['stack', 'Technology stack', 3, 200],
                  ] as const).map(([field, label, min, max]) => (
                    <div key={field} className="space-y-2">
                      <Label htmlFor={field}>{label}</Label>

                      <Input
                        id={field}
                        value={form[field]}
                        required
                        minLength={min}
                        maxLength={max}
                        onChange={(event) =>
                          update(field, event.target.value)
                        }
                      />
                    </div>
                  ))}
                </div>

                <div className="rounded-lg border border-border-subtle p-3 text-sm">
                  <p>Environment: Local lab</p>
                  <p>Module: Web Source VAPT</p>
                  <p>Cross-origin redirects: Disabled</p>
                </div>

                <div className="space-y-2">
                  <Label htmlFor="origins">
                    Authorized lab origins
                  </Label>

                  <Textarea
                    id="origins"
                    required
                    maxLength={2048}
                    value={form.allowedOriginsText}
                    placeholder="http://127.0.0.1:3000"
                    onChange={(event) =>
                      update(
                        'allowedOriginsText',
                        event.target.value,
                      )
                    }
                  />

                  <p className="text-xs text-ink-secondary">
                    One HTTP or HTTPS localhost origin per line.
                    External domains are not supported.
                  </p>
                </div>
              </>
            )}

            {step === 1 && (
              <>
                <div className="space-y-2">
                  <Label htmlFor="approval-reference">
                    Authorization request reference
                  </Label>
                  <Input
                    id="approval-reference"
                    required
                    minLength={4}
                    maxLength={150}
                    value={form.approvalReference}
                    onChange={(event) =>
                      update(
                        'approvalReference',
                        event.target.value,
                      )
                    }
                  />
                </div>

                <div className="space-y-2">
                  <Label htmlFor="expires-at">
                    Scope expiry date (UTC)
                  </Label>
                  <Input
                    id="expires-at"
                    type="date"
                    required
                    min={new Date().toISOString().slice(0, 10)}
                    value={form.expiresAt}
                    onChange={(event) =>
                      update('expiresAt', event.target.value)
                    }
                  />
                </div>

                <p className="text-sm">
                  Lead pentester: {authenticatedUser.name}
                </p>

                {team.isLoading && (
                  <LoadingState label="Loading active team members..." />
                )}

                {team.error && (
                  <ErrorState
                    message="Unable to load authorized team members."
                    onRetry={() => team.refetch()}
                  />
                )}

                <div className="space-y-2">
                  <Label htmlFor="developer">
                    Assigned developer
                  </Label>
                  <Select
                    id="developer"
                    required
                    disabled={!team.data}
                    value={form.ownerDeveloper}
                    onChange={(event) =>
                      update('ownerDeveloper', event.target.value)
                    }
                  >
                    <option value="">Select developer</option>
                    {developers.map((user) => (
                      <option key={user.id} value={user.id}>
                        {user.name}
                      </option>
                    ))}
                  </Select>
                </div>

                <div className="space-y-2">
                  <Label htmlFor="approver">
                    Designated security approver
                  </Label>
                  <Select
                    id="approver"
                    required
                    disabled={!team.data}
                    value={form.approver}
                    onChange={(event) =>
                      update('approver', event.target.value)
                    }
                  >
                    <option value="">Select approver</option>
                    {approvers.map((user) => (
                      <option key={user.id} value={user.id}>
                        {user.name}
                      </option>
                    ))}
                  </Select>
                </div>
              </>
            )}

            {step === 2 && (
              <div className="space-y-3 text-sm">

                <p><strong>Name:</strong> {form.name}</p>
                <p><strong>Application:</strong> {form.application}</p>
                <p><strong>Organization:</strong> {form.organization}</p>
                <p><strong>Stack:</strong> {form.stack}</p>
                <p><strong>Environment:</strong> Local lab</p>

                <div>
                  <p className="font-semibold">Allowed origins</p>
                  <pre className="whitespace-pre-wrap break-all rounded-lg bg-inset p-3">
                    {form.allowedOriginsText}
                  </pre>
                </div>

                <p>
                  <strong>Reference:</strong> {form.approvalReference}
                </p>
                <p>
                  <strong>Expiry:</strong> {form.expiresAt}
                </p>
                <p>
                  <strong>Lead:</strong> {authenticatedUser.name}
                </p>
                <p>
                  <strong>Developer:</strong>{' '}
                  {developers.find(
                    (user) => user.id === form.ownerDeveloper,
                  )?.name}
                </p>
                <p>
                  <strong>Approver:</strong>{' '}
                  {approvers.find(
                    (user) => user.id === form.approver,
                  )?.name}
                </p>

                <p className="rounded-lg border border-amber-500/40 bg-amber-500/10 p-3">
                  Submitting requests scope approval.
                  It does not authorize or execute an assessment.
                </p>
              </div>
            )}

            {error && (
              <p role="alert" className="text-sm text-rose-500">
                {error}
              </p>
            )}

            {creation.error && (
              <p role="alert" className="text-sm text-rose-500">
                {creation.error.message}

                {ambiguousFailure && (
                  <> Check the engagement inventory before retrying.</>
                )}
              </p>
            )}

            <div className="flex items-center justify-between gap-3">
              <Link to="/engagements" className="text-sm text-ink-secondary">
                Cancel
              </Link>

              <div className="flex gap-2">
                {step > 0 && (
                  <Button
                    type="button"
                    variant="outline"
                    disabled={creation.isPending || ambiguousFailure}
                    onClick={() => {
                      setError('');
                      creation.reset();
                      setStep(step - 1);
                    }}
                  >
                    Back
                  </Button>
                )}

                <Button
                  type="submit"
                  disabled={
                    creation.isPending ||
                    ambiguousFailure ||
                    (step > 0 && !team.data)
                  }
                >
                  {creation.isPending
                    ? 'Submitting...'
                    : step === 2
                      ? 'Create & request approval'
                      : 'Continue'}
                </Button>
              </div>
            </div>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}
