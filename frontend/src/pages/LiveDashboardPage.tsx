import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { useAppStore } from '@/state/app-store';
import { engagementApi } from '@/services/engagement-api';

type Engagements =
  Awaited<ReturnType<typeof engagementApi.list>>['data'];

type LoadState =
  | { status: 'loading' }
  | { status: 'error' }
  | { status: 'ready'; items: Engagements };

const workspaces: Record<string, {
  title: string;
  description: string;
}> = {
  administrator: {
    title: 'Security administration',
    description: 'Monitor authorized engagements and assessment activity.',
  },
  pentester: {
    title: 'Pentester workspace',
    description: 'Manage assessments, review findings and verify remediation.',
  },
  developer: {
    title: 'Developer workspace',
    description: 'Open your assigned engagements to review findings and submit fixes.',
  },
  approver: {
    title: 'Approval workspace',
    description: 'Review authorization requests and assessment results.',
  },
};

const panel = 'rounded-xl border border-slate-500/25 p-5';
const action = 'inline-flex rounded-lg border border-slate-500/30 px-4 py-2 text-sm font-medium hover:bg-slate-500/10';

function Workspace({ role }: { role: string }) {
  const [state, setState] = useState<LoadState>({
    status: 'loading',
  });

  const [refresh, setRefresh] = useState(0);
  const workspace = workspaces[role];

  useEffect(() => {
    let active = true;

    engagementApi.list().then(
      (response) => {
        if (active) {
          setState({
            status: 'ready',
            items: response.data,
          });
        }
      },
      () => {
        if (active) {
          setState({ status: 'error' });
        }
      },
    );

    return () => {
      active = false;
    };
  }, [refresh]);

  return (
    <main className="mx-auto max-w-7xl space-y-6 p-6">
      <header>
        <h1 className="text-2xl font-bold">
          {workspace.title}
        </h1>
        <p className="mt-2 text-sm text-ink-secondary">
          {workspace.description}
        </p>
      </header>

      <div className="flex flex-wrap gap-3">
        {role === 'pentester' && (
          <Link
            to="/engagements/new"
            className={action}
          >
            Create engagement
          </Link>
        )}

        {role !== 'developer' && (
          <Link to="/approvals" className={action}>
            Approval center
          </Link>
        )}

        <Link to="/engagements" className={action}>
          All engagements
        </Link>

        <button
          type="button"
          className={action}
          disabled={state.status === 'loading'}
          onClick={() => {
            setState({ status: 'loading' });
            setRefresh((value) => value + 1);
          }}
        >
          Refresh
        </button>
      </div>

      {state.status === 'loading' && (
        <p role="status">Loading your workspace...</p>
      )}

      {state.status === 'error' && (
        <p role="alert" className="text-rose-500">
          Unable to load engagements. Please try again.
        </p>
      )}

      {state.status === 'ready' && (
        <>
          <section className="grid gap-4 sm:grid-cols-3">
            <div className={panel}>
              <p className="text-sm text-ink-secondary">
                Accessible engagements
              </p>
              <p className="mt-2 text-3xl font-bold">
                {state.items.length}
              </p>
            </div>

            <div className={panel}>
              <p className="text-sm text-ink-secondary">
                Approved scopes
              </p>
              <p className="mt-2 text-3xl font-bold text-emerald-500">
                {state.items.filter(
                  (item) => item.authorizationStatus === 'approved',
                ).length}
              </p>
            </div>

            <div className={panel}>
              <p className="text-sm text-ink-secondary">
                Pending scope approval
              </p>
              <p className="mt-2 text-3xl font-bold text-amber-500">
                {state.items.filter(
                  (item) => item.authorizationStatus === 'pending_approval',
                ).length}
              </p>
            </div>
          </section>

          <section className="space-y-4">
            <h2 className="text-lg font-semibold">
              Your engagements
            </h2>

            {state.items.length === 0 && (
              <div className={panel}>
                No accessible engagements.
              </div>
            )}

            {state.items.map((item) => {
              const query = encodeURIComponent(item.id);

              return (
                <article
                  key={item.id}
                  className={panel}
                >
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div>
                      <h3 className="font-semibold">
                        {item.name}
                      </h3>
                      <p className="mt-1 text-sm text-ink-secondary">
                        {item.application}
                      </p>
                    </div>

                    <span className="rounded-full border border-slate-500/30 px-3 py-1 text-xs capitalize">
                      {item.authorizationStatus.replaceAll('_', ' ')}
                    </span>
                  </div>

                  <div className="mt-4 flex flex-wrap gap-3">
                    {role !== 'developer' && (
                      <Link
                        to={`/scope?engagement=${query}`}
                        className={action}
                      >
                        {role === 'pentester'
                          ? 'Manage source & scope'
                          : 'View scope'}
                      </Link>
                    )}

                    {role === 'approver' && (
                      <Link
                        to="/approvals"
                        className={action}
                      >
                        Review authorization
                      </Link>
                    )}

                    <Link
                      to={`/assessments/live?engagement=${query}`}
                      className={action}
                    >
                      {role === 'developer'
                        ? 'View assessments & findings'
                        : 'Assessment results & jobs'}
                    </Link>
                  </div>
                </article>
              );
            })}
          </section>
        </>
      )}
    </main>
  );
}

export function LiveDashboardPage() {
  const { authenticatedUser } = useAppStore();

  if (!authenticatedUser) return null;
  if (!workspaces[authenticatedUser.role]) return null;

  return (
    <Workspace
      key={authenticatedUser.id}
      role={authenticatedUser.role}
    />
  );
}
