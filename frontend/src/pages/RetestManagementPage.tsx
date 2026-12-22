import { useState } from 'react';
import { Link } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { AlertTriangle, CheckCircle2, Clock, RotateCcw, XCircle } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card, CardContent } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Label, Textarea } from '@/components/ui/input';
import { ModalDialog } from '@/components/ui/modal-dialog';
import { PageHeader } from '@/components/shared/PageHeader';
import { EmptyState, ErrorState, GuidanceCallout, LoadingState } from '@/components/shared/StatePanels';
import { retestVerdictSchema } from '@/schemas/vapt';
import { vaptApi } from '@/services/api-client';
import { useAppStore } from '@/state/app-store';
import type { RetestAttempt } from '@/types/domain';
import { formatDateTime } from '@/utils/helpers';

export function RetestManagementPage() {
  const queryClient = useQueryClient();
  const { currentUser } = useAppStore();

  const retestsQ = useQuery({
    queryKey: ['retests'],
    queryFn: () => vaptApi.listRetests(),
  });
  const findingsQ = useQuery({
    queryKey: ['findings'],
    queryFn: () => vaptApi.listFindings(),
  });

  const [filter, setFilter] = useState<'all' | RetestAttempt['status']>('all');
  const [activeRetest, setActiveRetest] = useState<RetestAttempt | null>(null);
  const [verdictNotes, setVerdictNotes] = useState('');
  const [verdictError, setVerdictError] = useState<string | null>(null);

  const verdictMutation = useMutation({
    mutationFn: (status: 'verified_fixed' | 'still_vulnerable' | 'partial_blocked') => {
      if (!activeRetest) throw new Error('No retest selected.');
      const parsed = retestVerdictSchema.safeParse({
        retestId: activeRetest.id,
        status,
        notes: verdictNotes,
      });
      if (!parsed.success) {
        throw new Error(parsed.error.issues[0]?.message ?? 'Provide retest rationale.');
      }
      return vaptApi.submitRetestVerdict(parsed.data, currentUser.name, currentUser.role);
    },
    onSuccess: () => {
      setActiveRetest(null);
      setVerdictNotes('');
      setVerdictError(null);
      queryClient.invalidateQueries({ queryKey: ['retests'] });
      queryClient.invalidateQueries({ queryKey: ['findings'] });
      queryClient.invalidateQueries({ queryKey: ['auditLogs'] });
    },
    onError: (err) => {
      setVerdictError(err instanceof Error ? err.message : 'Unable to save verdict.');
    },
  });

  const findingsMap = new Map((findingsQ.data?.data ?? []).map((f) => [f.id, f]));
  const retests = (retestsQ.data?.data ?? []).filter((r) => filter === 'all' || r.status === filter);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Retest Management"
        description="Verify engineering remediation patches with structured checklists, build provenance, and explicit Verified Fixed / Still Vulnerable / Partial outcomes."
        actions={
          <div className="flex flex-wrap gap-1.5" role="group" aria-label="Filter retests by status">
            {(['all', 'queued', 'in_progress', 'verified_fixed', 'still_vulnerable', 'partial_blocked'] as const).map(
              (st) => (
                <Button
                  key={st}
                  size="sm"
                  variant={filter === st ? 'default' : 'outline'}
                  onClick={() => setFilter(st)}
                >
                  {st.replace('_', ' ')}
                </Button>
              ),
            )}
          </div>
        }
      />

      <GuidanceCallout title="Closing the vulnerability lifecycle">
        A finding is only marked <strong>Verified Fixed</strong> after an independent pentester replays the reproduction steps against the patched build and documents evidence. Partial fixes (such as fixing only one of two root causes) are returned to engineering with clear notes.
      </GuidanceCallout>

      {(retestsQ.isLoading || findingsQ.isLoading) && <LoadingState label="Loading retest queue..." />}
      {retestsQ.error && (
        <ErrorState
          message={retestsQ.error instanceof Error ? retestsQ.error.message : 'Failed to load retests.'}
          onRetry={() => retestsQ.refetch()}
        />
      )}

      {!retestsQ.isLoading && !retestsQ.error && retests.length === 0 && (
        <EmptyState
          title="No retest requests match this filter"
          description="Developers can submit fixes from the Developer Remediation Workspace to queue a new verification retest."
        />
      )}

      {!retestsQ.isLoading && !retestsQ.error && retests.length > 0 && (
        <div className="space-y-4">
          {retests.map((rt) => {
            const linked = findingsMap.get(rt.findingId);
            return (
              <Card key={rt.id}>
                <CardContent className="p-5 flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
                  <div className="space-y-2.5 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-xs font-semibold text-cyber">{rt.id}</span>
                      <Link
                        to={`/vulnerabilities/${rt.findingId}`}
                        className="font-mono text-xs font-semibold text-ink-primary hover:text-cyber hover:underline"
                      >
                        {rt.findingId}
                      </Link>
                      <Badge
                        className={
                          rt.status === 'verified_fixed'
                            ? 'border-emerald-500/45 bg-emerald-500/12 text-emerald-700 dark:text-emerald-300'
                            : rt.status === 'still_vulnerable'
                              ? 'border-rose-500/45 bg-rose-500/12 text-rose-700 dark:text-rose-300'
                              : rt.status === 'partial_blocked'
                                ? 'border-amber-500/45 bg-amber-500/12 text-amber-800 dark:text-amber-300'
                                : 'border-cyan-500/45 bg-cyan-500/12 text-cyan-800 dark:text-cyan-300'
                        }
                      >
                        {rt.status === 'verified_fixed' && <CheckCircle2 className="h-3 w-3" aria-hidden="true" />}
                        {rt.status === 'still_vulnerable' && <XCircle className="h-3 w-3" aria-hidden="true" />}
                        {rt.status === 'partial_blocked' && <AlertTriangle className="h-3 w-3" aria-hidden="true" />}
                        {(rt.status === 'queued' || rt.status === 'in_progress') && (
                          <Clock className="h-3 w-3" aria-hidden="true" />
                        )}
                        {rt.status.replace('_', ' ')}
                      </Badge>
                    </div>
                    <h2 className="text-sm font-semibold text-ink-primary">
                      {linked?.title ?? 'Linked Vulnerability'}
                    </h2>
                    <p className="text-xs leading-relaxed text-ink-secondary">{rt.notes}</p>
                    <div className="flex flex-wrap gap-x-4 gap-y-1 font-mono text-[11px] text-ink-muted">
                      <span>Build: {rt.targetBuild}</span>
                      <span>Ref: {rt.commitOrPrRef}</span>
                      <span>Requested by {rt.requestedBy} ({formatDateTime(rt.requestedAt)})</span>
                      <span>Tester: {rt.assignedTester}</span>
                    </div>

                    <ul className="mt-2 space-y-1 text-xs text-ink-secondary">
                      {rt.verificationChecklist.map((chk) => (
                        <li key={chk.id} className="flex items-center gap-2">
                          <span
                            className={
                              chk.checked
                                ? 'text-emerald-500 font-bold'
                                : 'text-ink-muted'
                            }
                            aria-hidden="true"
                          >
                            {chk.checked ? '✓' : '○'}
                          </span>
                          <span>{chk.label}</span>
                        </li>
                      ))}
                    </ul>
                  </div>

                  <div className="flex flex-wrap items-center gap-2 shrink-0">
                    <Link to={`/vulnerabilities/${rt.findingId}`}>
                      <Button variant="outline" size="sm">Inspect Finding</Button>
                    </Link>
                    <Button
                      size="sm"
                      onClick={() => {
                        setActiveRetest(rt);
                        setVerdictNotes(rt.notes);
                        setVerdictError(null);
                      }}
                    >
                      <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
                      Record Retest Verdict
                    </Button>
                  </div>
                </CardContent>
              </Card>
            );
          })}
        </div>
      )}

      <ModalDialog
        open={Boolean(activeRetest)}
        onClose={() => setActiveRetest(null)}
        title={`Record Retest Verdict — ${activeRetest?.id ?? ''}`}
        description={`Finding ${activeRetest?.findingId ?? ''} · Build ${activeRetest?.targetBuild ?? ''}`}
        footer={
          <>
            <Button variant="ghost" onClick={() => setActiveRetest(null)}>
              Cancel
            </Button>
            <Button
              variant="outline"
              disabled={verdictMutation.isPending}
              onClick={() => verdictMutation.mutate('partial_blocked')}
            >
              Partial / Blocked
            </Button>
            <Button
              variant="destructive"
              disabled={verdictMutation.isPending}
              onClick={() => verdictMutation.mutate('still_vulnerable')}
            >
              Still Vulnerable
            </Button>
            <Button
              disabled={verdictMutation.isPending}
              onClick={() => verdictMutation.mutate('verified_fixed')}
            >
              Mark Verified Fixed
            </Button>
          </>
        }
      >
        <div className="space-y-4 text-xs">
          {verdictError && (
            <p role="alert" className="rounded-lg border border-rose-500/45 bg-rose-500/10 px-3 py-2 text-rose-600 dark:text-rose-300">
              {verdictError}
            </p>
          )}
          <div className="space-y-1.5">
            <Label htmlFor="rt-notes">Retest Evidence &amp; Verification Notes *</Label>
            <Textarea
              id="rt-notes"
              value={verdictNotes}
              onChange={(e) => setVerdictNotes(e.target.value)}
              placeholder="Summarize replayed test cases, HTTP/APK responses, and any remaining limitations..."
              autoFocus
            />
          </div>
        </div>
      </ModalDialog>
    </div>
  );
}
