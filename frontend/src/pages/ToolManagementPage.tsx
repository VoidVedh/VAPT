import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { AlertTriangle, CheckCircle2, Lock, ShieldCheck, XCircle } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge, ModuleBadge } from '@/components/ui/badge';
import { PageHeader } from '@/components/shared/PageHeader';
import { ErrorState, LoadingState, PartialCoverageBanner } from '@/components/shared/StatePanels';
import { vaptApi } from '@/services/api-client';
import type { AssessmentModuleType } from '@/types/domain';
import { formatDateTime } from '@/utils/helpers';

export function ToolManagementPage() {
  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['tools'],
    queryFn: () => vaptApi.listTools(),
  });

  const [moduleFilter, setModuleFilter] = useState<'all' | AssessmentModuleType>('all');
  const tools = (data?.data ?? []).filter(
    (t) => moduleFilter === 'all' || t.module === moduleFilter,
  );

  return (
    <div className="space-y-6">
      <PageHeader
        title="Tool Management & Provenance"
        description="Read-only inventory of pinned Web and Android security engines aligned with 05-config/toolchain-baseline.json and container image digests."
        actions={
          <div className="flex flex-wrap gap-1.5" role="group" aria-label="Filter tools by module">
            {(['all', 'web', 'android', 'network'] as const).map((m) => (
              <Button
                key={m}
                size="sm"
                variant={moduleFilter === m ? 'default' : 'outline'}
                onClick={() => setModuleFilter(m)}
              >
                {m === 'all' ? 'All Tools' : m === 'network' ? 'Network (Disabled)' : `${m.toUpperCase()} VAPT`}
              </Button>
            ))}
          </div>
        }
      />

      <PartialCoverageBanner
        title="Strict Execution Boundary — No Arbitrary Command Execution"
        detail="This frontend never executes local binaries, shell scripts, or custom CLI flags. Scanner orchestration, SHA-256 binary verification (verify-toolchain.py), and isolated container execution are exclusively owned by the FastAPI backend."
      />

      {isLoading && <LoadingState label="Loading toolchain baseline inventory..." />}
      {error && (
        <ErrorState
          message={error instanceof Error ? error.message : 'Unable to fetch toolchain status.'}
          onRetry={() => refetch()}
        />
      )}

      {!isLoading && !error && (
        <div className="grid gap-4 md:grid-cols-2">
          {tools.map((tool) => (
            <Card
              key={tool.id}
              className={
                tool.status === 'disabled_future'
                  ? 'border-dashed opacity-75 bg-inset/60'
                  : tool.status === 'offline'
                    ? 'border-rose-500/40'
                    : tool.status === 'degraded'
                      ? 'border-amber-500/40'
                      : ''
              }
            >
              <CardHeader className="pb-2">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <CardTitle className="text-sm">{tool.name}</CardTitle>
                      <ModuleBadge module={tool.module} />
                    </div>
                    <CardDescription className="mt-0.5">{tool.category}</CardDescription>
                  </div>
                  <Badge
                    className={
                      tool.status === 'verified'
                        ? 'border-emerald-500/45 bg-emerald-500/12 text-emerald-700 dark:text-emerald-300'
                        : tool.status === 'degraded'
                          ? 'border-amber-500/45 bg-amber-500/12 text-amber-800 dark:text-amber-300'
                          : tool.status === 'offline'
                            ? 'border-rose-500/45 bg-rose-500/12 text-rose-700 dark:text-rose-300'
                            : 'border-dashed border-border-strong bg-elevated text-ink-muted'
                    }
                  >
                    {tool.status === 'verified' && <CheckCircle2 className="h-3 w-3" aria-hidden="true" />}
                    {tool.status === 'degraded' && <AlertTriangle className="h-3 w-3" aria-hidden="true" />}
                    {tool.status === 'offline' && <XCircle className="h-3 w-3" aria-hidden="true" />}
                    {tool.status === 'disabled_future' && <Lock className="h-3 w-3" aria-hidden="true" />}
                    {tool.status.replace('_', ' ')}
                  </Badge>
                </div>
              </CardHeader>
              <CardContent className="space-y-2.5 text-xs">
                <div className="grid gap-2 sm:grid-cols-2 rounded-lg border border-border-subtle bg-inset p-3">
                  <div>
                    <p className="text-[10px] uppercase text-ink-muted">Pinned Version</p>
                    <p className="font-mono font-medium text-ink-primary">{tool.version}</p>
                  </div>
                  <div>
                    <p className="text-[10px] uppercase text-ink-muted">Runtime Isolation</p>
                    <p className="font-mono text-ink-primary">{tool.runtime.replace('_', ' ')}</p>
                  </div>
                  <div className="sm:col-span-2">
                    <p className="text-[10px] uppercase text-ink-muted">SHA-256 / Provenance Digest</p>
                    <p className="font-mono text-[11px] text-ink-secondary break-all">
                      {tool.provenanceDigest}
                    </p>
                  </div>
                </div>
                <p className="flex items-start gap-1.5 text-ink-secondary leading-relaxed">
                  <ShieldCheck className="mt-0.5 h-3.5 w-3.5 shrink-0 text-cyber" aria-hidden="true" />
                  <span>{tool.policyNote}</span>
                </p>
                <p className="font-mono text-[10px] text-ink-muted">
                  Last Baseline Check: {formatDateTime(tool.lastVerifiedAt)}
                </p>
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
