import { useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  Clock,
  FlaskConical,
  Slash,
  XCircle,
} from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge, ModuleBadge } from '@/components/ui/badge';
import { PageHeader } from '@/components/shared/PageHeader';
import {
  EmptyState,
  ErrorState,
  GuidanceCallout,
  LoadingState,
  PartialCoverageBanner,
} from '@/components/shared/StatePanels';
import { vaptApi } from '@/services/api-client';
import type { AssessmentRun, RunStageStatus } from '@/types/domain';
import { cn, formatDateTime } from '@/utils/helpers';

const STAGE_STYLE: Record<RunStageStatus, { badge: string; label: string }> = {
  completed: {
    badge: 'border-emerald-500/45 bg-emerald-500/12 text-emerald-700 dark:text-emerald-300',
    label: 'Completed',
  },
  completed_with_warnings: {
    badge: 'border-amber-500/45 bg-amber-500/12 text-amber-800 dark:text-amber-300',
    label: 'Partial / Warnings',
  },
  running: {
    badge: 'border-cyan-500/45 bg-cyan-500/12 text-cyan-800 dark:text-cyan-300',
    label: 'Running (Demo)',
  },
  queued: {
    badge: 'border-border-strong bg-elevated text-ink-secondary',
    label: 'Queued',
  },
  failed: {
    badge: 'border-rose-500/45 bg-rose-500/12 text-rose-700 dark:text-rose-300',
    label: 'Failed / Aborted',
  },
  skipped: {
    badge: 'border-dashed border-border-strong bg-inset text-ink-muted',
    label: 'Skipped',
  },
  unavailable: {
    badge: 'border-dashed border-amber-500/45 bg-amber-500/10 text-amber-800 dark:text-amber-300',
    label: 'Unavailable',
  },
};

export function LiveAssessmentProgressPage() {
  const { runId } = useParams<{ runId?: string }>();
  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['runs'],
    queryFn: () => vaptApi.listRuns(),
  });

  const runs = data?.data ?? [];
  const [selectedId, setSelectedId] = useState<string | null>(runId ?? null);
  const activeRun: AssessmentRun | null =
    runs.find((r) => r.id === (runId ?? selectedId)) ?? runs[0] ?? null;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Live Assessment Progress"
        description="Inspect stage-by-stage execution telemetry, parser analysis errors, partial-coverage advisories, and failed safety guardrails."
        actions={
          <Link to="/assessments/new">
            <Button size="sm">New Assessment Run</Button>
          </Link>
        }
      />

      <GuidanceCallout title="Reading run outcomes honestly">
        Notice how the platform distinguishes <strong>Completed</strong>, <strong>Partial Coverage</strong> (missing worker or parser warnings), and <strong>Failed / Aborted</strong> (e.g., Colima network guardrail). Scanner completion never equals application security — all output counts are unverified candidates awaiting manual triage.
      </GuidanceCallout>

      {isLoading && <LoadingState label="Loading assessment runs..." />}
      {error && (
        <ErrorState
          message={error instanceof Error ? error.message : 'Unable to fetch run telemetry.'}
          onRetry={() => refetch()}
        />
      )}

      {!isLoading && !error && runs.length === 0 && (
        <EmptyState
          title="No assessment runs recorded"
          description="Queue a demonstration Web or Android run from the Assessment Module Selection page."
          action={
            <Link to="/assessments/new">
              <Button>Select Module</Button>
            </Link>
          }
        />
      )}

      {!isLoading && !error && activeRun && (
        <div className="grid gap-6 xl:grid-cols-12">
          {/* Left Run Selector */}
          <div className="xl:col-span-4 space-y-3">
            <p className="text-xs font-semibold uppercase tracking-wider text-ink-muted">
              Synthetic Runs ({runs.length})
            </p>
            {runs.map((run) => (
              <button
                key={run.id}
                type="button"
                onClick={() => setSelectedId(run.id)}
                className={cn(
                  'w-full rounded-xl border p-4 text-left transition-colors cursor-pointer',
                  activeRun.id === run.id
                    ? 'border-cyber bg-cyan-500/8'
                    : 'border-border-subtle bg-card hover:border-border-strong',
                )}
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-mono text-xs font-semibold text-ink-primary">{run.id}</span>
                  <ModuleBadge module={run.module} />
                </div>
                <p className="mt-1.5 text-xs font-medium text-ink-primary">{run.engagementName}</p>
                <div className="mt-2 flex items-center justify-between text-[11px]">
                  <Badge
                    className={
                      run.status === 'failed'
                        ? 'border-rose-500/45 bg-rose-500/12 text-rose-700 dark:text-rose-300'
                        : run.status === 'partial_coverage'
                          ? 'border-amber-500/45 bg-amber-500/12 text-amber-800 dark:text-amber-300'
                          : 'border-cyan-500/45 bg-cyan-500/12 text-cyan-800 dark:text-cyan-300'
                    }
                  >
                    {run.status.replace('_', ' ')}
                  </Badge>
                  <span className="font-mono text-[10px] text-ink-muted">
                    {formatDateTime(run.startedAt)}
                  </span>
                </div>
              </button>
            ))}
          </div>

          {/* Right Detailed Stage Telemetry */}
          <div className="xl:col-span-8 space-y-4">
            <PartialCoverageBanner
              variant={activeRun.status === 'failed' ? 'danger' : 'warning'}
              title={
                activeRun.status === 'failed'
                  ? `Run Failed / Safety Gate Aborted (${activeRun.id})`
                  : activeRun.status === 'partial_coverage'
                    ? `Partial Coverage Warning (${activeRun.id})`
                    : `Demonstration Progress Stream (${activeRun.id})`
              }
              detail={activeRun.failureOrWarningReason ?? activeRun.coverageSummary}
            />

            <Card>
              <CardHeader>
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <CardTitle className="font-mono">{activeRun.id}</CardTitle>
                      <ModuleBadge module={activeRun.module} />
                      <Badge className="border-amber-500/40 bg-amber-500/10 text-amber-800 dark:text-amber-300">
                        <FlaskConical className="h-3 w-3" aria-hidden="true" />
                        Synthetic Demo Stream
                      </Badge>
                    </div>
                    <CardDescription className="mt-1">
                      {activeRun.profileLabel} · Triggered by {activeRun.triggeredBy}
                    </CardDescription>
                  </div>
                  <Link to={`/vulnerabilities?engagement=${activeRun.engagementId}`}>
                    <Button variant="outline" size="sm">Inspect Candidate Queue</Button>
                  </Link>
                </div>
              </CardHeader>
              <CardContent className="space-y-5">
                {/* Summary Counters */}
                <div className="grid gap-3 sm:grid-cols-4">
                  <div className="rounded-lg border border-border-subtle bg-elevated/60 p-3">
                    <p className="text-[11px] text-ink-muted">Mapped Endpoints / Components</p>
                    <p className="mt-1 font-mono text-xl font-bold tabular-nums text-ink-primary">
                      {activeRun.totals.endpointsOrComponents}
                    </p>
                  </div>
                  <div className="rounded-lg border border-dashed border-amber-500/45 bg-amber-500/8 p-3">
                    <p className="text-[11px] text-amber-800 dark:text-amber-300">Raw Candidates</p>
                    <p className="mt-1 font-mono text-xl font-bold tabular-nums text-ink-primary">
                      {activeRun.totals.candidateFindings}
                    </p>
                  </div>
                  <div className="rounded-lg border border-border-subtle bg-elevated/60 p-3">
                    <p className="text-[11px] text-ink-muted">Analysis Errors</p>
                    <p className="mt-1 font-mono text-xl font-bold tabular-nums text-rose-600 dark:text-rose-400">
                      {activeRun.totals.analysisErrors}
                    </p>
                  </div>
                  <div className="rounded-lg border border-border-subtle bg-elevated/60 p-3">
                    <p className="text-[11px] text-ink-muted">Redacted Leak Signals</p>
                    <p className="mt-1 font-mono text-xl font-bold tabular-nums text-ink-primary">
                      {activeRun.totals.redactedLeakSignals}
                    </p>
                  </div>
                </div>

                {/* Stages List */}
                <div className="space-y-3">
                  <h2 className="text-xs font-semibold uppercase tracking-wider text-ink-muted">
                    Pipeline Stage Telemetry
                  </h2>
                  {activeRun.stages.map((stage) => {
                    const style = STAGE_STYLE[stage.status];
                    return (
                      <div
                        key={stage.id}
                        className="rounded-xl border border-border-subtle bg-elevated/40 p-4 space-y-2.5"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div className="flex items-center gap-2">
                            {stage.status === 'completed' && (
                              <CheckCircle2 className="h-4 w-4 text-emerald-500" aria-hidden="true" />
                            )}
                            {stage.status === 'completed_with_warnings' && (
                              <AlertTriangle className="h-4 w-4 text-amber-500" aria-hidden="true" />
                            )}
                            {stage.status === 'running' && (
                              <Activity className="h-4 w-4 text-cyber animate-pulse" aria-hidden="true" />
                            )}
                            {stage.status === 'failed' && (
                              <XCircle className="h-4 w-4 text-rose-500" aria-hidden="true" />
                            )}
                            {(stage.status === 'queued' || stage.status === 'unavailable') && (
                              <Clock className="h-4 w-4 text-ink-muted" aria-hidden="true" />
                            )}
                            {stage.status === 'skipped' && (
                              <Slash className="h-4 w-4 text-ink-muted" aria-hidden="true" />
                            )}
                            <div>
                              <p className="text-xs font-semibold text-ink-primary">{stage.name}</p>
                              <p className="font-mono text-[11px] text-ink-muted">{stage.tool}</p>
                            </div>
                          </div>
                          <div className="flex items-center gap-2">
                            {stage.analysisErrors > 0 && (
                              <Badge className="border-rose-500/40 bg-rose-500/10 text-rose-700 dark:text-rose-300">
                                {stage.analysisErrors} parser error(s)
                              </Badge>
                            )}
                            <Badge className={style.badge}>{style.label}</Badge>
                          </div>
                        </div>

                        <div
                          role="progressbar"
                          aria-label={`${stage.name} progress`}
                          aria-valuenow={stage.progressPercent}
                          aria-valuemin={0}
                          aria-valuemax={100}
                          className="h-1.5 w-full overflow-hidden rounded-full bg-inset"
                        >
                          <div
                            className={cn(
                              'h-full rounded-full transition-all',
                              stage.status === 'failed'
                                ? 'bg-rose-500'
                                : stage.status === 'completed_with_warnings' || stage.status === 'unavailable'
                                  ? 'bg-amber-500'
                                  : stage.status === 'completed'
                                    ? 'bg-emerald-500'
                                    : 'bg-cyber',
                            )}
                            style={{ width: `${stage.progressPercent}%` }}
                          />
                        </div>

                        <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-ink-secondary">
                          <span>{stage.message}</span>
                          <span className="font-mono tabular-nums text-ink-muted">
                            {stage.candidateEntries !== null ? `${stage.candidateEntries} entries` : 'No entries'}
                            {stage.durationSec !== null ? ` · ${stage.durationSec}s` : ''}
                          </span>
                        </div>
                      </div>
                    );
                  })}
                </div>
              </CardContent>
            </Card>
          </div>
        </div>
      )}
    </div>
  );
}
