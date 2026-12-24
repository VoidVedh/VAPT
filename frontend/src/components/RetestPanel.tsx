import { useState } from 'react';
import { useMutation, useQuery } from '@tanstack/react-query';

import {
  assessmentApi,
  type AssessmentJob,
} from '@/services/assessment-api';

import { type FindingDetail } from '@/services/finding-api';

import {
  retestApi,
  type RetestInventory,
  type RetestInput,
} from '@/services/retest-api';

function RetestForm({
  finding,
  remediationId,
  revision,
  jobs,
  refresh,
  onRecorded,
}: {
  finding: FindingDetail;
  remediationId: string;
  revision: number;
  jobs: AssessmentJob[];
  refresh: () => Promise<void>;
  onRecorded: () => void;
}) {
  const [jobId, setJobId] = useState('');
  const [decision, setDecision] =
    useState<RetestInput['decision'] | ''>('');

  const [note, setNote] = useState('');

  const valid = (
    jobs.some(job => job.id === jobId) &&
    decision !== '' &&
    note.trim().length >= 10 &&
    note.trim().length <= 4000
  );

  const mutation = useMutation({
    mutationFn: () => {
      if (!decision) {
        throw new Error('Select a retest decision.');
      }

      return retestApi.submit(
        finding.engagementId,
        finding.id,
        {
          expectedReviewRevision: finding.reviewRevision,
          remediationId,
          expectedRetestRevision: revision,
          retestJobId: jobId,
          decision,
          note: note.trim(),
        },
      );
    },
    onSuccess: onRecorded,
    onSettled: refresh,
  });

  return (
    <form
      className="space-y-3 rounded-lg border p-4"
      onSubmit={event => {
        event.preventDefault();

        if (
          valid &&
          !mutation.isPending &&
          window.confirm('Record independent retest decision?')
        ) mutation.mutate();
      }}
    >
      <h4 className="font-semibold">Independent retest decision</h4>

      <label className="block text-sm">
        Completed retest assessment

        <select
          required
          value={jobId}
          disabled={mutation.isPending}
          className="mt-1 block w-full rounded border bg-transparent p-2"
          onChange={event => setJobId(event.target.value)}
        >
          <option value="">Select completed retest</option>

          {jobs.map(job => (
            <option value={job.id} key={job.id}>
              {job.id}
            </option>
          ))}
        </select>
      </label>

      <label className="block text-sm">
        Decision

        <select
          required
          value={decision}
          disabled={mutation.isPending}
          className="mt-1 block w-full rounded border bg-transparent p-2"
          onChange={event => setDecision(
            event.target.value as RetestInput['decision'] | '',
          )}
        >
          <option value="">Select decision</option>
          <option value="remediation_verified">Remediation verified</option>
          <option value="still_present">Still present</option>
          <option value="inconclusive">Inconclusive</option>
        </select>
      </label>

      <label className="block text-sm">
        Retest verification note

        <textarea
          required
          minLength={10}
          maxLength={4000}
          rows={4}
          value={note}
          disabled={mutation.isPending}
          className="mt-1 block w-full rounded border bg-transparent p-2"
          onChange={event => setNote(event.target.value)}
        />
      </label>

      <p className="text-xs text-ink-secondary">
        The backend verifies the exact remediation commit,
        independent approval, assessment evidence and supported
        verification method. Partial coverage is not changed.
      </p>

      <button
        type="submit"
        disabled={!valid || mutation.isPending}
        className="rounded-lg bg-lime-300 px-4 py-2 text-black font-semibold disabled:opacity-40"
      >
        {mutation.isPending ? 'Verifying...' : 'Record retest decision'}
      </button>

      {mutation.isError && (
        <p role="alert" className="text-rose-500">
          {mutation.error.message}
        </p>
      )}
    </form>
  );
}

export function RetestPanel({
  finding,
  userId,
  remediationId,
  data,
  canReview,
  refresh,
}: {
  finding: FindingDetail;
  userId: string;
  remediationId: string;
  data: RetestInventory;
  canReview: boolean;
  refresh: () => Promise<void>;
}) {
  const [notice, setNotice] = useState('');

  const compatible =
    data.currentRemediationId === remediationId &&
    data.currentReviewRevision === finding.reviewRevision;

  const canRecord =
    compatible &&
    canReview &&
    data.status !== 'remediation_verified';

  const jobs = useQuery({
    queryKey: [
      'retest-job-options',
      userId,
      finding.engagementId,
    ],
    queryFn: () => assessmentApi.list(finding.engagementId),
    enabled: canRecord,
    retry: false,
  });

  const availableJobs = (jobs.data ?? []).filter(
    job =>
      job.status === 'completed' &&
      job.id !== finding.jobId &&
      job.snapshotId !== finding.snapshotId,
  );

  if (!compatible) {
    return <p role="alert">Retest revision changed. Refresh findings.</p>;
  }

  return (
    <section className="space-y-3 rounded-lg border p-4">
      <h4 className="font-semibold">Independent retest</h4>

      <p className="capitalize">
        Status: {data.status.replaceAll('_', ' ')}
      </p>

      {data.status === 'remediation_verified' && (
        <p className="text-green-500 font-semibold">
          Remediation verified for the declared dependency.
        </p>
      )}

      {notice && (
        <p role="status" className="text-green-500">{notice}</p>
      )}

      {data.items.map(record => (
        <article key={record.id} className="space-y-2 rounded-lg border p-3 text-sm">
          <strong>Retest revision {record.retestRevision}</strong>
          <p>Decision: {record.decision.replaceAll('_', ' ')}</p>
          <p>Verification: {record.verificationMethod.replaceAll('_', ' ')}</p>
          <p>Assessment coverage: {record.proof.retest_coverage}</p>
          <p>Matching candidates: {record.proof.matching_candidate_count}</p>
          <p className="break-all">Retest job: {record.retestJobId}</p>
          <p className="whitespace-pre-wrap">{record.note}</p>
          <details className="break-all">
            <summary className="cursor-pointer text-cyber">
              Verified evidence
            </summary>
            <p>Original manifest: {record.originalManifestSha256}</p>
            <p>Retest manifest: {record.retestManifestSha256}</p>
          </details>
        </article>
      ))}

      {canRecord && jobs.isPending && <p>Loading retest assessments...</p>}

      {canRecord && jobs.isError && (
        <p role="alert" className="text-rose-500">
          {jobs.error.message}
        </p>
      )}

      {canRecord && jobs.isSuccess && availableJobs.length === 0 && (
        <p>No completed assessment of a new snapshot available.</p>
      )}

      {canRecord && jobs.isSuccess && availableJobs.length > 0 && (
        <RetestForm
          key={`${remediationId}:${data.currentRetestRevision}`}
          finding={finding}
          remediationId={remediationId}
          revision={data.currentRetestRevision}
          jobs={availableJobs}
          refresh={refresh}
          onRecorded={() => {
            setNotice('Retest decision recorded successfully.');
          }}
        />
      )}
    </section>
  );
}
