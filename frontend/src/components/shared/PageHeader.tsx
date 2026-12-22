import * as React from 'react';
import { useEffect } from 'react';
import { cn } from '@/utils/helpers';

export function usePageTitle(title: string) {
  useEffect(() => {
    document.title = `${title} | VAPT Platform`;
  }, [title]);
}

export function PageHeader({
  title,
  description,
  badge,
  actions,
  className,
}: {
  title: string;
  description?: string;
  badge?: React.ReactNode;
  actions?: React.ReactNode;
  className?: string;
}) {
  usePageTitle(title);
  return (
    <div
      className={cn(
        'flex flex-col gap-3 border-b border-border-subtle pb-4 md:flex-row md:items-end md:justify-between',
        className,
      )}
    >
      <div className="space-y-1.5 min-w-0">
        <div className="flex flex-wrap items-center gap-2.5">
          <h1
            id="main-content"
            tabIndex={-1}
            className="text-2xl font-bold tracking-tight text-ink-primary outline-none"
          >
            {title}
          </h1>
          {badge}
        </div>
        {description && (
          <p className="max-w-3xl text-sm leading-relaxed text-ink-secondary">{description}</p>
        )}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2 shrink-0">{actions}</div>}
    </div>
  );
}
