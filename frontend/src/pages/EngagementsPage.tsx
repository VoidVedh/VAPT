import { Link } from 'react-router-dom';
import { useMemo, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { RefreshCw, Search } from 'lucide-react';

import { Button } from '@/components/ui/button';
import { Card, CardContent } from '@/components/ui/card';
import { Badge, ModuleBadge } from '@/components/ui/badge';
import { Input, Select } from '@/components/ui/input';
import { PageHeader } from '@/components/shared/PageHeader';
import {
  EmptyState,
  ErrorState,
  LoadingState,
} from '@/components/shared/StatePanels';

import { engagementApi } from '@/services/engagement-api';
import type {
  BackendEngagement,
} from '@/services/engagement-api';
import { useAppStore } from '@/state/app-store';

type AuthStatus =
  BackendEngagement['authorizationStatus'];

const STATUS_LABELS: Record<AuthStatus, string> = {
  approved: 'Approved',
  pending_approval: 'Pending approval',
  rejected: 'Rejected',
  expired: 'Expired',
};

export function EngagementsPage() {
  const { authenticatedUser } = useAppStore();

  const [search, setSearch] = useState('');
  const [authorization, setAuthorization] =
    useState<AuthStatus | 'all'>('all');

  const [page, setPage] = useState(1);
  const pageSize = 10;

  const {
    data,
    isLoading,
    isFetching,
    error,
    refetch,
  } = useQuery({
    queryKey: [
      'live-engagements',
      authenticatedUser?.id,
    ],
    queryFn: engagementApi.list,
    enabled: authenticatedUser !== null,
    retry: false,
    staleTime: 0,
    refetchOnWindowFocus: true,
  });

  const filtered = useMemo(() => {
    const query = search.trim().toLowerCase();

    return (data?.data ?? [])
      .filter((entry) => {
        const matchesSearch = [
          entry.code,
          entry.name,
          entry.application,
          entry.stack,
          entry.organization,
        ].some((value) =>
          value.toLowerCase().includes(query),
        );

        return matchesSearch && (
          authorization === 'all' ||
          entry.authorizationStatus === authorization
        );
      })
      .sort((a, b) => a.name.localeCompare(b.name));
  }, [data, search, authorization]);

  const totalPages = Math.max(
    1,
    Math.ceil(filtered.length / pageSize),
  );

  const safePage = Math.min(page, totalPages);

  const visible = filtered.slice(
    (safePage - 1) * pageSize,
    safePage * pageSize,
  );

  return (
    <div className="space-y-6">

      <PageHeader
        title="Projects & Engagements"
        description="Authorized engagement records from the live backend."
        actions={
          <div className="flex gap-2">
            {authenticatedUser?.role === 'pentester' && (
              <Link
                to="/engagements/new"
                className="rounded-lg bg-brand text-brand-fg px-3 py-2 text-sm font-medium"
              >
                Create engagement
              </Link>
            )}
          <Button
            variant="outline"
            disabled={isFetching}
            onClick={() => void refetch()}
          >
            <RefreshCw className="h-4 w-4" />
            Refresh
          </Button>
          </div>
        }
      />

      <Card>
        <CardContent className="p-4 grid gap-3 md:grid-cols-3">
          <div className="relative md:col-span-2">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-ink-muted" />
            <Input
              type="search"
              aria-label="Search engagements"
              placeholder="Search name, application or stack"
              className="pl-9"
              value={search}
              onChange={(event) => {
                setSearch(event.target.value);
                setPage(1);
              }}
            />
          </div>

          <Select
            aria-label="Authorization status"
            value={authorization}
            onChange={(event) => {
              setAuthorization(
                event.target.value as AuthStatus | 'all',
              );
              setPage(1);
            }}
          >
            <option value="all">All authorization states</option>
            <option value="approved">Approved</option>
            <option value="pending_approval">Pending approval</option>
            <option value="rejected">Rejected</option>
            <option value="expired">Expired</option>
          </Select>
        </CardContent>
      </Card>

      {isLoading && (
        <LoadingState label="Loading live engagements..." />
      )}

      {error && (
        <ErrorState
          message={
            error instanceof Error
              ? error.message
              : 'Unable to load engagements.'
          }
          onRetry={() => refetch()}
        />
      )}

      {!isLoading && !error && filtered.length === 0 && (
        <EmptyState
          title={
            data?.data.length === 0
              ? 'No accessible engagements'
              : 'No matching engagements'
          }
          description="Only engagements permitted by the backend are displayed."
        />
      )}

      {!isLoading && !error && visible.length > 0 && (
        <Card>
          <div className="overflow-x-auto">
            <table className="w-full min-w-[800px] text-left text-xs">

              <thead className="bg-elevated border-b border-border-subtle">
                <tr>
                  <th className="p-4">Engagement</th>
                  <th className="p-4">Module &amp; environment</th>
                  <th className="p-4">Authorization</th>
                  <th className="p-4">Source snapshot</th>
                  <th className="p-4">Scope</th>
                </tr>
              </thead>

              <tbody className="divide-y divide-border-subtle">
                {visible.map((entry) => (
                  <tr key={entry.id}>

                    <td className="p-4 space-y-1">
                      <p className="font-mono text-cyber">
                        {entry.code}
                      </p>
                      <p className="font-semibold text-ink-primary">
                        {entry.name}
                      </p>
                      <p className="text-ink-secondary">
                        {entry.application} · {entry.stack}
                      </p>
                      <p className="text-ink-secondary">
                        Lead: {entry.leadPentester}
                      </p>
                    </td>

                    <td className="p-4 space-y-2">
                      <div className="flex flex-wrap gap-1">
                        {entry.modules.map((module) => (
                          <ModuleBadge
                            key={module}
                            module={module}
                          />
                        ))}
                      </div>
                      <p>{entry.environment}</p>
                    </td>

                    <td className="p-4">
                      <Badge
                        className={
                          entry.authorizationStatus === 'approved'
                            ? 'border-emerald-500/40 bg-emerald-500/10 text-emerald-600 dark:text-emerald-300'
                            : 'border-amber-500/40 bg-amber-500/10 text-amber-700 dark:text-amber-300'
                        }
                      >
                        {STATUS_LABELS[
                          entry.authorizationStatus
                        ]}
                      </Badge>

                      <p className="mt-2 text-ink-secondary">
                        Until {entry.targetEndDate}
                      </p>
                    </td>

                    <td className="p-4">
                      {entry.scopePolicy.sourceSnapshotStatus ===
                        'verified_available'
                        ? 'Bound — recheck required'
                        : 'Not bound'}
                    </td>

                    <td className="p-4">
                      <details className="max-w-sm">
                        <summary className="cursor-pointer text-cyber font-medium">
                          View scope
                        </summary>

                        <div className="mt-3 space-y-3 text-ink-secondary">
                          <p>
                            Approver: {entry.approver}
                          </p>

                          <p>
                            Developer: {entry.ownerDeveloper}
                          </p>

                          <p>
                            Reference: {
                              entry.scopePolicy.authorization
                                .approvalReference
                            }
                          </p>

                          <div>
                            <p className="font-semibold">
                              Allowed origins
                            </p>
                            {entry.scopePolicy.allowedOrigins.map(
                              (origin) => (
                                <p key={origin} className="break-all">
                                  {origin}
                                </p>
                              ),
                            )}
                          </div>

                          <div>
                            <p className="font-semibold">
                              Authorized modes
                            </p>
                            {entry.scopePolicy.allowedAssessmentModes.map(
                              (mode) => <p key={mode}>{mode}</p>,
                            )}
                          </div>

                          <p className="break-all font-mono">
                            {entry.scopeDigest}
                          </p>

                          <p>
                            {entry.scopePolicy.sourceSnapshotNote}
                          </p>
                        </div>
                      </details>

                      <Link
                        to={`/scope?engagement=${encodeURIComponent(entry.id)}`}
                        className="mt-2 block text-cyber font-medium"
                      >
                        Source &amp; scope
                      </Link>

                        <Link
                          to={`/assessments/live?engagement=${encodeURIComponent(entry.id)}`}
                          className="mt-2 block text-cyber font-medium"
                        >
                          Assessment jobs
                        </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="flex items-center justify-between gap-3 border-t border-border-subtle p-4 text-xs">

            <span>
              Page {safePage} of {totalPages}
              {' · '}
              {filtered.length} engagements
            </span>

            <div className="flex gap-2">
              <Button
                size="sm"
                variant="outline"
                disabled={safePage <= 1}
                onClick={() => setPage(safePage - 1)}
              >
                Previous
              </Button>

              <Button
                size="sm"
                variant="outline"
                disabled={safePage >= totalPages}
                onClick={() => setPage(safePage + 1)}
              >
                Next
              </Button>
            </div>
          </div>
        </Card>
      )}
    </div>
  );
}
