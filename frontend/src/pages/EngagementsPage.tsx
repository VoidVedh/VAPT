import { useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { ArrowUpDown, FolderPlus, Search, ShieldAlert, ShieldCheck } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card, CardContent } from '@/components/ui/card';
import { Badge, ModuleBadge } from '@/components/ui/badge';
import { Input, Select } from '@/components/ui/input';
import { PageHeader } from '@/components/shared/PageHeader';
import { EmptyState, ErrorState, GuidanceCallout, LoadingState } from '@/components/shared/StatePanels';
import { vaptApi } from '@/services/api-client';
import { cn } from '@/utils/helpers';

type SortKey = 'name' | 'validatedCount' | 'coveragePercent' | 'targetEndDate';

export function EngagementsPage() {
  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['engagements'],
    queryFn: () => vaptApi.listEngagements(),
  });

  const [search, setSearch] = useState('');
  const [moduleFilter, setModuleFilter] = useState<'all' | 'web' | 'android'>('all');
  const [authFilter, setAuthFilter] = useState<'all' | 'approved' | 'pending_approval'>('all');
  const [sortBy, setSortBy] = useState<SortKey>('validatedCount');
  const [sortDir, setSortDir] = useState<'ascending' | 'descending'>('descending');
  const [page, setPage] = useState(1);
  const pageSize = 5;

  const engagements = useMemo(() => data?.data ?? [], [data]);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    const list = engagements.filter((e) => {
      const matchesQ =
        !q ||
        e.name.toLowerCase().includes(q) ||
        e.application.toLowerCase().includes(q) ||
        e.code.toLowerCase().includes(q) ||
        e.stack.toLowerCase().includes(q);
      const matchesMod = moduleFilter === 'all' || e.modules.includes(moduleFilter);
      const matchesAuth = authFilter === 'all' || e.authorizationStatus === authFilter;
      return matchesQ && matchesMod && matchesAuth;
    });
    const factor = sortDir === 'ascending' ? 1 : -1;
    const collator = new Intl.Collator(undefined, { numeric: true, sensitivity: 'base' });
    return [...list].sort((a, b) => {
      if (sortBy === 'validatedCount' || sortBy === 'coveragePercent') {
        return factor * (a[sortBy] - b[sortBy]);
      }
      return factor * collator.compare(a[sortBy], b[sortBy]);
    });
  }, [engagements, search, moduleFilter, authFilter, sortBy, sortDir]);

  const totalPages = Math.max(1, Math.ceil(filtered.length / pageSize));
  const paged = filtered.slice((page - 1) * pageSize, page * pageSize);

  const toggleSort = (key: SortKey) => {
    if (sortBy === key) {
      setSortDir((d) => (d === 'ascending' ? 'descending' : 'ascending'));
    } else {
      setSortBy(key);
      setSortDir('ascending');
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Projects & Engagements"
        description="Authorized Web and Android security engagements with scope approval status, source snapshot verification, and validated vs. candidate finding counts."
        actions={
          <Link to="/engagements/new">
            <Button size="sm">
              <FolderPlus className="h-4 w-4" aria-hidden="true" />
              Create Engagement
            </Button>
          </Link>
        }
      />

      <GuidanceCallout title="Authorization before scanning">
        Every engagement carries a signed <code>scope.json</code> authorization policy. Engagements marked <strong>Pending Approval</strong> cannot launch Web or Android runs until an Approver signs off in the Approval Center.
      </GuidanceCallout>

      {/* Filter Bar */}
      <Card>
        <CardContent className="p-4">
          <search>
            <div className="grid gap-3 md:grid-cols-4">
              <div className="relative md:col-span-2">
                <label htmlFor="eng-search" className="visually-hidden">
                  Search projects and engagements
                </label>
                <Search className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-ink-muted" aria-hidden="true" />
                <Input
                  id="eng-search"
                  type="search"
                  placeholder="Filter by engagement code, app, or stack..."
                  value={search}
                  onChange={(e) => {
                    setSearch(e.target.value);
                    setPage(1);
                  }}
                  className="pl-9"
                />
              </div>
              <div>
                <label htmlFor="eng-module" className="visually-hidden">
                  Filter by module
                </label>
                <Select
                  id="eng-module"
                  value={moduleFilter}
                  onChange={(e) => {
                    setModuleFilter(e.target.value as 'all' | 'web' | 'android');
                    setPage(1);
                  }}
                >
                  <option value="all">All Enabled Modules</option>
                  <option value="web">Web VAPT</option>
                  <option value="android">Android VAPT</option>
                </Select>
              </div>
              <div>
                <label htmlFor="eng-auth" className="visually-hidden">
                  Filter by authorization status
                </label>
                <Select
                  id="eng-auth"
                  value={authFilter}
                  onChange={(e) => {
                    setAuthFilter(e.target.value as 'all' | 'approved' | 'pending_approval');
                    setPage(1);
                  }}
                >
                  <option value="all">All Authorization States</option>
                  <option value="approved">Approved Scope</option>
                  <option value="pending_approval">Pending Approval</option>
                </Select>
              </div>
            </div>
          </search>
        </CardContent>
      </Card>

      {isLoading && <LoadingState label="Loading engagements..." />}
      {error && (
        <ErrorState
          message={error instanceof Error ? error.message : 'Unable to load engagements.'}
          onRetry={() => refetch()}
        />
      )}

      {!isLoading && !error && filtered.length === 0 && (
        <EmptyState
          title="No engagements match your filters"
          description="Try clearing your search filters or create a new authorized Web or Android engagement."
          action={
            <Button
              variant="outline"
              size="sm"
              onClick={() => {
                setSearch('');
                setModuleFilter('all');
                setAuthFilter('all');
              }}
            >
              Reset Filters
            </Button>
          }
        />
      )}

      {!isLoading && !error && filtered.length > 0 && (
        <Card>
          <div className="sr-only" role="status" aria-live="polite">
            Showing {paged.length} of {filtered.length} engagements, sorted by {sortBy} {sortDir}.
          </div>
          <div
            tabIndex={0}
            role="region"
            aria-labelledby="engagements-table-caption"
            className="table-scroll-region"
          >
            <table className="w-full min-w-[920px] border-collapse text-left text-xs">
              <caption id="engagements-table-caption" className="visually-hidden">
                Authorized VAPT projects and engagements inventory
              </caption>
              <thead className="border-b border-border-subtle bg-elevated/80 text-[11px] uppercase tracking-wider text-ink-secondary">
                <tr>
                  <th
                    scope="col"
                    aria-sort={sortBy === 'name' ? sortDir : undefined}
                    className="p-0"
                  >
                    <button
                      type="button"
                      aria-description="Sortable"
                      onClick={() => toggleSort('name')}
                      className="flex w-full items-center gap-1.5 px-4 py-3 text-left font-semibold hover:text-ink-primary cursor-pointer"
                    >
                      Engagement / Stack
                      <ArrowUpDown className="h-3.5 w-3.5" aria-hidden="true" />
                    </button>
                  </th>
                  <th scope="col" className="px-4 py-3 font-semibold">Module &amp; Env</th>
                  <th scope="col" className="px-4 py-3 font-semibold">Authorization</th>
                  <th
                    scope="col"
                    aria-sort={sortBy === 'validatedCount' ? sortDir : undefined}
                    className="p-0"
                  >
                    <button
                      type="button"
                      aria-description="Sortable"
                      onClick={() => toggleSort('validatedCount')}
                      className="flex w-full items-center gap-1.5 px-4 py-3 text-left font-semibold hover:text-ink-primary cursor-pointer"
                    >
                      Validated vs. Candidates
                      <ArrowUpDown className="h-3.5 w-3.5" aria-hidden="true" />
                    </button>
                  </th>
                  <th
                    scope="col"
                    aria-sort={sortBy === 'coveragePercent' ? sortDir : undefined}
                    className="p-0"
                  >
                    <button
                      type="button"
                      aria-description="Sortable"
                      onClick={() => toggleSort('coveragePercent')}
                      className="flex w-full items-center gap-1.5 px-4 py-3 text-left font-semibold hover:text-ink-primary cursor-pointer"
                    >
                      Coverage &amp; Source
                      <ArrowUpDown className="h-3.5 w-3.5" aria-hidden="true" />
                    </button>
                  </th>
                  <th scope="col" className="px-4 py-3 font-semibold text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border-subtle">
                {paged.map((eng) => (
                  <tr key={eng.id} className="hover:bg-elevated/40 transition-colors">
                    <th scope="row" className="px-4 py-3.5 font-normal">
                      <div className="space-y-0.5">
                        <div className="flex items-center gap-2">
                          <span className="font-mono text-[11px] font-semibold text-cyber">
                            {eng.id}
                          </span>
                          <span className="font-semibold text-ink-primary">{eng.name}</span>
                        </div>
                        <p className="text-[11px] text-ink-secondary">
                          {eng.application} · {eng.stack}
                        </p>
                        <p className="text-[10px] text-ink-muted">
                          Lead: {eng.leadPentester} · Dev Owner: {eng.ownerDeveloper}
                        </p>
                      </div>
                    </th>
                    <td className="px-4 py-3.5">
                      <div className="flex flex-col gap-1.5 items-start">
                        <div className="flex flex-wrap gap-1">
                          {eng.modules.map((m) => (
                            <ModuleBadge key={m} module={m} />
                          ))}
                        </div>
                        <Badge className="border-border-strong bg-inset text-[10px] uppercase text-ink-secondary">
                          {eng.environment}
                        </Badge>
                      </div>
                    </td>
                    <td className="px-4 py-3.5">
                      <div className="space-y-1">
                        {eng.authorizationStatus === 'approved' ? (
                          <Badge className="border-emerald-500/45 bg-emerald-500/12 text-emerald-700 dark:text-emerald-300">
                            <ShieldCheck className="h-3 w-3" aria-hidden="true" />
                            Approved
                          </Badge>
                        ) : (
                          <Badge className="border-amber-500/45 bg-amber-500/12 text-amber-800 dark:text-amber-300">
                            <ShieldAlert className="h-3 w-3" aria-hidden="true" />
                            {eng.authorizationStatus.replace('_', ' ')}
                          </Badge>
                        )}
                        <p className="font-mono text-[10px] text-ink-muted">
                          {eng.scopePolicy.authorization.approvalReference}
                        </p>
                      </div>
                    </td>
                    <td className="px-4 py-3.5 font-mono tabular-nums">
                      <div className="flex items-center gap-2">
                        <span className="rounded bg-emerald-500/12 px-2 py-0.5 font-semibold text-emerald-700 dark:text-emerald-300">
                          {eng.validatedCount} validated
                        </span>
                        <span className="rounded border border-dashed border-amber-500/50 bg-amber-500/10 px-2 py-0.5 text-amber-800 dark:text-amber-300">
                          {eng.candidateCount} candidates
                        </span>
                      </div>
                      <p className="mt-1 text-[10px] text-ink-muted font-sans">
                        {eng.criticalHighValidated} Crit/High · {eng.remediatedCount} fixed
                      </p>
                    </td>
                    <td className="px-4 py-3.5">
                      <div className="space-y-1.5 max-w-52">
                        <div className="flex items-center justify-between text-[11px] font-mono tabular-nums">
                          <span>{eng.coveragePercent}%</span>
                          <span
                            className={cn(
                              'text-[10px] font-sans font-medium',
                              eng.scopePolicy.sourceSnapshotStatus === 'verified_available'
                                ? 'text-emerald-600 dark:text-emerald-400'
                                : eng.scopePolicy.sourceSnapshotStatus === 'partial_decompiled'
                                  ? 'text-amber-600 dark:text-amber-300'
                                  : 'text-rose-600 dark:text-rose-400',
                            )}
                          >
                            {eng.scopePolicy.sourceSnapshotStatus.replace('_', ' ')}
                          </span>
                        </div>
                        <div className="h-1.5 w-full overflow-hidden rounded-full bg-elevated">
                          <div
                            className="h-full rounded-full bg-cyber"
                            style={{ width: `${eng.coveragePercent}%` }}
                          />
                        </div>
                      </div>
                    </td>
                    <td className="px-4 py-3.5 text-right">
                      <div className="flex justify-end gap-1.5">
                        <Link to={`/scope?engagement=${eng.id}`}>
                          <Button variant="outline" size="sm">Scope</Button>
                        </Link>
                        <Link to={`/vulnerabilities?engagement=${eng.id}`}>
                          <Button variant="secondary" size="sm">Findings</Button>
                        </Link>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="flex items-center justify-between border-t border-border-subtle px-4 py-3 text-xs text-ink-secondary">
            <span>
              Page {page} of {totalPages} · {filtered.length} engagement(s)
            </span>
            <div className="flex gap-2">
              <Button
                variant="outline"
                size="sm"
                disabled={page <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
              >
                Previous
              </Button>
              <Button
                variant="outline"
                size="sm"
                disabled={page >= totalPages}
                onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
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
