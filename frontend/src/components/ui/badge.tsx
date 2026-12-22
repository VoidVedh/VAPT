import * as React from 'react';
import {
  AlertTriangle,
  Bot,
  CheckCircle2,
  Clock,
  Globe,
  Lock,
  ShieldAlert,
  ShieldCheck,
  Smartphone,
  XCircle,
} from 'lucide-react';
import { cn, formatConfidenceLabel, formatSeverityLabel } from '@/utils/helpers';
import type {
  AssessmentModuleType,
  FindingLifecycleStatus,
  MappingConfidence,
  SeverityLevel,
} from '@/types/domain';

export function Badge({
  className,
  children,
  ...props
}: React.HTMLAttributes<HTMLSpanElement>) {
  return (
    <span
      className={cn(
        'inline-flex items-center gap-1.5 rounded-md border px-2 py-0.5 text-xs font-medium whitespace-nowrap',
        className,
      )}
      {...props}
    >
      {children}
    </span>
  );
}

const SEVERITY_STYLES: Record<SeverityLevel, string> = {
  critical:
    'border-rose-500/40 bg-rose-500/12 text-rose-700 dark:text-rose-300',
  high:
    'border-orange-500/40 bg-orange-500/12 text-orange-700 dark:text-orange-300',
  medium:
    'border-amber-500/40 bg-amber-500/12 text-amber-800 dark:text-amber-300',
  low:
    'border-sky-500/40 bg-sky-500/12 text-sky-700 dark:text-sky-300',
  informational:
    'border-slate-500/35 bg-slate-500/10 text-slate-700 dark:text-slate-300',
};

export function SeverityBadge({
  severity,
  prefix,
  className,
}: {
  severity: SeverityLevel | null;
  prefix?: string;
  className?: string;
}) {
  if (!severity) {
    return (
      <Badge
        className={cn(
          'border-dashed border-border-strong bg-elevated text-ink-secondary',
          className,
        )}
      >
        {prefix ? `${prefix}: ` : ''}Unassessed
      </Badge>
    );
  }
  return (
    <Badge className={cn(SEVERITY_STYLES[severity], className)}>
      <span
        aria-hidden="true"
        className={cn(
          'h-1.5 w-1.5 rounded-full',
          severity === 'critical' && 'bg-rose-500',
          severity === 'high' && 'bg-orange-500',
          severity === 'medium' && 'bg-amber-500',
          severity === 'low' && 'bg-sky-500',
          severity === 'informational' && 'bg-slate-400',
        )}
      />
      {prefix ? `${prefix}: ` : ''}
      {formatSeverityLabel(severity)}
    </Badge>
  );
}

export function ValidationClassBadge({
  isValidated,
  status,
}: {
  isValidated: boolean;
  status: FindingLifecycleStatus;
}) {
  if (status === 'false_positive') {
    return (
      <Badge className="border-slate-500/40 bg-slate-500/10 text-slate-600 dark:text-slate-300">
        <XCircle className="h-3.5 w-3.5" aria-hidden="true" />
        False Positive
      </Badge>
    );
  }
  if (!isValidated) {
    return (
      <Badge className="border-dashed border-amber-500/60 bg-amber-500/10 text-amber-800 dark:text-amber-300">
        <Bot className="h-3.5 w-3.5" aria-hidden="true" />
        Automated Candidate
      </Badge>
    );
  }
  return (
    <Badge className="border-emerald-500/45 bg-emerald-500/12 text-emerald-700 dark:text-emerald-300">
      <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
      Validated Vulnerability
    </Badge>
  );
}

const LIFECYCLE_META: Record<
  FindingLifecycleStatus,
  { label: string; style: string }
> = {
  candidate_unverified: {
    label: 'Needs Triage',
    style: 'border-dashed border-amber-500/50 bg-amber-500/10 text-amber-800 dark:text-amber-300',
  },
  in_review: {
    label: 'In Pentester Review',
    style: 'border-cyan-500/45 bg-cyan-500/12 text-cyan-800 dark:text-cyan-300',
  },
  validated: {
    label: 'Validated (Open)',
    style: 'border-rose-500/45 bg-rose-500/12 text-rose-700 dark:text-rose-300',
  },
  in_remediation: {
    label: 'In Remediation',
    style: 'border-indigo-500/45 bg-indigo-500/12 text-indigo-700 dark:text-indigo-300',
  },
  ready_for_retest: {
    label: 'Ready for Retest',
    style: 'border-violet-500/45 bg-violet-500/12 text-violet-700 dark:text-violet-300',
  },
  verified_fixed: {
    label: 'Verified Fixed',
    style: 'border-emerald-500/45 bg-emerald-500/12 text-emerald-700 dark:text-emerald-300',
  },
  false_positive: {
    label: 'False Positive',
    style: 'border-slate-500/40 bg-slate-500/10 text-slate-600 dark:text-slate-300',
  },
  risk_accepted: {
    label: 'Risk Accepted',
    style: 'border-slate-500/40 bg-slate-500/10 text-slate-700 dark:text-slate-300',
  },
};

export function LifecycleStatusBadge({ status }: { status: FindingLifecycleStatus }) {
  const meta = LIFECYCLE_META[status];
  return (
    <Badge className={meta.style}>
      {status === 'verified_fixed' && <CheckCircle2 className="h-3 w-3" aria-hidden="true" />}
      {status === 'ready_for_retest' && <Clock className="h-3 w-3" aria-hidden="true" />}
      {status === 'validated' && <ShieldAlert className="h-3 w-3" aria-hidden="true" />}
      {meta.label}
    </Badge>
  );
}

export function ConfidenceBadge({ confidence }: { confidence: MappingConfidence }) {
  const styles: Record<MappingConfidence, string> = {
    high: 'border-emerald-500/40 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300',
    medium: 'border-cyan-500/40 bg-cyan-500/10 text-cyan-800 dark:text-cyan-300',
    low: 'border-amber-500/40 bg-amber-500/10 text-amber-800 dark:text-amber-300',
    unavailable: 'border-dashed border-slate-500/45 bg-slate-500/10 text-ink-secondary',
  };
  return (
    <Badge className={styles[confidence]}>
      {confidence === 'unavailable' && <AlertTriangle className="h-3 w-3" aria-hidden="true" />}
      {formatConfidenceLabel(confidence)}
    </Badge>
  );
}

export function ModuleBadge({ module }: { module: AssessmentModuleType }) {
  if (module === 'web') {
    return (
      <Badge className="border-cyan-500/35 bg-cyan-500/10 text-cyan-800 dark:text-cyan-300">
        <Globe className="h-3 w-3" aria-hidden="true" />
        Web VAPT
      </Badge>
    );
  }
  if (module === 'android') {
    return (
      <Badge className="border-indigo-500/35 bg-indigo-500/10 text-indigo-800 dark:text-indigo-300">
        <Smartphone className="h-3 w-3" aria-hidden="true" />
        Android VAPT
      </Badge>
    );
  }
  return (
    <Badge className="border-dashed border-border-strong bg-elevated text-ink-muted">
      <Lock className="h-3 w-3" aria-hidden="true" />
      Network (Future — Disabled)
    </Badge>
  );
}
