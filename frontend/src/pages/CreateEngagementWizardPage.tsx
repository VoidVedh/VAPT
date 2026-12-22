import { useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { CheckCircle2, Globe, Lock, ShieldCheck, Smartphone } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from '@/components/ui/card';
import { Input, Label, Select, Textarea } from '@/components/ui/input';
import { PageHeader } from '@/components/shared/PageHeader';
import { GuidanceCallout } from '@/components/shared/StatePanels';
import { createEngagementSchema, type CreateEngagementFormValues } from '@/schemas/vapt';
import { vaptApi } from '@/services/api-client';
import { useAppStore } from '@/state/app-store';
import { cn } from '@/utils/helpers';

const STEPS = [
  'Application & Stack',
  'Modules & Target Scope',
  'Authorization & Roles',
  'Review & Queue Approval',
];

export function CreateEngagementWizardPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { currentUser, workflowMode } = useAppStore();
  const stepHeadingRef = useRef<HTMLHeadingElement | null>(null);

  const [step, setStep] = useState(0);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [form, setForm] = useState<CreateEngagementFormValues>({
    name: '',
    application: '',
    organization: 'Northstar FinTech (Synthetic)',
    stack: 'PHP 8.4 (Laravel) + React 19',
    environment: 'staging',
    modules: ['web'],
    allowedOriginsText: 'https://staging-app.internal.example',
    androidPackageId: '',
    approvalReference: 'CAB-2026-1024-DRAFT',
    expiresAt: '2027-01-31',
    leadPentester: 'Maya Lin',
    ownerDeveloper: 'Elena Rostova',
    approver: 'Priya Nair',
    allowCrossOriginRedirects: false,
  });

  const createMutation = useMutation({
    mutationFn: (values: CreateEngagementFormValues) =>
      vaptApi.createEngagement(values, currentUser.name, currentUser.role),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['engagements'] });
      queryClient.invalidateQueries({ queryKey: ['approvals'] });
      queryClient.invalidateQueries({ queryKey: ['auditLogs'] });
      navigate('/approvals');
    },
  });

  const moveStep = (next: number) => {
    setStep(next);
    setTimeout(() => stepHeadingRef.current?.focus(), 0);
  };

  const toggleModule = (mod: 'web' | 'android') => {
    setForm((prev) => {
      const exists = prev.modules.includes(mod);
      const nextMods = exists ? prev.modules.filter((m) => m !== mod) : [...prev.modules, mod];
      return { ...prev, modules: nextMods };
    });
  };

  const applyPreset = (preset: 'php_react' | 'mern' | 'android') => {
    if (preset === 'php_react') {
      setForm((p) => ({
        ...p,
        name: 'Partner Billing Portal Q1 Web VAPT',
        application: 'Partner Billing Portal',
        stack: 'PHP 8.4 (Laravel) + React 19',
        modules: ['web'],
        allowedOriginsText: 'https://staging-billing.internal.example\nhttps://api-staging-billing.internal.example',
        androidPackageId: '',
      }));
    } else if (preset === 'mern') {
      setForm((p) => ({
        ...p,
        name: 'QuickCart API & Storefront MERN VAPT',
        application: 'QuickCart MERN Platform',
        stack: 'MongoDB + Express + React + Node.js',
        modules: ['web'],
        allowedOriginsText: 'http://quickcart-lab.internal.example:3000',
        androidPackageId: '',
      }));
    } else {
      setForm((p) => ({
        ...p,
        name: 'FieldOps Companion Android VAPT',
        application: 'FieldOps Android App',
        stack: 'Android Kotlin + Jetpack Compose + Retrofit',
        modules: ['android'],
        allowedOriginsText: 'https://mobile-lab.fieldops.internal.example',
        androidPackageId: 'com.fieldops.companion.demo',
      }));
    }
  };

  const validateAndSubmit = () => {
    const parsed = createEngagementSchema.safeParse(form);
    if (!parsed.success) {
      const nextErr: Record<string, string> = {};
      for (const issue of parsed.error.issues) {
        nextErr[String(issue.path[0] ?? 'form')] = issue.message;
      }
      setErrors(nextErr);
      if (nextErr.name || nextErr.application || nextErr.stack || nextErr.organization) {
        moveStep(0);
      } else if (nextErr.modules || nextErr.allowedOriginsText || nextErr.androidPackageId) {
        moveStep(1);
      } else {
        moveStep(2);
      }
      return;
    }
    setErrors({});
    createMutation.mutate(parsed.data);
  };

  return (
    <div className="space-y-6 max-w-4xl">
      <PageHeader
        title="Create Engagement Wizard"
        description="Register a new authorized Web or Android VAPT engagement. Creating an engagement automatically queues a written scope authorization request in Approval Center."
      />

      <GuidanceCallout title="Beginner Quick-Start Presets">
        New to scoping an assessment? Use one of the starter presets below to pre-populate safe synthetic origins matching your target stack, then customize owners and approval references.
      </GuidanceCallout>

      {/* Accessible Progress Stepper */}
      <nav aria-label="Engagement creation progress">
        <ol className="grid gap-2 sm:grid-cols-4">
          {STEPS.map((label, idx) => (
            <li
              key={label}
              aria-current={step === idx ? 'step' : undefined}
              className={cn(
                'flex items-center gap-2 rounded-lg border px-3 py-2 text-xs font-medium',
                step === idx
                  ? 'border-cyber bg-cyan-500/12 text-ink-primary'
                  : idx < step
                    ? 'border-emerald-500/35 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300'
                    : 'border-border-subtle bg-card text-ink-muted',
              )}
            >
              <span className="flex h-5 w-5 shrink-0 items-center justify-center rounded-full border border-current font-mono text-[10px]">
                {idx < step ? <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" /> : idx + 1}
              </span>
              <span className="truncate">{label}</span>
            </li>
          ))}
        </ol>
      </nav>

      <Card>
        <CardHeader>
          <CardTitle ref={stepHeadingRef} tabIndex={-1} className="outline-none">
            Step {step + 1}: {STEPS[step]}
          </CardTitle>
          <CardDescription>
            {workflowMode === 'beginner'
              ? 'All inputs are validated with Zod before saving to the demonstration API store.'
              : 'Schema-enforced engagement record aligned with 00-governance/scope.example.json.'}
          </CardDescription>
        </CardHeader>

        <CardContent className="space-y-5">
          {step === 0 && (
            <>
              <div className="flex flex-wrap gap-2">
                <Button variant="cyber" size="sm" onClick={() => applyPreset('php_react')}>
                  Preset: PHP + React Web
                </Button>
                <Button variant="cyber" size="sm" onClick={() => applyPreset('mern')}>
                  Preset: MERN Stack Web
                </Button>
                <Button variant="cyber" size="sm" onClick={() => applyPreset('android')}>
                  Preset: Android Mobile APK
                </Button>
              </div>
              <div className="grid gap-4 sm:grid-cols-2">
                <div className="space-y-1.5 sm:col-span-2">
                  <Label htmlFor="wiz-name">Engagement Name *</Label>
                  <Input
                    id="wiz-name"
                    value={form.name}
                    onChange={(e) => setForm({ ...form, name: e.target.value })}
                    placeholder="e.g., Merchant Billing Portal Q1 Web VAPT"
                    aria-invalid={Boolean(errors.name)}
                  />
                  {errors.name && <p className="text-xs text-rose-500">{errors.name}</p>}
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="wiz-app">Target Application *</Label>
                  <Input
                    id="wiz-app"
                    value={form.application}
                    onChange={(e) => setForm({ ...form, application: e.target.value })}
                    placeholder="e.g., FinLedger Portal"
                    aria-invalid={Boolean(errors.application)}
                  />
                  {errors.application && <p className="text-xs text-rose-500">{errors.application}</p>}
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="wiz-org">Organization / Business Unit *</Label>
                  <Input
                    id="wiz-org"
                    value={form.organization}
                    onChange={(e) => setForm({ ...form, organization: e.target.value })}
                    aria-invalid={Boolean(errors.organization)}
                  />
                  {errors.organization && <p className="text-xs text-rose-500">{errors.organization}</p>}
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="wiz-stack">Technology Stack *</Label>
                  <Input
                    id="wiz-stack"
                    value={form.stack}
                    onChange={(e) => setForm({ ...form, stack: e.target.value })}
                    aria-invalid={Boolean(errors.stack)}
                  />
                  {errors.stack && <p className="text-xs text-rose-500">{errors.stack}</p>}
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="wiz-env">Target Environment *</Label>
                  <Select
                    id="wiz-env"
                    value={form.environment}
                    onChange={(e) =>
                      setForm({ ...form, environment: e.target.value as CreateEngagementFormValues['environment'] })
                    }
                  >
                    <option value="lab">Lab (Isolated Local / Docker)</option>
                    <option value="staging">Staging (Dedicated QA)</option>
                    <option value="pre-production">Pre-Production</option>
                    <option value="production-readonly">Production (Read-Only / Passive Only)</option>
                  </Select>
                </div>
              </div>
            </>
          )}

          {step === 1 && (
            <div className="space-y-5">
              <fieldset className="space-y-2">
                <legend className="text-xs font-semibold text-ink-secondary">
                  Assessment Modules (Web &amp; Android enabled; Network disabled)
                </legend>
                <div className="grid gap-3 sm:grid-cols-3">
                  <label className="flex items-start gap-2.5 rounded-xl border border-border-subtle bg-elevated/60 p-3.5 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={form.modules.includes('web')}
                      onChange={() => toggleModule('web')}
                      className="mt-0.5"
                    />
                    <span className="text-xs space-y-1">
                      <span className="flex items-center gap-1.5 font-semibold text-ink-primary">
                        <Globe className="h-3.5 w-3.5 text-cyan-400" aria-hidden="true" />
                        Web VAPT
                      </span>
                      <span className="block text-[11px] text-ink-secondary">
                        API discovery, SAST, SCA, leak check, isolated DAST.
                      </span>
                    </span>
                  </label>
                  <label className="flex items-start gap-2.5 rounded-xl border border-border-subtle bg-elevated/60 p-3.5 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={form.modules.includes('android')}
                      onChange={() => toggleModule('android')}
                      className="mt-0.5"
                    />
                    <span className="text-xs space-y-1">
                      <span className="flex items-center gap-1.5 font-semibold text-ink-primary">
                        <Smartphone className="h-3.5 w-3.5 text-indigo-400" aria-hidden="true" />
                        Android VAPT
                      </span>
                      <span className="block text-[11px] text-ink-secondary">
                        APK manifest, JADX source map, MASVS static rules.
                      </span>
                    </span>
                  </label>
                  <div
                    aria-disabled="true"
                    className="flex items-start gap-2.5 rounded-xl border border-dashed border-border-strong bg-inset/60 p-3.5 opacity-60 cursor-not-allowed"
                  >
                    <Lock className="mt-0.5 h-4 w-4 shrink-0 text-ink-muted" aria-hidden="true" />
                    <div className="text-xs space-y-1">
                      <p className="font-semibold text-ink-secondary">Network VAPT</p>
                      <p className="text-[11px] text-ink-muted">
                        Future module — intentionally disabled.
                      </p>
                    </div>
                  </div>
                </div>
                {errors.modules && <p className="text-xs text-rose-500">{errors.modules}</p>}
              </fieldset>

              <div className="space-y-1.5">
                <Label htmlFor="wiz-origins">Allowed Origins (one per line, RFC 2606 .example / lab URLs)</Label>
                <Textarea
                  id="wiz-origins"
                  value={form.allowedOriginsText}
                  onChange={(e) => setForm({ ...form, allowedOriginsText: e.target.value })}
                  aria-invalid={Boolean(errors.allowedOriginsText)}
                  className="font-mono text-xs"
                />
                {errors.allowedOriginsText && (
                  <p className="text-xs text-rose-500">{errors.allowedOriginsText}</p>
                )}
              </div>

              {form.modules.includes('android') && (
                <div className="space-y-1.5">
                  <Label htmlFor="wiz-pkg">Android Package ID (reverse-DNS)</Label>
                  <Input
                    id="wiz-pkg"
                    value={form.androidPackageId}
                    onChange={(e) => setForm({ ...form, androidPackageId: e.target.value })}
                    placeholder="com.example.patient.demo"
                    className="font-mono"
                    aria-invalid={Boolean(errors.androidPackageId)}
                  />
                  {errors.androidPackageId && (
                    <p className="text-xs text-rose-500">{errors.androidPackageId}</p>
                  )}
                </div>
              )}

              <label className="inline-flex items-center gap-2 text-xs text-ink-secondary cursor-pointer">
                <input
                  type="checkbox"
                  checked={form.allowCrossOriginRedirects}
                  onChange={(e) => setForm({ ...form, allowCrossOriginRedirects: e.target.checked })}
                />
                <span>Allow cross-origin redirects (recommended: keep unchecked)</span>
              </label>
            </div>
          )}

          {step === 2 && (
            <div className="grid gap-4 sm:grid-cols-2">
              <div className="space-y-1.5">
                <Label htmlFor="wiz-ref">Written Authorization / Change Ticket Reference *</Label>
                <Input
                  id="wiz-ref"
                  value={form.approvalReference}
                  onChange={(e) => setForm({ ...form, approvalReference: e.target.value })}
                  className="font-mono"
                  aria-invalid={Boolean(errors.approvalReference)}
                />
                {errors.approvalReference && (
                  <p className="text-xs text-rose-500">{errors.approvalReference}</p>
                )}
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="wiz-exp">Authorization Expiry Date *</Label>
                <Input
                  id="wiz-exp"
                  type="date"
                  value={form.expiresAt}
                  onChange={(e) => setForm({ ...form, expiresAt: e.target.value })}
                  aria-invalid={Boolean(errors.expiresAt)}
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="wiz-pt">Lead Pentester</Label>
                <Input
                  id="wiz-pt"
                  value={form.leadPentester}
                  onChange={(e) => setForm({ ...form, leadPentester: e.target.value })}
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="wiz-dev">Application / Remediation Owner</Label>
                <Input
                  id="wiz-dev"
                  value={form.ownerDeveloper}
                  onChange={(e) => setForm({ ...form, ownerDeveloper: e.target.value })}
                />
              </div>
              <div className="space-y-1.5 sm:col-span-2">
                <Label htmlFor="wiz-apr">Designated Security Approver</Label>
                <Input
                  id="wiz-apr"
                  value={form.approver}
                  onChange={(e) => setForm({ ...form, approver: e.target.value })}
                />
              </div>
            </div>
          )}

          {step === 3 && (
            <div className="space-y-4 text-xs">
              <div className="rounded-xl border border-emerald-500/35 bg-emerald-500/8 p-4 space-y-2">
                <div className="flex items-center gap-2 font-semibold text-emerald-700 dark:text-emerald-300">
                  <ShieldCheck className="h-4 w-4" aria-hidden="true" />
                  <span>Governance Preflight Summary</span>
                </div>
                <dl className="grid gap-2 sm:grid-cols-2">
                  <div><dt className="text-ink-muted">Engagement</dt><dd className="font-semibold text-ink-primary">{form.name || '—'}</dd></div>
                  <div><dt className="text-ink-muted">Application / Stack</dt><dd className="font-semibold text-ink-primary">{form.application} · {form.stack}</dd></div>
                  <div><dt className="text-ink-muted">Modules</dt><dd className="font-mono uppercase text-ink-primary">{form.modules.join(', ')}</dd></div>
                  <div><dt className="text-ink-muted">Environment</dt><dd className="font-mono text-ink-primary">{form.environment}</dd></div>
                  <div><dt className="text-ink-muted">Approval Reference</dt><dd className="font-mono text-ink-primary">{form.approvalReference}</dd></div>
                  <div><dt className="text-ink-muted">Expires At</dt><dd className="font-mono text-ink-primary">{form.expiresAt}</dd></div>
                </dl>
              </div>
              <p className="text-ink-secondary">
                Submitting creates the engagement in <strong>Pending Approval</strong> state and sends an authorization request to <strong>{form.approver}</strong> in the Approval Center.
              </p>
              {createMutation.error && (
                <p role="alert" className="text-xs text-rose-500">
                  {createMutation.error instanceof Error ? createMutation.error.message : 'Submission failed.'}
                </p>
              )}
            </div>
          )}
        </CardContent>

        <CardFooter>
          <Button
            variant="outline"
            disabled={step === 0}
            onClick={() => moveStep(Math.max(0, step - 1))}
          >
            Previous Step
          </Button>
          {step < STEPS.length - 1 ? (
            <Button onClick={() => moveStep(step + 1)}>Next Step</Button>
          ) : (
            <Button onClick={validateAndSubmit} disabled={createMutation.isPending}>
              {createMutation.isPending ? 'Creating Engagement...' : 'Create & Request Authorization'}
            </Button>
          )}
        </CardFooter>
      </Card>
    </div>
  );
}
