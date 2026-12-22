import { useEffect, useMemo, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { CheckCircle2, Code2, GitPullRequest, RotateCcw } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { LifecycleStatusBadge, ModuleBadge, SeverityBadge } from '@/components/ui/badge';
import { Input, Label, Textarea } from '@/components/ui/input';
import { PageHeader } from '@/components/shared/PageHeader';
import {
  EmptyState,
  ErrorState,
  GuidanceCallout,
  LoadingState,
  ReferenceLinkCard,
} from '@/components/shared/StatePanels';
import { developerRemediationSchema } from '@/schemas/vapt';
import { vaptApi } from '@/services/api-client';
import { useAppStore } from '@/state/app-store';
import { cn } from '@/utils/helpers';

export function DeveloperRemediationWorkspacePage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const queryClient = useQueryClient();
  const { currentUser } = useAppStore();

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['findings'],
    queryFn: () => vaptApi.listFindings(),
  });

  // Developers ONLY see validated vulnerabilities — never unverified scanner noise!
  const devQueue = useMemo(
    () =>
      (data?.data ?? []).filter(
        (f) =>
          f.isValidated &&
          f.validationStatus !== 'false_positive' &&
          f.validationStatus !== 'risk_accepted',
      ),
    [data],
  );

  const requestedId = searchParams.get('finding');
  const selected = devQueue.find((f) => f.id === requestedId) ?? devQueue[0] ?? null;

  const [prUrl, setPrUrl] = useState('');
  const [devNotes, setDevNotes] = useState('');
  const [statusMsg, setStatusMsg] = useState<{ kind: 'ok' | 'err'; text: string } | null>(null);

  useEffect(() => {
    if (!selected) return;
    setPrUrl(selected.remediationPrUrl ?? '');
    setDevNotes(selected.developerNotes ?? '');
    setStatusMsg(null);
  }, [selected]);

  const updateMutation = useMutation({
    mutationFn: (nextStatus: 'in_remediation' | 'ready_for_retest') => {
      if (!selected) throw new Error('No finding selected.');
      const parsed = developerRemediationSchema.safeParse({
        findingId: selected.id,
        status: nextStatus,
        remediationPrUrl: prUrl,
        developerNotes: devNotes,
      });
      if (!parsed.success) {
        throw new Error(parsed.error.issues[0]?.message ?? 'Invalid remediation update.');
      }
      return vaptApi.submitDeveloperRemediation(parsed.data, currentUser.name, currentUser.role);
    },
    onSuccess: (env) => {
      setStatusMsg({
        kind: 'ok',
        text:
          env.data.validationStatus === 'ready_for_retest'
            ? `Queued retest for ${env.data.id} and notified assigned pentester (${env.data.assignedPentester}).`
            : `Saved engineering progress for ${env.data.id}.`,
      });
      queryClient.invalidateQueries({ queryKey: ['findings'] });
      queryClient.invalidateQueries({ queryKey: ['retests'] });
      queryClient.invalidateQueries({ queryKey: ['auditLogs'] });
    },
    onError: (err) => {
      setStatusMsg({
        kind: 'err',
        text: err instanceof Error ? err.message : 'Unable to save remediation update.',
      });
    },
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title="Developer Remediation Workspace"
        description="Noise-free remediation backlog containing only pentester-validated vulnerabilities with verified code lines, patch examples, SLA targets, and one-click retest requests."
        actions={
          <Link to="/retests">
            <Button variant="outline" size="sm">
              <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
              View Retest Queue
            </Button>
          </Link>
        }
      />

      <GuidanceCallout title="Actionable developer handoff">
        Automated scanner candidates are intentionally hidden from this view. Every item here has been validated by AppSec, includes exact root-cause guidance, and links straight to the verified code line where available.
      </GuidanceCallout>

      {isLoading && <LoadingState label="Loading developer remediation queue..." />}
      {error && (
        <ErrorState
          message={error instanceof Error ? error.message : 'Unable to load remediation backlog.'}
          onRetry={() => refetch()}
        />
      )}

      {!isLoading && !error && !selected && (
        <EmptyState
          title="No validated vulnerabilities awaiting remediation"
          description="All validated items are resolved or empty dataset simulation is enabled."
        />
      )}

      {!isLoading && !error && selected && (
        <div className="grid gap-6 xl:grid-cols-12">
          <div className="xl:col-span-4 space-y-2.5">
            <p className="text-xs font-semibold uppercase tracking-wider text-ink-muted">
              Validated Engineering Backlog ({devQueue.length})
            </p>
            {devQueue.map((item) => (
              <button
                key={item.id}
                type="button"
                onClick={() => setSearchParams({ finding: item.id })}
                className={cn(
                  'w-full rounded-xl border p-3.5 text-left text-xs transition-colors cursor-pointer space-y-1.5',
                  item.id === selected.id
                    ? 'border-cyber bg-cyan-500/10'
                    : 'border-border-subtle bg-card hover:border-border-strong',
                )}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono font-semibold text-cyber">{item.id}</span>
                  <SeverityBadge severity={item.assessedSeverity} />
                </div>
                <p className="font-semibold text-ink-primary">{item.title}</p>
                <div className="flex flex-wrap items-center justify-between gap-2 text-[11px]">
                  <LifecycleStatusBadge status={item.validationStatus} />
                  <span className="font-mono text-ink-muted">SLA: {item.slaDueDate ?? '—'}</span>
                </div>
              </button>
            ))}
          </div>

          <div className="xl:col-span-8 space-y-4">
            <Card>
              <CardHeader>
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-xs font-semibold text-cyber">{selected.id}</span>
                      <ModuleBadge module={selected.module} />
                      <SeverityBadge severity={selected.assessedSeverity} />
                      <LifecycleStatusBadge status={selected.validationStatus} />
                    </div>
                    <CardTitle>{selected.title}</CardTitle>
                    <CardDescription>
                      Owner: {selected.assignedDeveloper ?? 'Unassigned'} · SLA Due: {selected.slaDueDate ?? 'Standard'}
                    </CardDescription>
                  </div>
                  <Link to={`/vulnerabilities/${selected.id}`}>
                    <Button variant="outline" size="sm">Full Forensic Details</Button>
                  </Link>
                </div>
              </CardHeader>
              <CardContent className="space-y-5">
                <div className="grid gap-4 sm:grid-cols-2 text-xs">
                  <div className="rounded-lg border border-border-subtle bg-inset p-3.5 space-y-1">
                    <p className="font-semibold text-ink-primary">Root Cause</p>
                    <p className="leading-relaxed text-ink-secondary">{selected.rootCause}</p>
                  </div>
                  <div className="rounded-lg border border-border-subtle bg-inset p-3.5 space-y-1">
                    <p className="font-semibold text-ink-primary">Business Impact</p>
                    <p className="leading-relaxed text-ink-secondary">{selected.businessImpact}</p>
                  </div>
                </div>

                <div className="space-y-2">
                  <h3 className="flex items-center gap-1.5 text-xs font-semibold text-ink-secondary">
                    <Code2 className="h-3.5 w-3.5 text-cyber" aria-hidden="true" />
                    Verified Source &amp; Component References
                  </h3>
                  {selected.references.map((ref) => (
                    <ReferenceLinkCard key={ref.id} reference={ref} findingId={selected.id} />
                  ))}
                </div>

                <div className="rounded-xl border border-cyan-500/35 bg-cyan-500/8 p-4 space-y-2 text-xs">
                  <p className="font-semibold text-ink-primary">Recommended Patch Guidance</p>
                  <p className="leading-relaxed text-ink-secondary">{selected.remediationGuidance}</p>
                  {selected.remediationCodeExample && (
                    <pre className="mt-2 overflow-x-auto rounded-lg border border-border-subtle bg-card p-3 font-mono text-[11px] text-ink-primary">
                      {selected.remediationCodeExample}
                    </pre>
                  )}
                </div>

                {statusMsg && (
                  <div
                    role={statusMsg.kind === 'err' ? 'alert' : 'status'}
                    className={cn(
                      'flex items-center gap-2 rounded-lg border px-3 py-2 text-xs',
                      statusMsg.kind === 'ok'
                        ? 'border-emerald-500/45 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300'
                        : 'border-rose-500/45 bg-rose-500/10 text-rose-600 dark:text-rose-300',
                    )}
                  >
                    <CheckCircle2 className="h-4 w-4 shrink-0" aria-hidden="true" />
                    <span>{statusMsg.text}</span>
                  </div>
                )}

                <div className="space-y-4 border-t border-border-subtle pt-4">
                  <div className="space-y-1.5">
                    <Label htmlFor="dev-pr">Pull Request / Commit Reference</Label>
                    <div className="relative">
                      <GitPullRequest className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-ink-muted" aria-hidden="true" />
                      <Input
                        id="dev-pr"
                        value={prUrl}
                        onChange={(e) => setPrUrl(e.target.value)}
                        placeholder="PR#425-fix-authorization or commit:81a2f4c"
                        className="pl-9 font-mono text-xs"
                      />
                    </div>
                  </div>
                  <div className="space-y-1.5">
                    <Label htmlFor="dev-notes">Patch Summary &amp; Verification Instructions *</Label>
                    <Textarea
                      id="dev-notes"
                      value={devNotes}
                      onChange={(e) => setDevNotes(e.target.value)}
                      placeholder="Describe the fix, staging build number, and regression test cases added..."
                    />
                  </div>
                  <div className="flex flex-wrap justify-end gap-2">
                    <Button
                      variant="outline"
                      disabled={updateMutation.isPending}
                      onClick={() => updateMutation.mutate('in_remediation')}
                    >
                      Save Progress
                    </Button>
                    <Button
                      disabled={updateMutation.isPending}
                      onClick={() => updateMutation.mutate('ready_for_retest')}
                    >
                      <RotateCcw className="h-4 w-4" aria-hidden="true" />
                      Submit Fix &amp; Request Retest
                    </Button>
                  </div>
                </div>
              </CardContent>
            </Card>
          </div>
        </div>
      )}
    </div>
  );
}
