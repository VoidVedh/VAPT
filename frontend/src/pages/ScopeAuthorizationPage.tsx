import { useState } from 'react';
import {
  Link,
  useSearchParams,
} from 'react-router-dom';
import {
  useMutation,
  useQuery,
  useQueryClient,
} from '@tanstack/react-query';

import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from '@/components/ui/card';

import { Button } from '@/components/ui/button';
import { Input, Label } from '@/components/ui/input';
import { PageHeader } from '@/components/shared/PageHeader';

import {
  EmptyState,
  ErrorState,
  LoadingState,
} from '@/components/shared/StatePanels';

import { approvalApi } from '@/services/approval-api';
import {
  sourceSnapshotApi,
} from '@/services/source-snapshot-api';

import type {
  BackendEngagement,
} from '@/services/engagement-api';
import type {
  SourceSnapshot,
} from '@/services/source-snapshot-api';

import { useAppStore } from '@/state/app-store';

export function ScopeAuthorizationPage() {
  const { authenticatedUser } = useAppStore();
  const [params] = useSearchParams();
  const queryClient = useQueryClient();

  const engagementId = params.get('engagement') ?? '';

  const validId =
    /^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/i.test(
      engagementId,
    );

  const [snapshotId, setSnapshotId] = useState('');

  const scope = useQuery({
    queryKey: [
      'live-engagement-scope',
      authenticatedUser?.id,
      engagementId,
    ],
    queryFn: () => approvalApi.scope(engagementId),
    enabled: validId && Boolean(authenticatedUser),
    retry: false,
    staleTime: 0,
  });

  const snapshots = useQuery({
    queryKey: [
      'live-snapshots',
      authenticatedUser?.id,
      engagementId,
    ],
    queryFn: () => sourceSnapshotApi.list(engagementId),
    enabled: validId && Boolean(scope.data),
    retry: false,
    staleTime: 0,
  });

  const refresh = async () => {
    await Promise.all([
      queryClient.invalidateQueries({
        queryKey: ['live-engagement-scope'],
      }),
      queryClient.invalidateQueries({
        queryKey: ['live-snapshots'],
      }),
      queryClient.invalidateQueries({
        queryKey: ['live-engagements'],
      }),
      queryClient.invalidateQueries({
        queryKey: ['live-approvals'],
      }),
      queryClient.invalidateQueries({
        queryKey: ['live-approval-scope'],
      }),
    ]);
  };

  const registration = useMutation({
    mutationFn: (input: {
      engagement: BackendEngagement;
      snapshotId: string;
    }) => sourceSnapshotApi.register(
      input.engagement,
      input.snapshotId,
    ),
    retry: false,
    onSuccess: async () => {
      setSnapshotId('');
      await refresh();
    },
    onError: async () => {
      await refresh();
    },
  });

  const staging = useMutation({
    mutationFn: (engagement: BackendEngagement) =>
      sourceSnapshotApi.stage(engagement),
    retry: false,
    onSuccess: async () => {
      setSnapshotId('');
      await refresh();
    },
    onError: refresh,
  });

  const binding = useMutation({
    mutationFn: (input: {
      engagement: BackendEngagement;
      snapshot: SourceSnapshot;
    }) => sourceSnapshotApi.bind(
      input.engagement,
      input.snapshot,
    ),
    retry: false,
    onSuccess: refresh,
    onError: refresh,
  });

  const engagement = scope.data;

  const busy =
    staging.isPending ||
    registration.isPending ||
    binding.isPending ||
    scope.isFetching ||
    snapshots.isFetching;

  const canEdit =
    authenticatedUser?.role === 'pentester' &&
    Boolean(engagement) &&
    authenticatedUser.id === engagement?.leadPentesterId &&
    engagement?.environment === 'lab' &&
    engagement.modules.includes('web') &&
    ['active', 'awaiting_approval'].includes(
      engagement.status,
    ) &&
    Date.parse(
      engagement.scopePolicy.authorization.expiresAt,
    ) > Date.now() &&
    !scope.error;

  if (!validId) {
    return (
      <EmptyState
        title="Select an engagement"
        description="Open source and scope management from the engagement inventory."
        action={
          <Link to="/engagements" className="text-cyber">
            Back to engagements
          </Link>
        }
      />
    );
  }

  return (
    <div className="space-y-6">

      <PageHeader
        title="Source & Scope"
        description="Register verified source snapshots and bind them to the authorized scope."
        actions={
          <Link to="/engagements" className="text-cyber text-sm">
            Back to engagements
          </Link>
        }
      />

      {scope.isLoading && (
        <LoadingState label="Loading engagement scope..." />
      )}

      {scope.error && (
        <ErrorState
          message={scope.error.message}
          onRetry={() => scope.refetch()}
        />
      )}

      {engagement && !scope.error && (
        <>
          <Card>
            <CardHeader>
              <CardTitle>{engagement.name}</CardTitle>
            </CardHeader>

            <CardContent className="space-y-3 text-sm">
              <p>
                Authorization: {engagement.authorizationStatus}
              </p>

              <p>
                Reference: {
                  engagement.scopePolicy.authorization
                    .approvalReference
                }
              </p>

              <p>
                Expiry: {
                  engagement.scopePolicy.authorization.expiresAt
                }
              </p>

              <p className="font-semibold">Current scope digest</p>

              <p className="font-mono text-xs break-all">
                {engagement.scopeDigest}
              </p>

              <p>
                {engagement.scopePolicy.sourceSnapshotNote}
              </p>
            </CardContent>
          </Card>

          {canEdit && (
            <Card>
              <CardHeader>
                <CardTitle>Source submission</CardTitle>
              </CardHeader>

              <CardContent>
                <div className="space-y-3">
                  <p className="text-sm text-ink-secondary">
                    Stage the authorized repository from
                    this engagement's private source intake.
                    Binding and independent approval remain required.
                  </p>

                  <Button
                    type="button"
                    disabled={busy}
                    onClick={() => {
                      if (
                        !busy &&
                        window.confirm(
                          'Stage and register the current source commit? This does not approve or execute an assessment.',
                        )
                      ) {
                        registration.reset();
                        staging.mutate(engagement);
                      }
                    }}
                  >
                    {staging.isPending
                      ? 'Preparing source snapshot...'
                      : 'Stage & register source'}
                  </Button>

                  {staging.error && (
                    <p role="alert" className="text-sm text-rose-500">
                      {staging.error.message}
                    </p>
                  )}

                  {staging.isSuccess && (
                    <p role="status" className="text-sm text-emerald-500">
                      Source registered successfully. Select the snapshot
                      below to bind it to the engagement.
                    </p>
                  )}
                </div>

                <details className="mt-5 border-t border-slate-500/25 pt-4">
                  <summary className="cursor-pointer text-sm">
                    Register an existing staged snapshot manually
                  </summary>

                <form
                  className="space-y-3"
                  onSubmit={(event) => {
                    event.preventDefault();

                    if (!busy) {
                      staging.reset();
                      registration.mutate({
                        engagement,
                        snapshotId,
                      });
                    }
                  }}
                >
                  <Label htmlFor="snapshot-id">
                    Staged source snapshot UUID
                  </Label>

                  <Input
                    id="snapshot-id"
                    required
                    disabled={busy}
                    value={snapshotId}
                    onChange={(event) =>
                      setSnapshotId(event.target.value)
                    }
                  />

                  <Button
                    type="submit"
                    disabled={busy || !snapshotId.trim()}
                  >
                    Register snapshot
                  </Button>
                </form>

                {registration.error && (
                  <p role="alert" className="mt-3 text-sm text-rose-500">
                    {registration.error.message}
                  </p>
                )}

                {registration.isSuccess && (
                  <p role="status" className="mt-3 text-sm text-emerald-500">
                    Snapshot registered successfully.
                  </p>
                )}
                </details>
              </CardContent>
            </Card>
          )}

          {snapshots.isLoading && (
            <LoadingState label="Loading registered snapshots..." />
          )}

          {snapshots.error && (
            <ErrorState
              message={snapshots.error.message}
              onRetry={() => snapshots.refetch()}
            />
          )}

          <Card>
            <CardHeader>
              <CardTitle>Registered source snapshots</CardTitle>
            </CardHeader>

            <CardContent className="space-y-4">

              {snapshots.data?.length === 0 && (
                <p className="text-sm text-ink-secondary">
                  No registered snapshots.
                </p>
              )}

              {!snapshots.error && snapshots.data?.map(
                (snapshot) => {
                  const bound =
                    engagement.scopePolicy.sourceSnapshot?.id
                      === snapshot.id;

                  return (
                    <div
                      key={snapshot.id}
                      className="border border-border-subtle rounded-lg p-4 space-y-3 text-sm"
                    >
                      <p className="font-semibold">
                        {bound ? 'Currently bound' : 'Registered'}
                      </p>

                      <p className="break-all">
                        ID: {snapshot.id}
                      </p>

                      <p className="font-mono text-xs break-all">
                        Commit: {snapshot.gitCommit}
                      </p>

                      <p className="font-mono text-xs break-all">
                        Archive SHA-256: {snapshot.archiveSha256}
                      </p>

                      <p>
                        Archive size: {
                          snapshot.archiveSizeBytes.toLocaleString()
                        } bytes
                      </p>

                      {canEdit && !bound && (
                        <>
                          <p className="text-xs text-ink-secondary">
                            Binding creates a new scope revision and
                            invalidates the previous scope approval.
                          </p>

                          <Button
                            disabled={busy}
                            onClick={() => binding.mutate({
                              engagement,
                              snapshot,
                            })}
                          >
                            Bind &amp; request approval
                          </Button>
                        </>
                      )}
                    </div>
                  );
                },
              )}

              {binding.error && (
                <p role="alert" className="text-sm text-rose-500">
                  {binding.error.message}
                </p>
              )}

              {binding.isSuccess && (
                <p role="status" className="text-sm text-emerald-500">
                  Snapshot bound. A new scope approval is required.
                </p>
              )}

            </CardContent>
          </Card>
        </>
      )}
    </div>
  );
}
