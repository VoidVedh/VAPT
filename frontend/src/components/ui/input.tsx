import * as React from 'react';
import { cn } from '@/utils/helpers';

export const Input = React.forwardRef<HTMLInputElement, React.InputHTMLAttributes<HTMLInputElement>>(
  ({ className, ...props }, ref) => (
    <input
      ref={ref}
      className={cn(
        'flex min-h-10 w-full rounded-lg border border-border-strong bg-inset px-3 py-2 text-sm text-ink-primary placeholder:text-ink-muted transition-colors disabled:cursor-not-allowed disabled:opacity-50 aria-[invalid=true]:border-rose-500',
        className,
      )}
      {...props}
    />
  ),
);
Input.displayName = 'Input';

export const Textarea = React.forwardRef<
  HTMLTextAreaElement,
  React.TextareaHTMLAttributes<HTMLTextAreaElement>
>(({ className, ...props }, ref) => (
  <textarea
    ref={ref}
    className={cn(
      'flex min-h-24 w-full rounded-lg border border-border-strong bg-inset px-3 py-2 text-sm text-ink-primary placeholder:text-ink-muted transition-colors disabled:cursor-not-allowed disabled:opacity-50 aria-[invalid=true]:border-rose-500',
      className,
    )}
    {...props}
  />
));
Textarea.displayName = 'Textarea';

export const Select = React.forwardRef<
  HTMLSelectElement,
  React.SelectHTMLAttributes<HTMLSelectElement>
>(({ className, children, ...props }, ref) => (
  <select
    ref={ref}
    className={cn(
      'flex min-h-10 w-full rounded-lg border border-border-strong bg-inset px-3 py-2 text-sm text-ink-primary transition-colors disabled:cursor-not-allowed disabled:opacity-50 aria-[invalid=true]:border-rose-500',
      className,
    )}
    {...props}
  >
    {children}
  </select>
));
Select.displayName = 'Select';

export const Label = React.forwardRef<HTMLLabelElement, React.LabelHTMLAttributes<HTMLLabelElement>>(
  ({ className, ...props }, ref) => (
    <label
      ref={ref}
      className={cn('inline-block text-xs font-semibold tracking-wide text-ink-secondary', className)}
      {...props}
    />
  ),
);
Label.displayName = 'Label';
