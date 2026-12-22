import { useMemo, useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Download, Monitor, Moon, ScrollText, Settings, ShieldCheck, Sun } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Input, Select } from '@/components/ui/input';
import { PageHeader } from '@/components/shared/PageHeader';
import { EmptyState, ErrorState, LoadingState } from '@/components/shared/StatePanels';
import { FASTAPI_CONTRACT_BASE_URL, vaptApi } from '@/services/api-client';
import { useAppStore } from '@/state/app-store';
import type { AuditLogEntry, ThemePreference } from '@/types/domain';
import { cn, formatDateTime, triggerTextDownload } from '@/utils/helpers';

export function AuditLogsSettingsPage() {
  const queryClient = useQueryClient();
  const {
    themePreference,
    resolvedTheme,
    workflowMode,
    simulation,
    setThemePreference,
    setWorkflowMode,
    updateSimulation,
  } = useAppStore();

  const [tab, setTab] = useState<'audit' | 'settings'>('audit');
  const [search, setSearch] = useState('');
  const [category, setCategory] = useState<'all' | AuditLogEntry['category']>('all');

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['auditLogs'],
    queryFn: () => vaptApi.listAuditLogs(),
  });

  const logs = useMemo(() => {
    const q = search.trim().toLowerCase();
    return (data?.data ?? []).filter((entry) => {
      if (category !== 'all' && entry.category !== category) return false;
      if (!q) return true;
      return `${entry.id} ${entry.actorName} ${entry.action} ${entry.resource} ${entry.detail}`
        .toLowerCase()
        .includes(q);
    });
  }, [data, search, category]);

  const exportAuditJson = () => {
    triggerTextDownload(
      'vapt-audit-logs-synthetic-demo.json',
      JSON.stringify({ provenance: 'synthetic_demo', exportedAt: new Date().toISOString(), entries: logs }, null, 2),
      'application/json;charset=utf-8',
    );
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Audit Logs & Platform Settings"
        description="Tamper-evident security event stream paired with appearance, workflow experience, FastAPI contract configuration, and evidence-hygiene settings."
        actions={
          <div className="flex gap-2" role="tablist" aria-label="Audit logs and settings sections">
            <Button
              role="tab"
              aria-selected={tab === 'audit'}
              size="sm"
              variant={tab === 'audit' ? 'default' : 'outline'}
              onClick={() => setTab('audit')}
            >
              <ScrollText className="h-3.5 w-3.5" aria-hidden="true" />
              Audit Logs
            </Button>
            <Button
              role="tab"
              aria-selected={tab === 'settings'}
              size="sm"
              variant={tab === 'settings' ? 'default' : 'outline'}
              onClick={() => setTab('settings')}
            >
              <Settings className="h-3.5 w-3.5" aria-hidden="true" />
              Platform Settings
            </Button>
          </div>
        }
      />

      {tab === 'audit' && (
        <div className="space-y-4">
          <Card>
            <CardContent className="p-4 flex flex-wrap items-center justify-between gap-3">
              <div className="flex flex-wrap items-center gap-3 flex-1">
                <Input
                  type="search"
                  aria-label="Search audit events"
                  placeholder="Filter by actor, action, finding, or policy..."
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  className="max-w-xs"
                />
                <Select
                  aria-label="Filter by audit category"
                  value={category}
                  onChange={(e) => setCategory(e.target.value as 'all' | AuditLogEntry['category'])}
                  className="w-48"
                >
                  <option value="all">All Categories</option>
                  <option value="authorization">Authorization</option>
                  <option value="assessment">Assessment</option>
                  <option value="finding_lifecycle">Finding Lifecycle</option>
                  <option value="reporting">Reporting</option>
                  <option value="rbac">RBAC</option>
                  <option value="policy">Policy Guardrail</option>
                </Select>
              </div>
              <Button variant="outline" size="sm" onClick={exportAuditJson} disabled={logs.length === 0}>
                <Download className="h-3.5 w-3.5" aria-hidden="true" />
                Export JSON (Demo)
              </Button>
            </CardContent>
          </Card>

          {isLoading && <LoadingState label="Loading audit trail..." />}
          {error && (
            <ErrorState
              message={error instanceof Error ? error.message : 'Unable to load audit logs.'}
              onRetry={() => refetch()}
            />
          )}

          {!isLoading && !error && logs.length === 0 && (
            <EmptyState
              title="No audit events match this filter"
              description="Try clearing the search query or triggering an approval/review action to record a live demo audit event."
            />
          )}

          {!isLoading && !error && logs.length > 0 && (
            <Card>
              <div tabIndex={0} role="region" aria-labelledby="audit-caption" className="table-scroll-region">
                <table className="w-full min-w-[920px] border-collapse text-left text-xs">
                  <caption id="audit-caption" className="visually-hidden">
                    Platform security and governance audit trail
                  </caption>
                  <thead className="border-b border-border-subtle bg-elevated/80 text-[11px] uppercase tracking-wider text-ink-secondary">
                    <tr>
                      <th scope="col" className="px-4 py-3 font-semibold">Timestamp / ID</th>
                      <th scope="col" className="px-4 py-3 font-semibold">Actor</th>
                      <th scope="col" className="px-4 py-3 font-semibold">Action &amp; Resource</th>
                      <th scope="col" className="px-4 py-3 font-semibold">Outcome</th>
                      <th scope="col" className="px-4 py-3 font-semibold">Detail</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border-subtle">
                    {logs.map((entry) => (
                      <tr key={entry.id} className="hover:bg-elevated/40">
                        <td className="px-4 py-3 font-mono text-[11px] text-ink-muted whitespace-nowrap">
                          <span className="block font-semibold text-ink-primary">{entry.id}</span>
                          {formatDateTime(entry.timestamp)}
                        </td>
                        <td className="px-4 py-3 whitespace-nowrap">
                          <span className="block font-semibold text-ink-primary">{entry.actorName}</span>
                          <span className="text-[11px] capitalize text-ink-muted">{entry.actorRole}</span>
                        </td>
                        <td className="px-4 py-3">
                          <span className="block font-mono font-semibold text-cyber">{entry.action}</span>
                          <span className="font-mono text-[11px] text-ink-secondary">{entry.resource}</span>
                        </td>
                        <td className="px-4 py-3">
                          <Badge
                            className={
                              entry.outcome === 'allowed'
                                ? 'border-emerald-500/40 bg-emerald-500/12 text-emerald-700 dark:text-emerald-300'
                                : entry.outcome === 'blocked'
                                  ? 'border-rose-500/45 bg-rose-500/12 text-rose-700 dark:text-rose-300'
                                  : 'border-amber-500/45 bg-amber-500/12 text-amber-800 dark:text-amber-300'
                            }
                          >
                            {entry.outcome}
                          </Badge>
                        </td>
                        <td className="px-4 py-3 text-ink-secondary max-w-md">{entry.detail}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Card>
          )}
        </div>
      )}

      {tab === 'settings' && (
        <div className="grid gap-6 lg:grid-cols-2">
          {/* 3-State Theme Control per Modern Web Guidance */}
          <Card>
            <CardHeader>
              <CardTitle>Appearance &amp; Color Scheme</CardTitle>
              <CardDescription>
                Supports System preference, explicit Light, or explicit Dark mode via native <code>color-scheme</code> and <code>light-dark()</code> tokens.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
              <div className="grid gap-2.5 sm:grid-cols-3" role="radiogroup" aria-label="Color theme preference">
                {(
                  [
                    {
                      id: 'system',
                      label: `System (${resolvedTheme})`,
                      icon: Monitor,
                    },
                    { id: 'light', label: 'Light', icon: Sun },
                    { id: 'dark', label: 'Dark', icon: Moon },
                  ] as { id: ThemePreference; label: string; icon: typeof Monitor }[]
                ).map((opt) => {
                  const Icon = opt.icon;
                  const active = themePreference === opt.id;
                  return (
                    <button
                      key={opt.id}
                      type="button"
                      role="radio"
                      aria-checked={active}
                      onClick={() => setThemePreference(opt.id)}
                      className={cn(
                        'flex flex-col items-center gap-2 rounded-xl border p-4 text-xs font-medium cursor-pointer transition-colors',
                        active
                          ? 'border-cyber bg-cyan-500/12 text-ink-primary'
                          : 'border-border-subtle bg-inset text-ink-secondary hover:border-border-strong',
                      )}
                    >
                      <Icon className="h-5 w-5" aria-hidden="true" />
                      <span className="capitalize">{opt.label}</span>
                    </button>
                  );
                })}
              </div>
            </CardContent>
          </Card>

          {/* Workflow Experience */}
          <Card>
            <CardHeader>
              <CardTitle>Assessment Workflow Mode</CardTitle>
              <CardDescription>
                Tailor dashboard guidance depth for both beginner analysts and senior pentesters.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-3 text-xs">
              <div className="grid gap-2.5 sm:grid-cols-2">
                <button
                  type="button"
                  aria-pressed={workflowMode === 'beginner'}
                  onClick={() => setWorkflowMode('beginner')}
                  className={cn(
                    'rounded-xl border p-4 text-left cursor-pointer space-y-1',
                    workflowMode === 'beginner'
                      ? 'border-cyber bg-cyan-500/12'
                      : 'border-border-subtle bg-inset',
                  )}
                >
                  <p className="font-semibold text-ink-primary">Guided (Beginner)</p>
                  <p className="text-ink-secondary">
                    Shows OWASP tips, candidate-vs-validated reminders, and safe wizard presets.
                  </p>
                </button>
                <button
                  type="button"
                  aria-pressed={workflowMode === 'professional'}
                  onClick={() => setWorkflowMode('professional')}
                  className={cn(
                    'rounded-xl border p-4 text-left cursor-pointer space-y-1',
                    workflowMode === 'professional'
                      ? 'border-cyber bg-cyan-500/12'
                      : 'border-border-subtle bg-inset',
                  )}
                >
                  <p className="font-semibold text-ink-primary">Professional (Expert)</p>
                  <p className="text-ink-secondary">
                    Hides beginner callouts and emphasizes raw rule IDs, CVSS vectors, and JSON policies.
                  </p>
                </button>
              </div>
            </CardContent>
          </Card>

          {/* FastAPI Integration & Security Boundaries */}
          <Card>
            <CardHeader>
              <CardTitle>FastAPI Backend Contract &amp; Security Boundaries</CardTitle>
              <CardDescription>Read-only runtime policy and integration configuration.</CardDescription>
            </CardHeader>
            <CardContent className="space-y-2.5 text-xs">
              <div className="flex items-center justify-between rounded-lg border border-border-subtle bg-inset px-3 py-2">
                <span className="text-ink-secondary">Expected FastAPI Base Path</span>
                <code className="font-mono font-semibold text-cyber">{FASTAPI_CONTRACT_BASE_URL}</code>
              </div>
              <div className="flex items-center justify-between rounded-lg border border-border-subtle bg-inset px-3 py-2">
                <span className="text-ink-secondary">Active Transport Mode</span>
                <Badge className="border-amber-500/45 bg-amber-500/10 text-amber-800 dark:text-amber-300">
                  Mock API (Synthetic Data)
                </Badge>
              </div>
              <div className="flex items-center justify-between rounded-lg border border-border-subtle bg-inset px-3 py-2">
                <span className="text-ink-secondary">Browser Auth Credential Storage</span>
                <Badge className="border-emerald-500/40 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300">
                  <ShieldCheck className="h-3 w-3" aria-hidden="true" />
                  Disabled (Zero Tokens Stored)
                </Badge>
              </div>
              <div className="flex items-center justify-between rounded-lg border border-border-subtle bg-inset px-3 py-2">
                <span className="text-ink-secondary">Network VAPT Module</span>
                <Badge className="border-dashed border-border-strong bg-elevated text-ink-muted">
                  Locked (Future Release)
                </Badge>
              </div>
            </CardContent>
          </Card>

          {/* Demo State Controls */}
          <Card>
            <CardHeader>
              <CardTitle>UI State Verification Controls</CardTitle>
              <CardDescription>
                Toggle simulated API failure, empty states, or network latency to verify frontend resilience.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-3 text-xs">
              <label className="flex items-center justify-between rounded-lg border border-border-subtle bg-inset px-3 py-2.5 cursor-pointer">
                <span>Simulate FastAPI Offline Error (HTTP 503)</span>
                <input
                  type="checkbox"
                  checked={simulation.simulateBackendUnavailable}
                  onChange={(e) => {
                    updateSimulation({ simulateBackendUnavailable: e.target.checked });
                    queryClient.invalidateQueries();
                  }}
                />
              </label>
              <label className="flex items-center justify-between rounded-lg border border-border-subtle bg-inset px-3 py-2.5 cursor-pointer">
                <span>Simulate Empty Dataset States</span>
                <input
                  type="checkbox"
                  checked={simulation.simulateEmptyInventory}
                  onChange={(e) => {
                    updateSimulation({ simulateEmptyInventory: e.target.checked });
                    queryClient.invalidateQueries();
                  }}
                />
              </label>
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
}
