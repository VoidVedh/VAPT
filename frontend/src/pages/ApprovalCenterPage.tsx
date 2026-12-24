import { useState } from 'react';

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
import { Badge } from '@/components/ui/badge';
import { Label, Textarea } from '@/components/ui/input';
import { PageHeader } from '@/components/shared/PageHeader';

import {
  EmptyState,
  ErrorState,
  LoadingState,
} from '@/components/shared/StatePanels';

import {
  approvalApi,
} from '@/services/approval-api';

import type {
  ScopeDecision,
} from '@/services/approval-api';

import { BackendApiError } from '@/services/backend-api';
import { useAppStore } from '@/state/app-store';

export function ApprovalCenterPage() {
  const { authenticatedUser } = useAppStore();
  const queryClient = useQueryClient();

  const [selectedId, setSelectedId] =
    useState<string | null>(null);

  const [note, setNote] = useState('');

  const inventory = useQuery({
    queryKey: [
      'live-approvals',
      authenticatedUser?.id,
    ],
    queryFn: approvalApi.list,
    retry: false,
    staleTime: 0,
  });

  const selected = inventory.data?.find(
    (item) => item.id === selectedId,
  );

  const scope = useQuery({
    queryKey: [
      'live-approval-scope',
      authenticatedUser?.id,
      selected?.engagementId,
      selected?.scopeDigest,
    ],
    queryFn: () => {
      if (!selected) {
        throw new BackendApiError(
          'Select an approval request.',
          400,
        );
      }

      return approvalApi.scope(selected.engagementId);
    },
    enabled: Boolean(selected),
    retry: false,
    staleTime: 0,
  });

  const refresh = async () => {
    await Promise.all([
      queryClient.invalidateQueries({
        queryKey: ['live-approvals'],
      }),
      queryClient.invalidateQueries({
        queryKey: ['live-engagements'],
      }),
      queryClient.invalidateQueries({
        queryKey: ['live-approval-scope'],
      }),
    ]);
  };

  const mutation = useMutation({
    mutationFn: (input: {
      approvalId: string;
      payload: ScopeDecision;
    }) => approvalApi.decide(
      input.approvalId,
      input.payload,
    ),
    retry: false,
    onSuccess: async () => {
      setNote('');
      await refresh();
    },
    onError: async () => {
      await refresh();
    },
  });

  const currentScope =
    Boolean(selected) &&
    Boolean(scope.data) &&
    selected?.scopeDigest === scope.data?.scopeDigest;

  const snapshotBound =
    scope.data?.scopePolicy.sourceSnapshotStatus ===
      'verified_available' &&
    Boolean(scope.data?.scopePolicy.sourceSnapshot);

  const canDecide =
    authenticatedUser?.role === 'approver' &&
    selected?.status === 'pending' &&
    scope.data?.authorizationStatus === 'pending_approval' &&
    currentScope &&
    !scope.isFetching &&
    !scope.error &&
    !inventory.isFetching &&
    !inventory.error &&
    Date.parse(selected?.expiresAt ?? '') > Date.now() &&
    note.trim().length >= 10 &&
    note.trim().length <= 1000 &&
    !mutation.isPending;

  const decide = (
    decision: 'approved' | 'rejected',
  ) => {
    if (!selected || !canDecide) return;

    if (decision === 'approved' && !snapshotBound) {
      return;
    }

    mutation.mutate({
      approvalId: selected.id,
      payload: {
        decision,
        expectedScopeDigest: selected.scopeDigest,
        decisionNote: note.trim(),
      },
    });
  };

  return (
    <div className="space-y-6">

      <PageHeader
        title="Approval Center"
        description="Independent review of current authorized scope requests."
        actions={
          <Button
            variant="outline"
            disabled={inventory.isFetching || mutation.isPending}
            onClick={() => void refresh()}
          >
            Refresh
          </Button>
        }
      />

      {inventory.isLoading && (
        <LoadingState label="Loading approval requests..." />
      )}

      {inventory.error && (
        <ErrorState
          message={inventory.error.message}
          onRetry={() => inventory.refetch()}
        />
      )}

      {inventory.data?.length === 0 && (
        <EmptyState
          title="No accessible approval requests"
          description="Only approval requests permitted by the backend are displayed."
        />
      )}

      <div className="grid gap-6 xl:grid-cols-2">

        <div className="space-y-3">
          {inventory.data?.map((item) => (
            <Card key={item.id}>
              <CardContent className="space-y-3 p-4">

                <div className="flex justify-between gap-3">
                  <p className="font-semibold">
                    {item.engagementName}
                  </p>
                  <Badge>{item.status}</Badge>
                </div>

                <p className="text-sm text-ink-secondary">
                  Requested by: {item.requestedBy}
                </p>

                <p className="text-sm text-ink-secondary">
                  Approver: {item.approverName}
                </p>

                <p className="text-xs break-all font-mono">
                  {item.scopeDigest}
                </p>

                <Button
                  variant="outline"
                  disabled={mutation.isPending}
                  onClick={() => {
                    mutation.reset();
                    setSelectedId(item.id);
                    setNote('');
                  }}
                >
                  Review scope
                </Button>
              </CardContent>
            </Card>
          ))}
        </div>

        {selected && (
          <Card>
            <CardHeader>
              <CardTitle>Scope review</CardTitle>
            </CardHeader>

            <CardContent className="space-y-4 text-sm">

              {scope.isLoading && (
                <LoadingState label="Verifying current scope..." />
              )}

              {scope.error && (
                <ErrorState
                  message={scope.error.message}
                  onRetry={() => scope.refetch()}
                />
              )}

              {scope.data && (
                <>
                  <p className="font-semibold">
                    {scope.data.name}
                  </p>

                  <p>Environment: {scope.data.environment}</p>

                  <p>
                    Reference: {
                      scope.data.scopePolicy.authorization
                        .approvalReference
                    }
                  </p>

                  <p>
                    Expiry: {
                      scope.data.scopePolicy.authorization.expiresAt
                    }
                  </p>

                  <p>Developer: {scope.data.ownerDeveloper}</p>

                  <div>
                    <p className="font-semibold">Allowed origins</p>
                    {scope.data.scopePolicy.allowedOrigins.map(
                      (origin) => (
                        <p key={origin} className="break-all">
                          {origin}
                        </p>
                      ),
                    )}
                  </div>

                  <div>
                    <p className="font-semibold">
                      Authorized assessment modes
                    </p>
                    {scope.data.scopePolicy.allowedAssessmentModes.map(
                      (mode) => <p key={mode}>{mode}</p>,
                    )}
                  </div>

                  <div>
                    <p className="font-semibold">Excluded paths</p>

                    {scope.data.scopePolicy.excludedPaths.length === 0
                      ? <p>None specified</p>
                      : scope.data.scopePolicy.excludedPaths.map(
                          (path) => <p key={path}>{path}</p>,
                        )}
                  </div>

                  <p>
                    Cross-origin redirects:{' '}
                    {scope.data.scopePolicy.allowCrossOriginRedirects
                      ? 'Allowed'
                      : 'Disabled'}
                  </p>

                  <div>
                    <p className="font-semibold">Current scope digest</p>
                    <p className="font-mono text-xs break-all">
                      {scope.data.scopeDigest}
                    </p>
                  </div>

                  {scope.data.scopePolicy.sourceSnapshot && (
                    <div>
                      <p className="font-semibold">
                        Bound source identity
                      </p>
                      <pre className="whitespace-pre-wrap break-all bg-inset rounded-lg p-3 text-xs">
                        {JSON.stringify(
                          scope.data.scopePolicy.sourceSnapshot,
                          null,
                          2,
                        )}
                      </pre>
                    </div>
                  )}

                  {!currentScope && (
                    <p role="alert" className="text-rose-500">
                      Scope has changed. Refresh before deciding.
                    </p>
                  )}

                  {!snapshotBound &&
                    selected.status === 'pending' && (
                      <p className="rounded-lg border border-amber-500/40 bg-amber-500/10 p-3">
                        Approval is disabled until the pentester binds
                        a registered source snapshot.
                      </p>
                    )}

                  {selected.decisionNote && (
                    <p>
                      Decision note: {selected.decisionNote}
                    </p>
                  )}

                  {authenticatedUser?.role === 'approver' &&
                    selected.status === 'pending' && (
                      <>
                        <Label htmlFor="decision-note">
                          Written decision note
                        </Label>

                        <Textarea
                          id="decision-note"
                          minLength={10}
                          maxLength={1000}
                          value={note}
                          disabled={mutation.isPending}
                          onChange={(event) =>
                            setNote(event.target.value)
                          }
                        />

                        <div className="flex gap-3">
                          <Button
                            disabled={!canDecide || !snapshotBound}
                            onClick={() => decide('approved')}
                          >
                            Approve scope
                          </Button>

                          <Button
                            variant="outline"
                            disabled={!canDecide}
                            onClick={() => decide('rejected')}
                          >
                            Reject scope
                          </Button>
                        </div>
                      </>
                    )}
                </>
              )}

              {mutation.error && (
                <p role="alert" className="text-rose-500">
                  {mutation.error.message}
                </p>
              )}

              {mutation.isSuccess && (
                <p role="status" className="text-emerald-500">
                  Decision recorded by the backend.
                </p>
              )}

            </CardContent>
          </Card>
        )}
      </div>
    </div>
  );
}
