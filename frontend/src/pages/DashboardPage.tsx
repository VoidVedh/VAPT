import { Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import {
  Activity,
  AlertTriangle,
  ArrowRight,
  Bot,
  CheckSquare,
  Globe,
  Lock,
  Plus,
  ShieldAlert,
  ShieldCheck,
  Smartphone,
} from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import {
  Badge,
  LifecycleStatusBadge,
  ModuleBadge,
  SeverityBadge,
  ValidationClassBadge,
} from '@/components/ui/badge';
import { PageHeader } from '@/components/shared/PageHeader';
import {
  EmptyState,
  ErrorState,
  GuidanceCallout,
  LoadingState,
  PartialCoverageBanner,
} from '@/components/shared/StatePanels';
import { SEVERITY_TREND_SERIES } from '@/data/demo-dataset';
import { vaptApi } from '@/services/api-client';
import { useAppStore } from '@/state/app-store';
import { formatDateTime } from '@/utils/helpers';

export function DashboardPage() {
  const { currentUser, workflowMode } = useAppStore();

  const engagementsQ = useQuery({
    queryKey: ['engagements'],
    queryFn: () => vaptApi.listEngagements(),
  });
  const findingsQ = useQuery({
    queryKey: ['findings'],
    queryFn: () => vaptApi.listFindings(),
  });
  const runsQ = useQuery({
    queryKey: ['runs'],
    queryFn: () => vaptApi.listRuns(),
  });
  const approvalsQ = useQuery({
    queryKey: ['approvals'],
    queryFn: () => vaptApi.listApprovals(),
  });

  const isLoading =
    engagementsQ.isLoading || findingsQ.isLoading || runsQ.isLoading || approvalsQ.isLoading;
  const error = engagementsQ.error || findingsQ.error || runsQ.error || approvalsQ.error;

  const engagements = engagementsQ.data?.data ?? [];
  const findings = findingsQ.data?.data ?? [];
  const runs = runsQ.data?.data ?? [];
  const approvals = approvalsQ.data?.data ?? [];

  const validatedFindings = findings.filter((f) => f.isValidated);
  const openValidated = validatedFindings.filter(
    (f) => f.validationStatus !== 'verified_fixed' && f.validationStatus !== 'risk_accepted',
  );
  const candidateFindings = findings.filter(
    (f) => !f.isValidated && f.validationStatus !== 'false_positive',
  );
  const pendingApprovals = approvals.filter((a) => a.status === 'pending');
  const readyForRetest = findings.filter((f) => f.validationStatus === 'ready_for_retest');

  const severityCounts = [
    {
      label: 'Critical',
      validated: openValidated.filter((f) => f.assessedSeverity === 'critical').length,
      candidates: candidateFindings.filter((f) => f.scannerSeverity === 'critical').length,
      color: '#f43f5e',
    },
    {
      label: 'High',
      validated: openValidated.filter((f) => f.assessedSeverity === 'high').length,
      candidates: candidateFindings.filter((f) => f.scannerSeverity === 'high').length,
      color: '#fb923c',
    },
    {
      label: 'Medium',
      validated: openValidated.filter((f) => f.assessedSeverity === 'medium').length,
      candidates: candidateFindings.filter((f) => f.scannerSeverity === 'medium').length,
      color: '#fbbf24',
    },
    {
      label: 'Low',
      validated: openValidated.filter((f) => f.assessedSeverity === 'low').length,
      candidates: candidateFindings.filter((f) => f.scannerSeverity === 'low').length,
      color: '#38bdf8',
    },
  ];

  const roleNextAction: Record<typeof currentUser.role, { title: string; detail: string; to: string; cta: string }> = {
    pentester: {
      title: 'Pentester Priority Queue',
      detail: `${candidateFindings.length} automated candidate findings require manual verification, and ${readyForRetest.length} developer patches are ready for retest.`,
      to: '/review',
      cta: 'Open Pentester Review',
    },
    developer: {
      title: 'Developer Remediation Focus',
      detail: `${openValidated.length} validated vulnerabilities have backend-verified code references and remediation guidance ready for patching.`,
      to: '/remediation',
      cta: 'Open Remediation Queue',
    },
    approver: {
      title: 'Governance Authorization Queue',
      detail: `${pendingApprovals.length} scope or dynamic lab authorization requests await written approval before assessments can run.`,
      to: '/approvals',
      cta: 'Review Approvals',
    },
    management: {
      title: 'Executive Risk Posture',
      detail: `${openValidated.filter((f) => f.assessedSeverity === 'critical' || f.assessedSeverity === 'high').length} open Critical/High validated vulnerabilities across Web & Android portfolios.`,
      to: '/reports',
      cta: 'View Executive Reports',
    },
    administrator: {
      title: 'Platform Toolchain & Policy Health',
      detail: 'Monitor SHA-256 toolchain baselines, isolated container health, RBAC assignments, and evidence hygiene logs.',
      to: '/tools',
      cta: 'Inspect Toolchain',
    },
  };

  const spotlight = roleNextAction[currentUser.role];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Unified Security Operations Dashboard"
        description="End-to-end Web VAPT and Android VAPT command center separating automated scanner triage from pentester-validated risk."
        badge={
          <Badge className="border-cyan-500/40 bg-cyan-500/12 text-cyan-800 dark:text-cyan-300">
            {workflowMode === 'beginner' ? 'Guided Workflow' : 'Pro Telemetry'}
          </Badge>
        }
        actions={
          <>
            <Link to="/engagements/new">
              <Button variant="outline" size="sm">
                <Plus className="h-4 w-4" aria-hidden="true" />
                New Engagement
              </Button>
            </Link>
            <Link to="/assessments/new">
              <Button size="sm">
                Launch Assessment
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Button>
            </Link>
          </>
        }
      />

      <GuidanceCallout title="How to read this dashboard">
        Automated scanners produce <strong>Candidate Findings</strong> (dashed amber badges) that may include false positives. Only issues manually confirmed by a pentester become <strong>Validated Vulnerabilities</strong> (solid emerald/severity badges) and enter developer SLAs and executive reports.
      </GuidanceCallout>

      {isLoading && <LoadingState label="Fetching unified VAPT telemetry from mock FastAPI service..." />}

      {error && (
        <ErrorState
          message={error instanceof Error ? error.message : 'Unexpected API transport error.'}
          onRetry={() => {
            engagementsQ.refetch();
            findingsQ.refetch();
            runsQ.refetch();
            approvalsQ.refetch();
          }}
        />
      )}

      {!isLoading && !error && engagements.length === 0 && findings.length === 0 && (
        <EmptyState
          title="No synthetic engagements or findings loaded"
          description="Empty dataset simulation is active (or no assessments have been created yet). Disable 'Simulate Empty Dataset' in the top State Simulator or create your first authorized engagement."
          action={
            <Link to="/engagements/new">
              <Button>Create First Engagement</Button>
            </Link>
          }
        />
      )}

      {!isLoading && !error && (engagements.length > 0 || findings.length > 0) && (
        <>
          {/* Role Spotlight + Honest Partial/Failed Run Alert */}
          <div className="grid gap-4 lg:grid-cols-3">
            <Card className="lg:col-span-2 cyber-grid-bg border-cyber/30">
              <CardContent className="flex flex-col justify-between gap-4 p-5 sm:flex-row sm:items-center">
                <div className="space-y-1">
                  <p className="font-mono text-[11px] uppercase tracking-wider text-cyber">
                    Active Persona Spotlight · {currentUser.name} ({currentUser.role})
                  </p>
                  <h2 className="text-base font-semibold text-ink-primary">{spotlight.title}</h2>
                  <p className="text-xs leading-relaxed text-ink-secondary">{spotlight.detail}</p>
                </div>
                <Link to={spotlight.to} className="shrink-0">
                  <Button size="sm">
                    {spotlight.cta}
                    <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                  </Button>
                </Link>
              </CardContent>
            </Card>

            <Card className="border-amber-500/35 bg-amber-500/6">
              <CardContent className="flex h-full flex-col justify-between gap-2 p-5">
                <div className="flex items-center gap-2 text-xs font-semibold text-amber-900 dark:text-amber-300">
                  <AlertTriangle className="h-4 w-4 shrink-0" aria-hidden="true" />
                  <span>Coverage &amp; Worker Advisories</span>
                </div>
                <p className="text-xs leading-relaxed text-ink-secondary">
                  1 Android run has <strong>Partial Coverage</strong> (dynamic emulator offline) and 1 Web DAST rerun <strong>Failed</strong> its isolated Colima network check.
                </p>
                <Link
                  to="/assessments/live"
                  className="inline-flex items-center gap-1 text-xs font-semibold text-cyber hover:underline"
                >
                  Inspect run diagnostics
                  <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                </Link>
              </CardContent>
            </Card>
          </div>

          {/* 4 Primary KPI Cards (Strictly Separating Validated vs Candidate Counts) */}
          <section aria-label="Key security posture metrics" className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <Card>
              <CardContent className="p-5 space-y-2">
                <div className="flex items-center justify-between text-xs text-ink-secondary">
                  <span>Open Validated Vulnerabilities</span>
                  <ShieldAlert className="h-4 w-4 text-rose-500" aria-hidden="true" />
                </div>
                <div className="flex items-baseline gap-2">
                  <span className="font-mono text-3xl font-bold tabular-nums text-ink-primary">
                    {openValidated.length}
                  </span>
                  <span className="text-xs text-rose-600 dark:text-rose-400 font-medium">
                    {openValidated.filter((f) => f.assessedSeverity === 'critical').length} Critical
                  </span>
                </div>
                <p className="text-[11px] text-ink-muted">
                  Pentester-confirmed risk only · {validatedFindings.filter((f) => f.validationStatus === 'verified_fixed').length} verified fixed
                </p>
              </CardContent>
            </Card>

            <Card className="border-dashed border-amber-500/45">
              <CardContent className="p-5 space-y-2">
                <div className="flex items-center justify-between text-xs text-ink-secondary">
                  <span>Unverified Automated Candidates</span>
                  <Bot className="h-4 w-4 text-amber-500" aria-hidden="true" />
                </div>
                <div className="flex items-baseline gap-2">
                  <span className="font-mono text-3xl font-bold tabular-nums text-ink-primary">
                    {candidateFindings.length}
                  </span>
                  <span className="text-xs text-amber-700 dark:text-amber-300 font-medium">
                    Awaiting triage
                  </span>
                </div>
                <p className="text-[11px] text-ink-muted">
                  Raw Noir / Opengrep / Trivy / MobSF output — excluded from final risk score
                </p>
              </CardContent>
            </Card>

            <Card>
              <CardContent className="p-5 space-y-2">
                <div className="flex items-center justify-between text-xs text-ink-secondary">
                  <span>Authorized Engagements</span>
                  <ShieldCheck className="h-4 w-4 text-emerald-500" aria-hidden="true" />
                </div>
                <div className="flex items-baseline gap-2">
                  <span className="font-mono text-3xl font-bold tabular-nums text-ink-primary">
                    {engagements.filter((e) => e.authorizationStatus === 'approved').length}
                  </span>
                  <span className="text-xs text-ink-secondary">
                    / {engagements.length} total
                  </span>
                </div>
                <p className="text-[11px] text-ink-muted">
                  {pendingApprovals.length} approval request(s) pending written sign-off
                </p>
              </CardContent>
            </Card>

            <Card>
              <CardContent className="p-5 space-y-2">
                <div className="flex items-center justify-between text-xs text-ink-secondary">
                  <span>Retest &amp; Verification Queue</span>
                  <CheckSquare className="h-4 w-4 text-cyber" aria-hidden="true" />
                </div>
                <div className="flex items-baseline gap-2">
                  <span className="font-mono text-3xl font-bold tabular-nums text-ink-primary">
                    {readyForRetest.length}
                  </span>
                  <span className="text-xs text-cyber font-medium">Ready for retest</span>
                </div>
                <p className="text-[11px] text-ink-muted">
                  {runs.filter((r) => r.status === 'running').length} live demo run · {runs.filter((r) => r.status === 'failed').length} failed safety check
                </p>
              </CardContent>
            </Card>
          </section>

          {/* Assessment Modules Strip (Web Active, Android Active, Network Disabled) */}
          <section aria-label="Assessment modules status" className="grid gap-4 md:grid-cols-3">
            <Card className="hover:border-cyan-500/45 transition-colors">
              <CardContent className="p-5 flex flex-col justify-between gap-3 h-full">
                <div className="flex items-start justify-between gap-2">
                  <div className="flex items-center gap-2.5">
                    <div className="rounded-lg bg-cyan-500/12 p-2 text-cyan-600 dark:text-cyan-300">
                      <Globe className="h-5 w-5" aria-hidden="true" />
                    </div>
                    <div>
                      <h2 className="text-sm font-semibold text-ink-primary">Web VAPT Module</h2>
                      <p className="text-[11px] text-ink-muted">PHP · React · MERN · REST API</p>
                    </div>
                  </div>
                  <Badge className="border-emerald-500/40 bg-emerald-500/12 text-emerald-700 dark:text-emerald-300">
                    Active
                  </Badge>
                </div>
                <p className="text-xs text-ink-secondary">
                  OWASP Noir discovery, Opengrep SAST, Trivy SCA, redacted Gitleaks, isolated ZAP container baseline, and Bruno verification.
                </p>
                <Link to="/assessments/web/new" className="text-xs font-semibold text-cyber hover:underline inline-flex items-center gap-1">
                  Configure Web Assessment <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                </Link>
              </CardContent>
            </Card>

            <Card className="hover:border-indigo-500/45 transition-colors">
              <CardContent className="p-5 flex flex-col justify-between gap-3 h-full">
                <div className="flex items-start justify-between gap-2">
                  <div className="flex items-center gap-2.5">
                    <div className="rounded-lg bg-indigo-500/12 p-2 text-indigo-600 dark:text-indigo-300">
                      <Smartphone className="h-5 w-5" aria-hidden="true" />
                    </div>
                    <div>
                      <h2 className="text-sm font-semibold text-ink-primary">Android VAPT Module</h2>
                      <p className="text-[11px] text-ink-muted">APK · AAB · Kotlin · OWASP MASVS</p>
                    </div>
                  </div>
                  <Badge className="border-emerald-500/40 bg-emerald-500/12 text-emerald-700 dark:text-emerald-300">
                    Active
                  </Badge>
                </div>
                <p className="text-xs text-ink-secondary">
                  Manifest component inspection, JADX source mapping, MobSF static analysis, and MASVS storage/platform checks.
                </p>
                <Link to="/assessments/android/new" className="text-xs font-semibold text-cyber hover:underline inline-flex items-center gap-1">
                  Configure Android Assessment <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                </Link>
              </CardContent>
            </Card>

            <Card className="border-dashed opacity-75 bg-inset/60">
              <CardContent className="p-5 flex flex-col justify-between gap-3 h-full">
                <div className="flex items-start justify-between gap-2">
                  <div className="flex items-center gap-2.5">
                    <div className="rounded-lg bg-elevated p-2 text-ink-muted">
                      <Lock className="h-5 w-5" aria-hidden="true" />
                    </div>
                    <div>
                      <h2 className="text-sm font-semibold text-ink-secondary">Network VAPT Module</h2>
                      <p className="text-[11px] text-ink-muted">Perimeter · Infrastructure · Host</p>
                    </div>
                  </div>
                  <Badge className="border-dashed border-border-strong bg-elevated text-ink-muted">
                    Disabled (Future)
                  </Badge>
                </div>
                <p className="text-xs text-ink-muted">
                  Intentionally locked in this platform release. Scope validation and isolated network orchestration are planned for a future phase.
                </p>
                <span className="text-xs text-ink-muted">Unavailable for launch</span>
              </CardContent>
            </Card>
          </section>

          {/* Charts Row: Candidate vs Validated Trend + Severity Comparison */}
          <div className="grid gap-6 xl:grid-cols-5">
            <Card className="xl:col-span-3">
              <CardHeader>
                <CardTitle>Candidate Triage vs. Validated Risk &amp; Remediation Velocity</CardTitle>
                <CardDescription>
                  Synthetic weekly trend showing raw automated candidates filtered into pentester-validated vulnerabilities and verified fixes.
                </CardDescription>
              </CardHeader>
              <CardContent>
                <div className="h-64 w-full" role="img" aria-label="Weekly trend chart of automated candidates, validated vulnerabilities, and verified fixes">
                  <ResponsiveContainer width="100%" height="100%">
                    <AreaChart data={SEVERITY_TREND_SERIES} margin={{ top: 8, right: 12, left: -16, bottom: 0 }}>
                      <defs>
                        <linearGradient id="gradCand" x1="0" y1="0" x2="0" y2="1">
                          <stop offset="5%" stopColor="#f59e0b" stopOpacity={0.3} />
                          <stop offset="95%" stopColor="#f59e0b" stopOpacity={0.02} />
                        </linearGradient>
                        <linearGradient id="gradVal" x1="0" y1="0" x2="0" y2="1">
                          <stop offset="5%" stopColor="#f43f5e" stopOpacity={0.35} />
                          <stop offset="95%" stopColor="#f43f5e" stopOpacity={0.02} />
                        </linearGradient>
                        <linearGradient id="gradFix" x1="0" y1="0" x2="0" y2="1">
                          <stop offset="5%" stopColor="#22d3ee" stopOpacity={0.35} />
                          <stop offset="95%" stopColor="#22d3ee" stopOpacity={0.02} />
                        </linearGradient>
                      </defs>
                      <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.16)" />
                      <XAxis dataKey="period" tick={{ fontSize: 11, fill: '#94a3b8' }} />
                      <YAxis tick={{ fontSize: 11, fill: '#94a3b8' }} />
                      <Tooltip
                        contentStyle={{
                          backgroundColor: 'var(--surface-card)',
                          borderColor: 'var(--border-strong)',
                          borderRadius: '0.75rem',
                          fontSize: '12px',
                        }}
                      />
                      <Area type="monotone" dataKey="candidates" name="Automated Candidates" stroke="#f59e0b" strokeDasharray="4 3" fill="url(#gradCand)" />
                      <Area type="monotone" dataKey="validated" name="Validated Vulnerabilities" stroke="#f43f5e" strokeWidth={2} fill="url(#gradVal)" />
                      <Area type="monotone" dataKey="fixed" name="Verified Fixed" stroke="#22d3ee" strokeWidth={2} fill="url(#gradFix)" />
                    </AreaChart>
                  </ResponsiveContainer>
                </div>
                <p className="mt-2 text-[11px] text-ink-muted">
                  Latest week (W51): 15 automated candidates triaged, 6 validated vulnerabilities, 9 verified fixed (synthetic demonstration series).
                </p>
              </CardContent>
            </Card>

            <Card className="xl:col-span-2">
              <CardHeader>
                <CardTitle>Open Validated Severity Breakdown</CardTitle>
                <CardDescription>
                  Assessed severity distribution of confirmed open vulnerabilities (excludes unverified candidates).
                </CardDescription>
              </CardHeader>
              <CardContent>
                <div className="h-64 w-full" role="img" aria-label="Bar chart of open validated vulnerabilities by severity">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={severityCounts} margin={{ top: 8, right: 12, left: -18, bottom: 0 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.16)" />
                      <XAxis dataKey="label" tick={{ fontSize: 11, fill: '#94a3b8' }} />
                      <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: '#94a3b8' }} />
                      <Tooltip
                        contentStyle={{
                          backgroundColor: 'var(--surface-card)',
                          borderColor: 'var(--border-strong)',
                          borderRadius: '0.75rem',
                          fontSize: '12px',
                        }}
                      />
                      <Bar dataKey="validated" name="Open Validated" radius={[6, 6, 0, 0]}>
                        {severityCounts.map((entry) => (
                          <Cell key={entry.label} fill={entry.color} />
                        ))}
                      </Bar>
                    </BarChart>
                  </ResponsiveContainer>
                </div>
                <div className="mt-2 flex flex-wrap gap-3 text-[11px] text-ink-secondary">
                  {severityCounts.map((s) => (
                    <span key={s.label} className="font-mono tabular-nums">
                      {s.label}: <strong>{s.validated}</strong>
                    </span>
                  ))}
                </div>
              </CardContent>
            </Card>
          </div>

          {/* Bottom Split: Recent Runs + Priority Findings */}
          <div className="grid gap-6 xl:grid-cols-2">
            <Card>
              <CardHeader className="flex-row items-center justify-between">
                <div>
                  <CardTitle>Recent Assessment Runs</CardTitle>
                  <CardDescription>Includes active, partial-coverage, and failed guardrail states honestly.</CardDescription>
                </div>
                <Link to="/assessments/live" className="text-xs font-medium text-cyber hover:underline">
                  View all runs
                </Link>
              </CardHeader>
              <CardContent className="space-y-3">
                {runs.slice(0, 3).map((run) => (
                  <Link
                    key={run.id}
                    to={`/assessments/${run.id}`}
                    className="block rounded-xl border border-border-subtle bg-elevated/50 p-3.5 transition-colors hover:border-border-strong"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <Activity className="h-4 w-4 text-cyber" aria-hidden="true" />
                        <span className="font-mono text-xs font-semibold text-ink-primary">{run.id}</span>
                        <ModuleBadge module={run.module} />
                      </div>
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
                    </div>
                    <p className="mt-1.5 text-xs font-medium text-ink-primary">{run.engagementName}</p>
                    <p className="mt-1 text-[11px] leading-relaxed text-ink-secondary">{run.coverageSummary}</p>
                    <p className="mt-1.5 font-mono text-[10px] text-ink-muted">
                      Started {formatDateTime(run.startedAt)} · Triggered by {run.triggeredBy}
                    </p>
                  </Link>
                ))}
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="flex-row items-center justify-between">
                <div>
                  <CardTitle>Priority Findings &amp; Triage Feed</CardTitle>
                  <CardDescription>Click any entry to inspect verified references, root cause, and lifecycle.</CardDescription>
                </div>
                <Link to="/vulnerabilities" className="text-xs font-medium text-cyber hover:underline">
                  Full inventory
                </Link>
              </CardHeader>
              <CardContent className="space-y-3">
                {findings.slice(0, 4).map((f) => (
                  <Link
                    key={f.id}
                    to={`/vulnerabilities/${f.id}`}
                    className="block rounded-xl border border-border-subtle bg-elevated/50 p-3.5 transition-colors hover:border-border-strong"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="font-mono text-xs font-semibold text-cyber">{f.id}</span>
                      <div className="flex flex-wrap items-center gap-1.5">
                        <ValidationClassBadge isValidated={f.isValidated} status={f.validationStatus} />
                        <SeverityBadge
                          severity={f.isValidated ? f.assessedSeverity : f.scannerSeverity}
                          prefix={f.isValidated ? 'Assessed' : 'Scanner'}
                        />
                      </div>
                    </div>
                    <p className="mt-1.5 text-xs font-semibold text-ink-primary">{f.title}</p>
                    <div className="mt-2 flex flex-wrap items-center justify-between gap-2 text-[11px] text-ink-secondary">
                      <span className="truncate font-mono">{f.affectedComponent}</span>
                      <LifecycleStatusBadge status={f.validationStatus} />
                    </div>
                  </Link>
                ))}
              </CardContent>
            </Card>
          </div>

          <PartialCoverageBanner
            title="Synthetic Demonstration Telemetry Notice"
            detail="All charts, finding counts, and run diagnostics above are synthetic demonstration records supplied by the mock API client. Connect the FastAPI backend to ingest verified Noir, Opengrep, Trivy, Gitleaks, ZAP, and MobSF outputs."
          />
        </>
      )}
    </div>
  );
}
