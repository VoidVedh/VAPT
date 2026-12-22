import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { AlertTriangle, CheckCircle2, Download, FileBarChart2, XCircle } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge, ModuleBadge } from '@/components/ui/badge';
import { Label, Select } from '@/components/ui/input';
import { PageHeader } from '@/components/shared/PageHeader';
import { EmptyState, ErrorState, GuidanceCallout, LoadingState } from '@/components/shared/StatePanels';
import { vaptApi } from '@/services/api-client';
import { useAppStore } from '@/state/app-store';
import type { ReportArtifact } from '@/types/domain';
import { formatDateTime, triggerTextDownload } from '@/utils/helpers';

export function ReportsPage() {
  const queryClient = useQueryClient();
  const { currentUser } = useAppStore();

  const reportsQ = useQuery({ queryKey: ['reports'], queryFn: () => vaptApi.listReports() });
  const engagementsQ = useQuery({ queryKey: ['engagements'], queryFn: () => vaptApi.listEngagements() });
  const findingsQ = useQuery({ queryKey: ['findings'], queryFn: () => vaptApi.listFindings() });
  const coverageQ = useQuery({ queryKey: ['wstgCoverage'], queryFn: () => vaptApi.listWstgCoverage() });

  const [engagementId, setEngagementId] = useState('ENG-WEB-01');
  const [audience, setAudience] = useState<ReportArtifact['audience']>('executive');
  const [includeAppendix, setIncludeAppendix] = useState(false);
  const [genError, setGenError] = useState<string | null>(null);

  const generateMutation = useMutation({
    mutationFn: () =>
      vaptApi.generateReport(
        { engagementId, audience, includeCandidatesAppendix: includeAppendix },
        currentUser.name,
        currentUser.role,
      ),
    onSuccess: () => {
      setGenError(null);
      queryClient.invalidateQueries({ queryKey: ['reports'] });
      queryClient.invalidateQueries({ queryKey: ['auditLogs'] });
    },
    onError: (err) => {
      setGenError(err instanceof Error ? err.message : 'Report generation failed.');
    },
  });

  const exportMarkdownReport = (report: ReportArtifact) => {
    const related = (findingsQ.data?.data ?? []).filter(
      (f) => f.engagementId === report.engagementId && f.isValidated,
    );
    const lines = [
      `# ${report.title}`,
      '',
      '> **SYNTHETIC DEMONSTRATION REPORT** — Generated from mock frontend demonstration data. Not real assessment evidence.',
      '',
      `- **Report ID:** ${report.id}`,
      `- **Engagement:** ${report.engagementName} (${report.engagementId})`,
      `- **Audience:** ${report.audience}`,
      `- **Version:** ${report.version}`,
      `- **Generated:** ${report.generatedAt} by ${report.generatedBy}`,
      `- **Validated Vulnerabilities Included:** ${report.validatedFindingsIncluded}`,
      `- **Unvalidated Automated Candidates Excluded:** ${report.unvalidatedCandidatesExcluded}`,
      '',
      '## Executive Summary',
      '',
      report.summary,
      '',
      '## Validated Vulnerabilities',
      '',
      ...related.flatMap((f) => [
        `### ${f.id}: ${f.title}`,
        `- **Assessed Severity:** ${f.assessedSeverity ?? 'Unassessed'} (CVSS 4.0: ${f.cvssV4Score ?? 'N/A'})`,
        `- **OWASP / CWE:** ${f.owaspCategory} (${f.cwe})`,
        `- **Status:** ${f.validationStatus}`,
        `- **Root Cause:** ${f.rootCause}`,
        `- **Business Impact:** ${f.businessImpact}`,
        `- **Remediation:** ${f.remediationGuidance}`,
        '',
      ]),
    ];
    triggerTextDownload(
      `${report.id.toLowerCase()}-synthetic-demo.md`,
      lines.join('\n'),
      'text/markdown;charset=utf-8',
    );
  };

  const isLoading = reportsQ.isLoading || engagementsQ.isLoading || coverageQ.isLoading;
  const error = reportsQ.error || engagementsQ.error;
  const reports = reportsQ.data?.data ?? [];
  const engagements = engagementsQ.data?.data ?? [];
  const coverage = coverageQ.data?.data ?? [];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Reports & Coverage Matrices"
        description="Generate executive, technical, developer remediation, and OWASP WSTG/MASVS compliance exports backed strictly by validated vulnerabilities."
      />

      <GuidanceCallout title="Why unvalidated candidates are excluded by default">
        Executive and management reports include only pentester-validated vulnerabilities so leadership receives defensible risk posture rather than noisy raw scanner counts.
      </GuidanceCallout>

      {isLoading && <LoadingState label="Loading reports and WSTG/MASVS coverage..." />}
      {error && (
        <ErrorState
          message={error instanceof Error ? error.message : 'Unable to fetch reports.'}
          onRetry={() => {
            reportsQ.refetch();
            engagementsQ.refetch();
          }}
        />
      )}

      {!isLoading && !error && (
        <>
          {/* Report Generator */}
          <Card>
            <CardHeader>
              <CardTitle>Generate Demonstration Report Artifact</CardTitle>
              <CardDescription>
                Aligned with <code>04-templates/vapt-final-report.md</code>. Unapproved engagements (e.g., ENG-WEB-03) are cleanly blocked by policy.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              {genError && (
                <p role="alert" className="rounded-lg border border-rose-500/45 bg-rose-500/10 px-3 py-2 text-xs text-rose-600 dark:text-rose-300">
                  {genError}
                </p>
              )}
              <div className="grid gap-4 sm:grid-cols-3 items-end">
                <div className="space-y-1.5">
                  <Label htmlFor="rpt-eng">Target Engagement</Label>
                  <Select
                    id="rpt-eng"
                    value={engagementId}
                    onChange={(e) => setEngagementId(e.target.value)}
                  >
                    {engagements.map((e) => (
                      <option key={e.id} value={e.id}>
                        {e.id} — {e.application} ({e.authorizationStatus})
                      </option>
                    ))}
                  </Select>
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="rpt-aud">Report Audience Template</Label>
                  <Select
                    id="rpt-aud"
                    value={audience}
                    onChange={(e) => setAudience(e.target.value as ReportArtifact['audience'])}
                  >
                    <option value="executive">Executive Summary (Management / CISO)</option>
                    <option value="technical">Full Technical VAPT Report</option>
                    <option value="developer_remediation">Developer Remediation Action Pack</option>
                    <option value="compliance_wstg">OWASP WSTG / MASVS Coverage Export</option>
                  </Select>
                </div>
                <Button onClick={() => generateMutation.mutate()} disabled={generateMutation.isPending}>
                  <FileBarChart2 className="h-4 w-4" aria-hidden="true" />
                  {generateMutation.isPending ? 'Generating...' : 'Generate Demo Report'}
                </Button>
              </div>
              <label className="inline-flex items-center gap-2 text-xs text-ink-secondary cursor-pointer">
                <input
                  type="checkbox"
                  checked={includeAppendix}
                  onChange={(e) => setIncludeAppendix(e.target.checked)}
                />
                <span>Include segregated Appendix listing unvalidated automated candidates (off by default)</span>
              </label>
            </CardContent>
          </Card>

          {/* Report Artifacts List */}
          {reports.length === 0 ? (
            <EmptyState
              title="No report artifacts generated"
              description="Generate a synthetic executive or technical report above."
            />
          ) : (
            <div className="grid gap-4 md:grid-cols-2">
              {reports.map((rpt) => (
                <Card key={rpt.id} className={rpt.status === 'generation_failed' ? 'border-rose-500/40' : ''}>
                  <CardContent className="p-5 space-y-3 text-xs">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="font-mono font-semibold text-cyber">{rpt.id}</span>
                      <Badge
                        className={
                          rpt.status === 'ready'
                            ? 'border-emerald-500/45 bg-emerald-500/12 text-emerald-700 dark:text-emerald-300'
                            : rpt.status === 'generation_failed'
                              ? 'border-rose-500/45 bg-rose-500/12 text-rose-700 dark:text-rose-300'
                              : 'border-amber-500/45 bg-amber-500/12 text-amber-800 dark:text-amber-300'
                        }
                      >
                        {rpt.status === 'ready' && <CheckCircle2 className="h-3 w-3" aria-hidden="true" />}
                        {rpt.status === 'generation_failed' && <XCircle className="h-3 w-3" aria-hidden="true" />}
                        {rpt.status === 'draft_pending_validation' && <AlertTriangle className="h-3 w-3" aria-hidden="true" />}
                        {rpt.status.replaceAll('_', ' ')}
                      </Badge>
                    </div>
                    <h2 className="text-sm font-semibold text-ink-primary">{rpt.title}</h2>
                    <p className="text-ink-secondary leading-relaxed">{rpt.summary}</p>
                    {rpt.failureReason && (
                      <p className="rounded-lg border border-rose-500/35 bg-rose-500/8 p-2.5 text-rose-700 dark:text-rose-300">
                        <strong>Generation Failure:</strong> {rpt.failureReason}
                      </p>
                    )}
                    <div className="flex flex-wrap gap-3 font-mono text-[11px] text-ink-muted">
                      <span>Validated: {rpt.validatedFindingsIncluded}</span>
                      <span>Excluded Candidates: {rpt.unvalidatedCandidatesExcluded}</span>
                      <span>{rpt.version}</span>
                    </div>
                    <div className="flex items-center justify-between border-t border-border-subtle pt-3">
                      <span className="font-mono text-[10px] text-ink-muted">
                        {formatDateTime(rpt.generatedAt)} · {rpt.generatedBy}
                      </span>
                      <Button
                        variant="outline"
                        size="sm"
                        disabled={rpt.status === 'generation_failed'}
                        onClick={() => exportMarkdownReport(rpt)}
                      >
                        <Download className="h-3.5 w-3.5" aria-hidden="true" />
                        Export Markdown
                      </Button>
                    </div>
                  </CardContent>
                </Card>
              ))}
            </div>
          )}

          {/* OWASP WSTG & MASVS Coverage Matrix */}
          <Card>
            <CardHeader>
              <CardTitle>OWASP WSTG v4.2 &amp; MASVS Assessment Coverage Matrix</CardTitle>
              <CardDescription>
                Aligned with <code>04-templates/wstg-coverage.md</code> — explicitly reports Partial, Inconclusive, and Not Tested domains.
              </CardDescription>
            </CardHeader>
            <div
              tabIndex={0}
              role="region"
              aria-labelledby="wstg-table-caption"
              className="table-scroll-region"
            >
              <table className="w-full min-w-[760px] border-collapse text-left text-xs">
                <caption id="wstg-table-caption" className="visually-hidden">
                  OWASP WSTG and MASVS verification coverage status
                </caption>
                <thead className="border-y border-border-subtle bg-elevated/80 text-[11px] uppercase tracking-wider text-ink-secondary">
                  <tr>
                    <th scope="col" className="px-4 py-3 font-semibold">Category</th>
                    <th scope="col" className="px-4 py-3 font-semibold">Standard / Module</th>
                    <th scope="col" className="px-4 py-3 font-semibold">Tools</th>
                    <th scope="col" className="px-4 py-3 font-semibold">Status</th>
                    <th scope="col" className="px-4 py-3 font-semibold">Notes &amp; Limitations</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border-subtle">
                  {coverage.map((row) => (
                    <tr key={row.category} className="hover:bg-elevated/40">
                      <th scope="row" className="px-4 py-3 font-semibold text-ink-primary">
                        {row.category}
                      </th>
                      <td className="px-4 py-3">
                        <div className="flex flex-wrap items-center gap-1.5">
                          <span className="font-mono text-[11px] text-ink-secondary">{row.standardRef}</span>
                          <ModuleBadge module={row.module} />
                        </div>
                      </td>
                      <td className="px-4 py-3 text-ink-secondary">{row.tools}</td>
                      <td className="px-4 py-3">
                        <Badge
                          className={
                            row.status === 'Pass'
                              ? 'border-emerald-500/45 bg-emerald-500/12 text-emerald-700 dark:text-emerald-300'
                              : row.status === 'Fail'
                                ? 'border-rose-500/45 bg-rose-500/12 text-rose-700 dark:text-rose-300'
                                : row.status === 'Partial' || row.status === 'Inconclusive'
                                  ? 'border-amber-500/45 bg-amber-500/12 text-amber-800 dark:text-amber-300'
                                  : 'border-dashed border-border-strong bg-inset text-ink-muted'
                          }
                        >
                          {row.status}
                        </Badge>
                      </td>
                      <td className="px-4 py-3 text-ink-secondary">{row.notes}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        </>
      )}
    </div>
  );
}
