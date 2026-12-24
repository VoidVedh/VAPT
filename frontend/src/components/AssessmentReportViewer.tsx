import { createPortal } from 'react-dom';
import { Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';

import {
  reportApi,
  type AssessmentReport,
} from '@/services/report-api';

import './assessment-report.css';

function humanize(value: string) {
  return value.replaceAll('_', ' ');
}

function timestamp(value: string | null) {
  return value
    ? new Date(value).toLocaleString('en-IN', {
        timeZone: 'UTC',
        timeZoneName: 'short',
      })
    : 'Not recorded';
}

function ReportDocument({
  report,
}: {
  report: AssessmentReport;
}) {
  const { assessment, summary, endpointInventory } = report;

  const metrics = [
    ['Finding candidates', summary.totalCandidates],
    ['Pending review', summary.pendingReview],
    ['Historically confirmed', summary.confirmedHistorically],
    ['Verified remediations', summary.verifiedRemediations],
    ['Confirmed findings still open', summary.confirmedOpen],
    ['False positives', summary.falsePositive],
  ] as const;

  return (
    <article className="vapt-report-document">
      <header className="vapt-report-header">
        <p className="vapt-report-classification">
          Confidential · Authorized security assessment
        </p>

        <h1>Web Source Security Assessment</h1>
        <h2>{report.engagement.name}</h2>

        <p>Environment: {report.engagement.environment}</p>
        <p>Generated: {timestamp(report.generatedAt)}</p>
        <p>Source-only assessment</p>
      </header>

      <section>
        <h2>Executive summary</h2>

        <div className="vapt-report-metrics">
          {metrics.map(([label, value]) => (
            <div key={label}>
              <span>{label}</span>
              <strong>{value}</strong>
            </div>
          ))}
        </div>

        <p className="vapt-report-coverage">
          Assessment coverage: {humanize(assessment.coverageStatus)}
        </p>

        <p>
          Unreviewed candidates and partial coverage must not
          be interpreted as proof that the application is secure.
        </p>
      </section>

      <section>
        <h2>Assessment identity and authorization</h2>

        <dl className="vapt-report-evidence">
          <dt>Assessment ID</dt>
          <dd>{assessment.id}</dd>

          <dt>Approval ID</dt>
          <dd>{assessment.approvalId}</dd>

          <dt>Historical scope digest</dt>
          <dd>{assessment.scopeDigest}</dd>

          <dt>Source snapshot</dt>
          <dd>{assessment.snapshotId}</dd>

          <dt>Git commit</dt>
          <dd>{assessment.gitCommit}</dd>

          <dt>Archive SHA-256</dt>
          <dd>{assessment.archiveSha256}</dd>

          <dt>Evidence manifest SHA-256</dt>
          <dd>{assessment.evidenceManifestSha256}</dd>

          <dt>Verified artifacts</dt>
          <dd>{assessment.evidenceArtifactCount}</dd>

          <dt>Started</dt>
          <dd>{timestamp(assessment.startedAt)}</dd>

          <dt>Finished</dt>
          <dd>{timestamp(assessment.finishedAt)}</dd>
        </dl>
      </section>

      <section>
        <h2>Scanner execution and coverage</h2>

        <table>
          <thead>
            <tr>
              <th>Scanner</th>
              <th>Status</th>
              <th>Duration</th>
              <th>Exit code</th>
            </tr>
          </thead>

          <tbody>
            {report.scanners.map(scanner => (
              <tr key={scanner.scanner}>
                <td>{scanner.scanner}</td>
                <td>{humanize(scanner.status)}</td>
                <td>{scanner.durationMs} ms</td>
                <td>{scanner.exitCode}</td>
              </tr>
            ))}
          </tbody>
        </table>

        {report.scanners.map(scanner => (
          <div className="vapt-report-technical" key={scanner.scanner}>
            <h3>{scanner.scanner} evidence</h3>

            <dl className="vapt-report-evidence">
              {Object.entries(scanner.metrics).map(([key, value]) => (
                <div className="vapt-report-pair" key={key}>
                  <dt>{humanize(key)}</dt>
                  <dd>{value === null ? 'Not reported' : String(value)}</dd>
                </div>
              ))}

              <dt>Report SHA-256</dt>
              <dd>{scanner.reportSha256}</dd>
            </dl>
          </div>
        ))}
      </section>

      <section>
        <h2>Discovered endpoints</h2>

        <p>
          Static source discovery only. Runtime reachability
          and authorization behavior were not tested.
        </p>

        <dl className="vapt-report-evidence">
          <dt>Coverage</dt>
          <dd>{humanize(endpointInventory.coverageStatus)}</dd>
          <dt>Normalized endpoints</dt>
          <dd>{endpointInventory.total}</dd>
          <dt>Reported endpoints</dt>
          <dd>{endpointInventory.reportedEndpointCount}</dd>
          <dt>Omitted endpoints</dt>
          <dd>{endpointInventory.omittedEndpointCount}</dd>
          <dt>Duplicates</dt>
          <dd>{endpointInventory.duplicateEndpointCount}</dd>
          <dt>Unmapped endpoints</dt>
          <dd>{endpointInventory.unmappedEndpointCount}</dd>
          <dt>Rejected source references</dt>
          <dd>{endpointInventory.rejectedSourceReferenceCount}</dd>
          <dt>Analysis errors</dt>
          <dd>{endpointInventory.analysisErrorCount}</dd>
        </dl>

        {endpointInventory.items.length > 0 ? (
          <table>
            <thead>
              <tr>
                <th>Method</th>
                <th>Route</th>
                <th>Protocol</th>
                <th>Source files</th>
              </tr>
            </thead>
            <tbody>
              {endpointInventory.items.map(endpoint => (
                <tr key={endpoint.fingerprint}>
                  <td>{endpoint.method}</td>
                  <td>{endpoint.route}</td>
                  <td>{endpoint.protocol}</td>
                  <td>{endpoint.sourceFiles.join(', ')}</td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : (
          <p>No normalized static endpoints reported.</p>
        )}
      </section>

      <section>
        <h2>Finding inventory and remediation</h2>

        {report.findings.length === 0 && (
          <p>No finding candidates were reported for this assessment.</p>
        )}

        {report.findings.map(finding => (
          <article className="vapt-report-finding" key={finding.id}>
            <h3>{finding.ruleId}</h3>

            <dl className="vapt-report-evidence">
              <dt>Finding ID</dt>
              <dd>{finding.id}</dd>

              <dt>Scanner and category</dt>
              <dd>{finding.scanner} · {finding.category}</dd>

              <dt>Source file</dt>
              <dd>{finding.file}</dd>

              <dt>Source lines</dt>
              <dd>
                {finding.startLine === null
                  ? 'Not applicable'
                  : `${finding.startLine}–${finding.endLine}`}
              </dd>

              <dt>Scanner severity</dt>
              <dd>{finding.scannerSeverity ?? 'Not rated'}</dd>

              <dt>Validated severity</dt>
              <dd>{finding.validatedSeverity ?? 'Not reviewed'}</dd>

              <dt>Review status</dt>
              <dd>{humanize(finding.reviewStatus)}</dd>

              {finding.reviewStatus === 'confirmed' && (
                <div className="vapt-report-pair">
                  <dt>Remediation status</dt>
                  <dd>{humanize(finding.remediationStatus)}</dd>
                </div>
              )}

              {finding.package && (
                <>
                  <dt>Package</dt>
                  <dd>{finding.package}</dd>

                  <dt>Installed version</dt>
                  <dd>{finding.installedVersion}</dd>

                  <dt>Scanner-reported fixed version</dt>
                  <dd>{finding.fixedVersion ?? 'Not reported'}</dd>
                </>
              )}

              <dt>Evidence SHA-256</dt>
              <dd>{finding.evidence.sha256}</dd>
            </dl>

            <h4>Remediation guidance</h4>
            <p>{finding.remediation}</p>

            {finding.reviewNote && (
              <>
                <h4>Pentester review</h4>
                <p>{finding.reviewNote}</p>
              </>
            )}

            {finding.remediationSubmission && (
              <>
                <h4>Developer remediation</h4>
                <p>{finding.remediationSubmission.note}</p>
                <p className="vapt-report-break">
                  Proposed commit: {finding.remediationSubmission.proposedGitCommit}
                </p>
              </>
            )}

            {finding.retest && (
              <div className="vapt-report-retest">
                <h4>Independent retest decision</h4>
                <p>{humanize(finding.retest.decision)}</p>
                <p>
                  Verification method: {humanize(
                    finding.retest.verificationMethod,
                  )}
                </p>
                <p>
                  Retest coverage: {finding.retest.proof.retest_coverage}
                </p>
                <p>{finding.retest.note}</p>
                <p className="vapt-report-break">
                  Retest job: {finding.retest.retestJobId}
                </p>
                <p className="vapt-report-break">
                  Retest manifest: {finding.retest.retestManifestSha256}
                </p>
              </div>
            )}
          </article>
        ))}
      </section>

      <section>
        <h2>Assessment limitations</h2>

        <ul>
          {report.limitations.map(item => (
            <li key={item}>{item}</li>
          ))}
        </ul>
      </section>

      <footer className="vapt-report-footer">
        VAPT Platform · Evidence-backed source security reporting
      </footer>
    </article>
  );
}

export function AssessmentReportViewer({
  engagementId,
  jobId,
  userId,
}: {
  engagementId: string;
  jobId: string;
  userId: string;
}) {
  const query = useQuery({
    queryKey: ['assessment-report', userId, engagementId, jobId],
    queryFn: () => reportApi.get(engagementId, jobId),
    retry: false,
  });

  const report = query.isError ? undefined : query.data;

  return (
    <section className="space-y-4 p-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Link
          to={`/assessments/live?engagement=${engagementId}`}
          className="text-cyber"
        >
          Back to assessment jobs
        </Link>

        <button
          type="button"
          disabled={!report || query.isFetching}
          onClick={() => window.print()}
          className="rounded-lg bg-lime-300 px-4 py-2 text-black font-medium disabled:opacity-40"
        >
          Print / Save as PDF
        </button>
      </div>

      {query.isPending && <p>Verifying assessment report...</p>}

      {query.isError && (
        <p role="alert" className="text-rose-500">
          {query.error.message}
        </p>
      )}

      {report && (
        <>
          <ReportDocument report={report} />

          {createPortal(
            <div id="vapt-print-root" aria-hidden="true">
              <ReportDocument report={report} />
            </div>,
            document.body,
          )}
        </>
      )}
    </section>
  );
}
