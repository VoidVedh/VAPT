import { useState } from 'react';
import { Link } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { CheckCircle2, Clock, ShieldAlert, XCircle } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card, CardContent } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Label, Textarea } from '@/components/ui/input';
import { ModalDialog } from '@/components/ui/modal-dialog';
import { PageHeader } from '@/components/shared/PageHeader';
import { EmptyState, ErrorState, GuidanceCallout, LoadingState } from '@/components/shared/StatePanels';
import { vaptApi } from '@/services/api-client';
import { useAppStore } from '@/state/app-store';
import type { ApprovalRequest } from '@/types/domain';
import { formatDateTime } from '@/utils/helpers';

export function ApprovalCenterPage() {
  const queryClient = useQueryClient();
  const { currentUser } = useAppStore();
  const [statusFilter, setStatusFilter] = useState<'all' | ApprovalRequest['status']>('all');
  const [activeApproval, setActiveApproval] = useState<ApprovalRequest | null>(null);
  const [decisionNote, setDecisionNote] = useState('');

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['approvals'],
    queryFn: () => vaptApi.listApprovals(),
  });

  const decideMutation = useMutation({
    mutationFn: (params: {
      id: string;
      decision: 'approved' | 'rejected' | 'changes_requested';
      note: string;
    }) => vaptApi.decideApproval(params.id, params.decision, params.note, currentUser.name, currentUser.role),
    onSuccess: () => {
      setActiveApproval(null);
      setDecisionNote('');
      queryClient.invalidateQueries({ queryKey: ['approvals'] });
      queryClient.invalidateQueries({ queryKey: ['engagements'] });
      queryClient.invalidateQueries({ queryKey: ['auditLogs'] });
    },
  });

  const approvals = (data?.data ?? []).filter(
    (a) => statusFilter === 'all' || a.status === statusFilter,
  );

  return (
    <div className="space-y-6">
      <PageHeader
        title="Approval Center"
        description="Written scope sign-offs, active DAST windows, dynamic Android emulator authorizations, and formal risk-acceptance workflows."
        actions={
          <div className="flex flex-wrap gap-1.5" role="group" aria-label="Filter approvals by status">
            {(['all', 'pending', 'approved', 'changes_requested', 'rejected'] as const).map((st) => (
              <Button
                key={st}
                size="sm"
                variant={statusFilter === st ? 'default' : 'outline'}
                onClick={() => setStatusFilter(st)}
              >
                {st.replace('_', ' ')}
              </Button>
            ))}
          </div>
        }
      />

      <GuidanceCallout title="Separation of duties">
        In production FastAPI deployments, only users with the server-verified <strong>Approver</strong> role can sign scope approvals. Approving a scope request immediately unlocks Web or Android assessment runs for that engagement.
      </GuidanceCallout>

      {isLoading && <LoadingState label="Loading approval queue..." />}
      {error && (
        <ErrorState
          message={error instanceof Error ? error.message : 'Unable to fetch approval requests.'}
          onRetry={() => refetch()}
        />
      )}

      {!isLoading && !error && approvals.length === 0 && (
        <EmptyState
          title="No approval requests in this queue"
          description="Change the filter above or create a new engagement to queue a written scope authorization."
        />
      )}

      {!isLoading && !error && approvals.length > 0 && (
        <div className="space-y-3">
          {approvals.map((req) => (
            <Card key={req.id}>
              <CardContent className="p-5 flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
                <div className="space-y-2 min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono text-xs font-semibold text-cyber">{req.id}</span>
                    <Badge className="border-border-strong bg-inset text-[11px] uppercase text-ink-secondary">
                      {req.type.replaceAll('_', ' ')}
                    </Badge>
                    <Badge
                      className={
                        req.status === 'approved'
                          ? 'border-emerald-500/45 bg-emerald-500/12 text-emerald-700 dark:text-emerald-300'
                          : req.status === 'pending'
                            ? 'border-amber-500/45 bg-amber-500/12 text-amber-800 dark:text-amber-300'
                            : 'border-rose-500/45 bg-rose-500/12 text-rose-700 dark:text-rose-300'
                      }
                    >
                      {req.status === 'approved' && <CheckCircle2 className="h-3 w-3" aria-hidden="true" />}
                      {req.status === 'pending' && <Clock className="h-3 w-3" aria-hidden="true" />}
                      {req.status === 'rejected' && <XCircle className="h-3 w-3" aria-hidden="true" />}
                      {req.status === 'changes_requested' && <ShieldAlert className="h-3 w-3" aria-hidden="true" />}
                      {req.status.replace('_', ' ')}
                    </Badge>
                    <Badge
                      className={
                        req.riskLevel === 'high'
                          ? 'border-rose-500/40 bg-rose-500/10 text-rose-700 dark:text-rose-300'
                          : req.riskLevel === 'medium'
                            ? 'border-amber-500/40 bg-amber-500/10 text-amber-800 dark:text-amber-300'
                            : 'border-sky-500/40 bg-sky-500/10 text-sky-700 dark:text-sky-300'
                      }
                    >
                      Risk: {req.riskLevel}
                    </Badge>
                  </div>
                  <h2 className="text-sm font-semibold text-ink-primary">{req.engagementName}</h2>
                  <p className="text-xs leading-relaxed text-ink-secondary">{req.summary}</p>
                  <div className="flex flex-wrap gap-x-4 gap-y-1 font-mono text-[11px] text-ink-muted">
                    <span>Digest: {req.scopeDigest}</span>
                    <span>Requested by {req.requestedBy} ({formatDateTime(req.requestedAt)})</span>
                    <span>Expires {formatDateTime(req.expiresAt)}</span>
                  </div>
                  {req.decisionNote && (
                    <p className="rounded-lg border border-border-subtle bg-elevated px-3 py-2 text-xs text-ink-secondary">
                      <strong>Decision Rationale:</strong> {req.decisionNote}
                    </p>
                  )}
                </div>

                <div className="flex flex-wrap items-center gap-2 shrink-0">
                  <Link to={`/scope?engagement=${req.engagementId}`}>
                    <Button variant="outline" size="sm">Inspect Scope</Button>
                  </Link>
                  <Button
                    size="sm"
                    variant={req.status === 'pending' ? 'default' : 'secondary'}
                    onClick={() => {
                      setActiveApproval(req);
                      setDecisionNote(req.decisionNote || '');
                    }}
                  >
                    {req.status === 'pending' ? 'Review & Decide' : 'Update Decision'}
                  </Button>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      <ModalDialog
        open={Boolean(activeApproval)}
        onClose={() => setActiveApproval(null)}
        title={`Authorization Decision — ${activeApproval?.id ?? ''}`}
        description={activeApproval?.engagementName}
        footer={
          <>
            <Button variant="ghost" onClick={() => setActiveApproval(null)}>
              Cancel
            </Button>
            <Button
              variant="outline"
              disabled={decideMutation.isPending}
              onClick={() =>
                activeApproval &&
                decideMutation.mutate({
                  id: activeApproval.id,
                  decision: 'changes_requested',
                  note: decisionNote || 'Additional scope safeguards required before approval.',
                })
              }
            >
              Request Changes
            </Button>
            <Button
              variant="destructive"
              disabled={decideMutation.isPending}
              onClick={() =>
                activeApproval &&
                decideMutation.mutate({
                  id: activeApproval.id,
                  decision: 'rejected',
                  note: decisionNote || 'Rejected due to policy boundary mismatch.',
                })
              }
            >
              Reject
            </Button>
            <Button
              disabled={decideMutation.isPending}
              onClick={() =>
                activeApproval &&
                decideMutation.mutate({
                  id: activeApproval.id,
                  decision: 'approved',
                  note: decisionNote || `Approved by ${currentUser.name} within declared scope policy.`,
                })
              }
            >
              Approve Scope
            </Button>
          </>
        }
      >
        {activeApproval && (
          <div className="space-y-4 text-xs">
            <div className="rounded-lg border border-border-subtle bg-elevated p-3 space-y-1">
              <p className="font-semibold text-ink-primary">{activeApproval.summary}</p>
              <p className="font-mono text-[11px] text-ink-muted">{activeApproval.scopeDigest}</p>
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="approval-decision-note">Audit Rationale / Conditions</Label>
              <Textarea
                id="approval-decision-note"
                value={decisionNote}
                onChange={(e) => setDecisionNote(e.target.value)}
                placeholder="Record testing window constraints, excluded paths, or compensating controls..."
                autoFocus
              />
            </div>
          </div>
        )}
      </ModalDialog>
    </div>
  );
}
