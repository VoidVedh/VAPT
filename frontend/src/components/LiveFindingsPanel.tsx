import { RemediationPanel } from '@/components/RemediationPanel';
import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  findingApi,
  type FindingDetail,
  type ReviewRequest,
} from '@/services/finding-api';

interface Props {
  engagementId: string;
  jobId: string;
  userId: string;
  canReview: boolean;
}

function message(error: unknown) {
  return error instanceof Error ? error.message : 'Request failed.';
}

function humanize(value: string) {
  return value.replaceAll('_', ' ');
}

function ReviewForm({
  finding,
  onRecorded,
  refresh,
}: {
  finding: FindingDetail;
  onRecorded: (revision: number) => void;
  refresh: () => Promise<void>;
}) {
  const [decision, setDecision] =
    useState<ReviewRequest['decision'] | ''>('');

  const [severity, setSeverity] =
    useState<ReviewRequest['severity']>(null);

  const [note, setNote] = useState('');

  const pendingReview = [
    'pending_review', 'reopened',
  ].includes(finding.reviewStatus);

  const reviewed = [
    'confirmed', 'false_positive',
  ].includes(finding.reviewStatus);

  const permitted = pendingReview
    ? ['confirmed', 'false_positive']
    : reviewed
      ? ['reopened']
      : [];

  const valid = (
    decision !== '' &&
    permitted.includes(decision) &&
    note.trim().length >= 10 &&
    note.trim().length <= 4000 &&
    (decision !== 'confirmed' || severity !== null)
  );

  const mutation = useMutation({
    mutationFn: () => {
      if (!valid) {
        throw new Error('Complete the review fields.');
      }

      return findingApi.review(
        finding.engagementId,
        finding.id,
        {
          expectedRevision: finding.reviewRevision,
          decision,
          severity: decision === 'confirmed' ? severity : null,
          note: note.trim(),
        },
      );
    },
    onSuccess: result => onRecorded(result.reviewRevision),
    onSettled: refresh,
  });

  if (!permitted.length) return null;

  return (
    <form
      className="space-y-3 rounded-lg border p-4"
      onSubmit={event => {
        event.preventDefault();

        if (
          valid &&
          !mutation.isPending &&
          window.confirm('Record this finding review?')
        ) mutation.mutate();
      }}
    >
      <h4 className="font-semibold">Pentester review</h4>

      <p className="text-sm">
        Current revision: {finding.reviewRevision}
      </p>

      <label className="block text-sm">
        Decision
        <select
          required
          className="mt-1 block w-full rounded-md border bg-transparent p-2"
          value={decision}
          disabled={mutation.isPending}
          onChange={event => {
            setDecision(
              event.target.value as ReviewRequest['decision'] | '',
            );
            setSeverity(null);
          }}
        >
          <option value="">Select decision</option>
          {permitted.map(value => (
            <option key={value} value={value}>
              {humanize(value)}
            </option>
          ))}
        </select>
      </label>

      {decision === 'confirmed' && (
        <label className="block text-sm">
          Validated severity
          <select
            required
            className="mt-1 block w-full rounded-md border bg-transparent p-2"
            value={severity ?? ''}
            disabled={mutation.isPending}
            onChange={event => setSeverity(
              (event.target.value || null) as ReviewRequest['severity'],
            )}
          >
            <option value="">Select severity</option>
            {['critical', 'high', 'medium', 'low', 'info'].map(value => (
              <option key={value} value={value}>{value}</option>
            ))}
          </select>
        </label>
      )}

      <label className="block text-sm">
        Evidence-based review note
        <textarea
          required
          minLength={10}
          maxLength={4000}
          rows={4}
          disabled={mutation.isPending}
          className="mt-1 block w-full rounded-md border bg-transparent p-2"
          value={note}
          onChange={event => setNote(event.target.value)}
          placeholder="Document your validation and reasoning."
        />
      </label>

      <p className="text-xs text-ink-secondary">
        Do not include passwords, tokens or raw secret values.
        Confirmed findings are assigned by the backend to the
        engagement's designated developer.
      </p>

      <button
        type="submit"
        disabled={!valid || mutation.isPending}
        className="rounded-lg bg-lime-300 px-4 py-2 text-black font-medium disabled:opacity-40"
      >
        {mutation.isPending ? 'Recording...' : 'Record review'}
      </button>

      {mutation.isError && (
        <p role="alert" className="text-sm text-rose-500">
          {message(mutation.error)}
        </p>
      )}
    </form>
  );
}

export function LiveFindingsPanel({
  engagementId,
  jobId,
  userId,
  canReview,
}: Props) {
  const client = useQueryClient();

  const [offset, setOffset] = useState(0);
  const [selected, setSelected] = useState<string | null>(null);
  const [notice, setNotice] = useState('');

  const baseKey = [
    'live-findings', userId, engagementId, jobId,
  ];

  const inventory = useQuery({
    queryKey: [...baseKey, 'list', offset],
    queryFn: () => findingApi.list(engagementId, jobId, offset),
    retry: false,
  });

  const detail = useQuery({
    queryKey: [...baseKey, 'detail', selected],
    enabled: selected !== null,
    retry: false,
    queryFn: async () => {
      if (!selected) throw new Error('No finding selected.');

      const finding = await findingApi.detail(
        engagementId, selected,
      );

      if (finding.jobId !== jobId) {
        throw new Error('Unexpected assessment association.');
      }

      return finding;
    },
  });

  const refresh = () => client.invalidateQueries({
    queryKey: baseKey,
  });

  const data = inventory.data;
  const finding = detail.data;

  return (
    <section className="space-y-4 rounded-xl border p-4">
      <div className="flex items-center justify-between gap-2">
        <h3 className="text-lg font-semibold">Assessment findings</h3>
        <button
          type="button"
          className="rounded-lg border px-3 py-2"
          onClick={() => void refresh()}
        >
          Refresh findings
        </button>
      </div>

      {inventory.isPending && <p>Loading findings...</p>}

      {inventory.isError && (
        <p role="alert" className="text-rose-500">
          {message(inventory.error)}
        </p>
      )}

      {notice && <p role="status" className="text-green-500">{notice}</p>}

      {data && !inventory.isError && (
        <>
          <p className="text-sm">{data.total} visible findings</p>

          {data.total === 0 && (
            <p className="text-sm text-ink-secondary">
              No findings are currently visible to your account.
            </p>
          )}

          {data.items.map(item => (
            <button
              type="button"
              key={item.id}
              aria-pressed={selected === item.id}
              onClick={() => {
                setSelected(item.id);
                setNotice('');
              }}
              className="block w-full rounded-lg border p-3 text-left"
            >
              <div className="flex flex-wrap justify-between gap-2">
                <strong>{item.ruleId}</strong>
                <span className="capitalize">
                  {humanize(item.reviewStatus)}
                </span>
              </div>

              <p className="text-sm break-all">{item.file}</p>

              <p className="text-sm text-ink-secondary">
                {item.scanner} · {item.category}
                {' · Scanner candidate: '}{item.candidateSeverity}
                {' · Validated: '}{item.validatedSeverity ?? 'Not reviewed'}
              </p>
            </button>
          ))}

          <div className="flex gap-3">
            <button
              disabled={offset === 0 || inventory.isFetching}
              onClick={() => {
                setSelected(null);
                setOffset(Math.max(0, offset - 50));
              }}
              className="rounded border px-3 py-1 disabled:opacity-40"
            >
              Previous
            </button>

            <button
              disabled={offset + data.limit >= data.total || inventory.isFetching}
              onClick={() => {
                setSelected(null);
                setOffset(offset + data.limit);
              }}
              className="rounded border px-3 py-1 disabled:opacity-40"
            >
              Next
            </button>
          </div>
        </>
      )}

      {selected && detail.isPending && <p>Loading finding detail...</p>}

      {detail.isError && (
        <p role="alert" className="text-rose-500">
          {message(detail.error)}
        </p>
      )}

      {finding && !detail.isError && !inventory.isError && (
        <article className="rounded-xl border p-4 space-y-3">
          <h3 className="text-lg font-semibold">{finding.ruleId}</h3>

          <dl className="space-y-2 text-sm break-all">
            <div>Scanner: {finding.scanner}</div>
            <div>File: {finding.file}</div>
            <div>
              Source lines: {
                finding.startLine === null
                  ? 'Not applicable'
                  : `${finding.startLine}–${finding.endLine}`
              }
            </div>
            <div>Scanner severity: {finding.scannerSeverity ?? 'Not rated'}</div>
            <div>Validated severity: {finding.validatedSeverity ?? 'Pending'}</div>
            <div>Review status: {humanize(finding.reviewStatus)}</div>
            <div>Coverage: {humanize(finding.coverageStatus)}</div>

            {finding.package && (
              <>
                <div>Package: {finding.package}</div>
                <div>Installed version: {finding.installedVersion}</div>
                <div>Fixed version: {finding.fixedVersion ?? 'Not reported'}</div>
              </>
            )}

            <div>
              Assigned developer: {finding.assignedDeveloperId ?? 'Not assigned'}
            </div>
          </dl>

          <h4 className="font-semibold">Remediation guidance</h4>
          <p className="text-sm whitespace-pre-wrap">{finding.remediation}</p>

          {finding.reviewNote && (
            <>
              <h4 className="font-semibold">Latest review note</h4>
              <p className="text-sm whitespace-pre-wrap">{finding.reviewNote}</p>
            </>
          )}

          <details className="text-sm space-y-2 break-all">
            <summary className="cursor-pointer text-cyber">
              Evidence integrity
            </summary>
            <p>Finding ID: {finding.id}</p>
            <p>Fingerprint: {finding.fingerprint}</p>
            <p>Report: {finding.evidence.file}</p>
            <p>SHA-256: {finding.evidence.sha256}</p>
            <p>Manifest SHA-256: {finding.evidence.manifestSha256}</p>
          </details>


          {finding.reviewStatus === 'confirmed' && (
            <RemediationPanel
              key={`${finding.id}:${finding.reviewRevision}`}
              finding={finding}
              userId={userId}
            />
          )}

          {canReview && (
            <ReviewForm
              key={`${finding.id}:${finding.reviewRevision}`}
              finding={finding}
              refresh={refresh}
              onRecorded={revision => {
                setNotice(`Review revision ${revision} recorded successfully.`);
              }}
            />
          )}
        </article>
      )}
    </section>
  );
}
