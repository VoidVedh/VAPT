import * as React from 'react';
import { Link } from 'react-router-dom';
import {
  AlertCircle,
  AlertTriangle,
  Code2,
  ExternalLink,
  FileWarning,
  Globe,
  HelpCircle,
  Inbox,
  Package,
  RefreshCw,
  ShieldCheck,
  Smartphone,
} from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card, CardContent } from '@/components/ui/card';
import { ConfidenceBadge } from '@/components/ui/badge';
import { useAppStore } from '@/state/app-store';
import type { VerifiedReference } from '@/types/domain';
import { cn } from '@/utils/helpers';

export function LoadingState({ label = 'Loading demonstration data...' }: { label?: string }) {
  return (
    <div className="space-y-4" role="status" aria-live="polite">
      <div className="flex items-center gap-2 text-xs font-medium text-ink-secondary">
        <RefreshCw className="h-3.5 w-3.5 animate-spin text-cyber" aria-hidden="true" />
        <span>{label}</span>
      </div>
      <div className="grid gap-4 md:grid-cols-4">
        {[1, 2, 3, 4].map((idx) => (
          <div
            key={idx}
            className="h-28 animate-pulse rounded-xl border border-border-subtle bg-card p-5"
          >
            <div className="h-3 w-24 rounded bg-elevated" />
            <div className="mt-4 h-7 w-16 rounded bg-elevated" />
            <div className="mt-3 h-2.5 w-32 rounded bg-elevated" />
          </div>
        ))}
      </div>
      <div className="h-64 animate-pulse rounded-xl border border-border-subtle bg-card" />
    </div>
  );
}

export function ErrorState({
  title = 'Unable to reach VAPT API service',
  message,
  onRetry,
}: {
  title?: string;
  message: string;
  onRetry?: () => void;
}) {
  return (
    <Card className="border-rose-500/45 bg-rose-500/8" role="alert">
      <CardContent className="flex flex-col gap-4 p-6 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex items-start gap-3">
          <AlertCircle className="mt-0.5 h-5 w-5 shrink-0 text-rose-500" aria-hidden="true" />
          <div className="space-y-1">
            <h2 className="text-sm font-semibold text-ink-primary">{title}</h2>
            <p className="text-xs leading-relaxed text-ink-secondary">{message}</p>
          </div>
        </div>
        {onRetry && (
          <Button variant="outline" size="sm" onClick={onRetry}>
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            Retry Request
          </Button>
        )}
      </CardContent>
    </Card>
  );
}

export function EmptyState({
  title,
  description,
  action,
}: {
  title: string;
  description: string;
  action?: React.ReactNode;
}) {
  return (
    <Card className="border-dashed">
      <CardContent className="flex flex-col items-center justify-center gap-3 px-6 py-12 text-center">
        <div className="flex h-12 w-12 items-center justify-center rounded-full border border-border-subtle bg-elevated text-ink-secondary">
          <Inbox className="h-5 w-5" aria-hidden="true" />
        </div>
        <div className="max-w-md space-y-1">
          <h2 className="text-sm font-semibold text-ink-primary">{title}</h2>
          <p className="text-xs leading-relaxed text-ink-secondary">{description}</p>
        </div>
        {action && <div className="pt-2">{action}</div>}
      </CardContent>
    </Card>
  );
}

export function PartialCoverageBanner({
  title,
  detail,
  variant = 'warning',
}: {
  title: string;
  detail: string;
  variant?: 'warning' | 'danger';
}) {
  return (
    <div
      role="status"
      className={cn(
        'flex items-start gap-3 rounded-xl border px-4 py-3 text-xs',
        variant === 'danger'
          ? 'border-rose-500/45 bg-rose-500/10 text-rose-800 dark:text-rose-200'
          : 'border-amber-500/45 bg-amber-500/10 text-amber-900 dark:text-amber-200',
      )}
    >
      <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
      <div className="space-y-0.5">
        <p className="font-semibold">{title}</p>
        <p className="opacity-90 leading-relaxed">{detail}</p>
      </div>
    </div>
  );
}

export function GuidanceCallout({
  title,
  children,
}: {
  title: string;
  children: React.ReactNode;
}) {
  const { workflowMode } = useAppStore();
  if (workflowMode !== 'beginner') return null;
  return (
    <div className="flex items-start gap-3 rounded-xl border border-cyan-500/35 bg-cyan-500/8 px-4 py-3 text-xs">
      <HelpCircle className="mt-0.5 h-4 w-4 shrink-0 text-cyber" aria-hidden="true" />
      <div className="space-y-1">
        <p className="font-semibold text-ink-primary">Guided Workflow Tip — {title}</p>
        <div className="leading-relaxed text-ink-secondary">{children}</div>
      </div>
    </div>
  );
}

export function ReferenceLinkCard({
  reference,
  findingId,
}: {
  reference: VerifiedReference;
  findingId?: string;
}) {
  const iconMap = {
    source_file: Code2,
    url_endpoint: Globe,
    android_component: Smartphone,
    dependency: Package,
  };
  const Icon = iconMap[reference.kind];

  const isSourceNavigable =
    reference.verificationStatus === 'backend_verified' && Boolean(reference.filePath);

  const explorerHref = reference.filePath
    ? `/source-explorer?engagement=${encodeURIComponent(reference.engagementId)}&file=${encodeURIComponent(reference.filePath)}${reference.lineStart ? `&line=${reference.lineStart}` : ''}${findingId ? `&finding=${encodeURIComponent(findingId)}` : ''}`
    : null;

  return (
    <div
      className={cn(
        'flex flex-col gap-2 rounded-lg border p-3 text-xs',
        reference.verificationStatus === 'backend_verified'
          ? 'border-border-subtle bg-elevated/60'
          : 'border-dashed border-border-strong bg-inset/70',
      )}
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2 min-w-0">
          <Icon className="h-4 w-4 shrink-0 text-cyber" aria-hidden="true" />
          <span className="font-mono font-medium text-ink-primary truncate">{reference.label}</span>
        </div>
        <div className="flex flex-wrap items-center gap-1.5">
          {reference.verificationStatus === 'backend_verified' ? (
            <span className="inline-flex items-center gap-1 rounded bg-emerald-500/12 px-1.5 py-0.5 text-[11px] font-medium text-emerald-700 dark:text-emerald-300">
              <ShieldCheck className="h-3 w-3" aria-hidden="true" />
              Backend Verified
            </span>
          ) : reference.verificationStatus === 'unverified' ? (
            <span className="inline-flex items-center gap-1 rounded bg-amber-500/12 px-1.5 py-0.5 text-[11px] font-medium text-amber-800 dark:text-amber-300">
              <AlertTriangle className="h-3 w-3" aria-hidden="true" />
              Unverified Mapping
            </span>
          ) : (
            <span className="inline-flex items-center gap-1 rounded bg-slate-500/15 px-1.5 py-0.5 text-[11px] font-medium text-ink-secondary">
              <FileWarning className="h-3 w-3" aria-hidden="true" />
              Reference Unavailable
            </span>
          )}
          <ConfidenceBadge confidence={reference.mappingConfidence} />
          {typeof reference.confidenceScore === 'number' && (
            <span className="font-mono text-[11px] text-ink-muted tabular-nums">
              {reference.confidenceScore}%
            </span>
          )}
        </div>
      </div>

      <p className="font-mono text-[11px] text-ink-secondary break-all">{reference.location}</p>
      <p className="text-[11px] leading-relaxed text-ink-secondary">{reference.provenanceNote}</p>

      {reference.unavailableReason && (
        <p className="rounded-md border border-dashed border-amber-500/40 bg-amber-500/8 px-2.5 py-1.5 text-[11px] text-amber-900 dark:text-amber-200">
          <strong>Why unavailable:</strong> {reference.unavailableReason}
        </p>
      )}

      {isSourceNavigable && explorerHref ? (
        <div className="pt-0.5">
          <Link
            to={explorerHref}
            className="inline-flex items-center gap-1.5 font-medium text-cyber hover:underline"
          >
            <Code2 className="h-3.5 w-3.5" aria-hidden="true" />
            Open verified line in Source Explorer
            <ExternalLink className="h-3 w-3" aria-hidden="true" />
          </Link>
        </div>
      ) : reference.kind === 'url_endpoint' && reference.verificationStatus === 'backend_verified' ? (
        <div className="pt-0.5">
          <Link
            to={`/scope?engagement=${encodeURIComponent(reference.engagementId)}`}
            className="inline-flex items-center gap-1.5 font-medium text-cyber hover:underline"
          >
            <Globe className="h-3.5 w-3.5" aria-hidden="true" />
            Inspect authorized scope origin
          </Link>
        </div>
      ) : null}
    </div>
  );
}
