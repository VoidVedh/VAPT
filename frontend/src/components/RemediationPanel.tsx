import { retestApi } from '@/services/retest-api';
import { RetestPanel } from '@/components/RetestPanel';
import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useAppStore } from '@/state/app-store';
import { type FindingDetail } from '@/services/finding-api';
import { remediationApi } from '@/services/remediation-api';

function RemediationForm({
  finding,
  revision,
  onRecorded,
  refresh,
}: {
  finding: FindingDetail;
  revision: number;
  onRecorded: (revision: number) => void;
  refresh: () => Promise<void>;
}) {
  const [commit, setCommit] = useState('');
  const [note, setNote] = useState('');

  const valid =
    /^(?:[a-f0-9]{40}|[a-f0-9]{64})$/.test(commit.trim()) &&
    note.trim().length >= 10 &&
    note.trim().length <= 4000;

  const mutation = useMutation({
    mutationFn: () => remediationApi.submit(
      finding.engagementId,
      finding.id,
      {
        expectedReviewRevision: finding.reviewRevision,
        expectedRemediationRevision: revision,
        proposedGitCommit: commit.trim(),
        note: note.trim(),
      },
    ),
    onSuccess: result => onRecorded(result.remediationRevision),
    onSettled: refresh,
  });

  return (
    <form
      className="rounded-lg border p-4 space-y-3"
      onSubmit={event => {
        event.preventDefault();

        if (
          valid &&
          !mutation.isPending &&
          window.confirm('Submit proposed remediation?')
        ) mutation.mutate();
      }}
    >
      <h4 className="font-semibold">Submit remediation</h4>

      <label className="block text-sm">
        Proposed fix Git commit
        <input
          required
          maxLength={64}
          value={commit}
          disabled={mutation.isPending}
          onChange={event => setCommit(event.target.value)}
          className="mt-1 block w-full rounded-md border bg-transparent p-2"
          placeholder="Full Git commit hash"
        />
      </label>

      <label className="block text-sm">
        Remediation details
        <textarea
          required
          rows={4}
          minLength={10}
          maxLength={4000}
          disabled={mutation.isPending}
          value={note}
          onChange={event => setNote(event.target.value)}
          className="mt-1 block w-full rounded-md border bg-transparent p-2"
          placeholder="Describe the implemented fix and verification performed."
        />
      </label>

      <p className="text-xs text-ink-secondary">
        This submission does not close the vulnerability.
        Independent retesting is required. Do not include secrets.
      </p>

      <button
        type="submit"
        disabled={!valid || mutation.isPending}
        className="rounded-lg bg-lime-300 px-4 py-2 font-medium text-black disabled:opacity-40"
      >
        {mutation.isPending ? 'Submitting...' : 'Submit remediation'}
      </button>

      {mutation.isError && (
        <p role="alert" className="text-rose-500">
          {mutation.error.message}
        </p>
      )}
    </form>
  );
}

export function RemediationPanel({
  finding,
  userId,
}: {
  finding: FindingDetail;
  userId: string;
}) {
  const { authenticatedUser } = useAppStore();
  const client = useQueryClient();
  const [notice, setNotice] = useState('');

  const key = [
    'live-remediations',
    userId,
    finding.engagementId,
    finding.id,
    finding.reviewRevision,
  ];

  const query = useQuery({
    queryKey: key,
    queryFn: () => remediationApi.list(
      finding.engagementId,
      finding.id,
    ),
    retry: false,
  });

  const refresh = () => client.invalidateQueries({ queryKey: key });

  const data = query.data;

  const latest = data?.items[0];

  const retest = useQuery({
    queryKey: [...key, 'retests'],
    enabled: Boolean(latest),
    queryFn: () => retestApi.list(
      finding.engagementId,
      finding.id,
    ),
    retry: false,
  });


  const canSubmit = (
    authenticatedUser?.role === 'developer' &&
    authenticatedUser.id === finding.assignedDeveloperId &&
    finding.reviewStatus === 'confirmed' &&
    data?.currentReviewRevision === finding.reviewRevision &&
    !query.isError &&
    (
      !latest ||
      (
        retest.isSuccess &&
        !retest.isError &&
        retest.data.currentRemediationId === latest.id &&
        retest.data.currentReviewRevision === finding.reviewRevision &&
        retest.data.status !== 'remediation_verified'
      )
    )
  );

  return (
    <section className="space-y-3 border rounded-xl p-4">
      <div className="flex items-center justify-between">
        <h3 className="font-semibold">Remediation</h3>
        <button
          type="button"
          className="rounded border px-3 py-1"
          onClick={() => void refresh()}
        >
          Refresh
        </button>
      </div>

      {query.isPending && <p>Loading remediation records...</p>}

      {query.isError && (
        <p role="alert" className="text-rose-500">
          {query.error.message}
        </p>
      )}

      {notice && <p role="status" className="text-green-500">{notice}</p>}

      {data && !query.isError && (
        <>
          {data.items.length === 0 && (
            <p className="text-sm">No remediation submitted.</p>
          )}

          {data.items.map(record => (
            <article key={record.id} className="rounded-lg border p-3 space-y-2 text-sm">
              <strong>Remediation revision {record.remediationRevision}</strong>
              <p>Submission status: Recorded</p>
              <p className="break-all">Proposed commit: {record.proposedGitCommit}</p>
              <p className="whitespace-pre-wrap">{record.note}</p>
              <p>Submitted: {new Date(record.createdAt).toLocaleString()}</p>
            </article>
          ))}


          {latest && retest.isPending && <p>Loading retest decisions...</p>}

          {retest.isError && (
            <p role="alert" className="text-rose-500">
              {retest.error.message}
            </p>
          )}

          {latest && retest.data && !retest.isError && (
            <RetestPanel
              finding={finding}
              userId={userId}
              remediationId={latest.id}
              data={retest.data}
              canReview={authenticatedUser?.role === 'pentester'}
              refresh={refresh}
            />
          )}

          {canSubmit && (
            <RemediationForm
              key={`${finding.id}:${finding.reviewRevision}:${data.currentRemediationRevision}`}
              finding={finding}
              revision={data.currentRemediationRevision}
              refresh={refresh}
              onRecorded={revision => {
                setNotice(`Remediation revision ${revision} submitted successfully.`);
              }}
            />
          )}
        </>
      )}
    </section>
  );
}
