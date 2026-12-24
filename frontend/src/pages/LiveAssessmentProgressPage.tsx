import { AssessmentReportViewer } from '@/components/AssessmentReportViewer';
import { LiveFindingsPanel } from '@/components/LiveFindingsPanel';
import { Link, useSearchParams } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { z } from 'zod';
import { useAppStore } from '@/state/app-store';
import { backendRequest } from '@/services/backend-api';
import { engagementSchema } from '@/services/engagement-api';
import { assessmentApi } from '@/services/assessment-api';

const scanners = [
  ['Noir', 'Source endpoint discovery'],
  ['Opengrep', 'Static application security testing'],
  ['Trivy', 'Dependency vulnerability analysis'],
  ['Gitleaks', 'Secret detection'],
];

function formatDate(value: string | null) {
  return value ? new Date(value).toLocaleString() : 'Not recorded';
}

function errorMessage(error: unknown) {
  return error instanceof Error ? error.message : 'Request failed.';
}

export function LiveAssessmentProgressPage() {
  const [params] = useSearchParams();
  const { authenticatedUser } = useAppStore();
  const client = useQueryClient();

  const parsedId = z.string().uuid().safeParse(
    params.get('engagement'),
  );

  const engagementId = parsedId.success ? parsedId.data : '';
  const enabled = Boolean(authenticatedUser && engagementId);

  const scopeKey = [
    'assessment-scope', authenticatedUser?.id, engagementId,
  ];

  const jobsKey = [
    'assessment-jobs', authenticatedUser?.id, engagementId,
  ];

  const scope = useQuery({
    queryKey: scopeKey,
    enabled,
    retry: false,
    queryFn: async () => {
      const response = await backendRequest<unknown>(
        `/engagements/${engagementId}`,
      );

      const entry = engagementSchema.parse(response.data);

      if (entry.id !== engagementId) {
        throw new Error('Unexpected engagement response.');
      }

      return entry;
    },
  });

  const jobs = useQuery({
    queryKey: jobsKey,
    enabled,
    retry: false,
    queryFn: () => assessmentApi.list(engagementId),
    refetchInterval: query =>
      query.state.data?.some(
        job => job.status === 'queued' || job.status === 'running',
      ) ? 2000 : false,
  });

  const engagement = scope.data;
  const snapshotId = engagement?.scopePolicy.sourceSnapshot?.id;

  const isLead = Boolean(
    authenticatedUser?.role === 'pentester' &&
    engagement?.leadPentesterId === authenticatedUser.id,
  );

  const activeJob = jobs.data?.some(
    job => job.status === 'queued' || job.status === 'running',
  );

  const canQueue = Boolean(
    isLead &&
    engagement &&
    engagement.status === 'active' &&
    engagement.environment === 'lab' &&
    engagement.modules.includes('web') &&
    engagement.authorizationStatus === 'approved' &&
    snapshotId &&
    Date.parse(engagement.scopePolicy.authorization.expiresAt) > Date.now() &&
    jobs.isSuccess &&
    !jobs.isError &&
    !scope.isError &&
    !activeJob,
  );

  const refresh = () => {
    void client.invalidateQueries({ queryKey: scopeKey });
    void client.invalidateQueries({ queryKey: jobsKey });
  };

  const submission = useMutation({
    mutationFn: async () => {
      if (!canQueue || !engagement || !snapshotId) {
        throw new Error('Assessment authorization unavailable.');
      }

      return assessmentApi.create(engagementId, {
        snapshotId,
        expectedScopeDigest: engagement.scopeDigest,
        mode: 'web_source',
      });
    },
    onSettled: refresh,
  });

  const cancellation = useMutation({
    mutationFn: (jobId: string) =>
      assessmentApi.cancel(engagementId, jobId),
    onSettled: refresh,
  });

  const reportId = z.string().uuid().safeParse(
    params.get('report'),
  );

  const canReport = Boolean(
    authenticatedUser &&
    ['administrator', 'pentester', 'approver'].includes(
      authenticatedUser.role,
    ),
  );

  if (
    enabled &&
    canReport &&
    authenticatedUser &&
    reportId.success
  ) {
    return (
      <AssessmentReportViewer
        engagementId={engagementId}
        jobId={reportId.data}
        userId={authenticatedUser.id}
      />
    );
  }

  if (!enabled) {
    return (
      <section className="space-y-4 p-6">
        <h1 className="text-2xl font-bold">Assessment jobs</h1>
        <p>Select an engagement first.</p>
        <Link to="/engagements" className="text-cyber">
          Back to engagements
        </Link>
      </section>
    );
  }

  return (
    <section className="space-y-6 p-6">
      <Link to="/engagements" className="text-cyber text-sm">
        Back to engagements
      </Link>

      <h1 className="text-2xl font-bold">Assessment jobs</h1>

      {scope.isPending && <p>Loading engagement...</p>}

      {scope.isError && (
        <p role="alert" className="text-rose-500">
          {errorMessage(scope.error)}
        </p>
      )}

      {engagement && (
        <div className="rounded-xl border p-5 space-y-3">
          <h2 className="font-semibold text-lg">{engagement.name}</h2>
          <p>Authorization: {engagement.authorizationStatus}</p>
          <p>Mode: Web source assessment</p>
          <p className="break-all text-sm">
            Snapshot: {snapshotId || 'Not bound'}
          </p>
          <p className="text-sm break-all">
            Scope digest: {engagement.scopeDigest}
          </p>

          <div className="grid gap-3 md:grid-cols-2">
            {scanners.map(([name, purpose]) => (
              <div key={name} className="rounded-lg border p-3">
                <strong>{name}</strong>
                <p className="text-sm text-ink-secondary">{purpose}</p>
              </div>
            ))}
          </div>

          {isLead && (
            <>
              <button
                type="button"
                disabled={!canQueue || submission.isPending}
                onClick={() => submission.mutate()}
                className="rounded-lg bg-lime-300 text-black px-4 py-2 font-semibold disabled:opacity-40"
              >
                {submission.isPending ? 'Submitting...' : 'Queue assessment'}
              </button>

              <p className="text-sm text-ink-secondary">
                Submission queues the assessment. A verified worker
                must claim it before scanning begins.
              </p>

              {!canQueue && (
                <p className="text-sm text-ink-secondary">
                  An active job, unavailable authorization or
                  missing snapshot prevents submission.
                </p>
              )}
            </>
          )}

          {submission.isSuccess && (
            <div role="status" className="text-sm break-all space-y-1">
              <strong>Assessment queued successfully.</strong>
              <p>Job ID: {submission.data.id}</p>
            </div>
          )}

          {submission.isError && (
            <p role="alert" className="text-rose-500">
              {errorMessage(submission.error)}
            </p>
          )}
        </div>
      )}

      <div className="flex items-center justify-between">
        <h2 className="text-lg font-semibold">Recent assessment jobs</h2>
        <button
          type="button"
          onClick={refresh}
          className="rounded-lg border px-3 py-2"
        >
          Refresh
        </button>
      </div>

      {jobs.isPending && <p>Loading assessment jobs...</p>}

      {jobs.isError && (
        <p role="alert" className="text-rose-500">
          {errorMessage(jobs.error)}
        </p>
      )}

      {jobs.data?.length === 0 && (
        <p>No assessment jobs have been submitted.</p>
      )}

      {jobs.data?.map(job => (
        <article key={job.id} className="rounded-xl border p-4 space-y-2">
          <div className="flex items-center justify-between">
            <strong>Web source assessment</strong>
            <span className="rounded-md border px-3 py-1 capitalize">
              {job.status}
            </span>
          </div>

          <p className="text-sm break-all">Job ID: {job.id}</p>
          <p className="text-sm break-all">Snapshot: {job.snapshotId}</p>
          <p className="text-sm">Created: {formatDate(job.createdAt)}</p>
          <p className="text-sm">Started: {formatDate(job.startedAt)}</p>
          <p className="text-sm">Finished: {formatDate(job.finishedAt)}</p>

          {job.failureCode && (
            <p className="text-rose-500">Failure: {job.failureCode}</p>
          )}


          {job.status === 'completed' && (
            <div className="space-y-4">
              {canReport && (
                <Link
                  to={`/assessments/live?engagement=${engagementId}&report=${job.id}`}
                  className="inline-block rounded-lg border px-4 py-2 mr-2"
                >
                  View assessment report
                </Link>
              )}

              <Link
                to={`/assessments/live?engagement=${engagementId}&job=${job.id}`}
                className="inline-block rounded-lg bg-lime-300 px-4 py-2 text-black font-medium"
              >
                View findings
              </Link>

              {params.get('job') === job.id && authenticatedUser && (
                <LiveFindingsPanel
                  key={`${authenticatedUser.id}:${job.id}`}
                  engagementId={engagementId}
                  jobId={job.id}
                  userId={authenticatedUser.id}
                  canReview={isLead}
                />
              )}
            </div>
          )}

          {isLead && job.status === 'queued' && (
            <button
              type="button"
              disabled={cancellation.isPending}
              onClick={() => {
                if (window.confirm('Cancel this queued assessment?')) {
                  cancellation.mutate(job.id);
                }
              }}
              className="rounded-lg border px-3 py-2 text-rose-500"
            >
              Cancel assessment
            </button>
          )}
        </article>
      ))}

      {cancellation.isError && (
        <p role="alert" className="text-rose-500">
          {errorMessage(cancellation.error)}
        </p>
      )}
    </section>
  );
}

export default LiveAssessmentProgressPage;
