import * as React from 'react';
import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Eye, EyeOff, FlaskConical, ShieldCheck, Sparkles, Terminal } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Input, Label, Select } from '@/components/ui/input';
import { usePageTitle } from '@/components/shared/PageHeader';
import { DEMO_USERS } from '@/data/demo-dataset';
import { demoSignInSchema } from '@/schemas/vapt';
import { useAppStore } from '@/state/app-store';
import type { UserRole, WorkflowExperienceMode } from '@/types/domain';
import { cn } from '@/utils/helpers';

const ROLE_DESCRIPTIONS: Record<UserRole, string> = {
  administrator: 'Toolchain governance, RBAC administration, and audit settings.',
  pentester: 'Candidate triage, source inspection, exploit validation, and retesting.',
  developer: 'Validated vulnerability remediation queue, code fixes, and retest requests.',
  approver: 'Written scope authorization sign-offs and high-risk assessment windows.',
  management: 'Executive posture metrics, OWASP coverage, and audit-ready reports.',
};

export function SignInPage() {
  usePageTitle('Sign In (Demonstration Mode)');
  const navigate = useNavigate();
  const { signInDemoPersona, workflowMode } = useAppStore();

  const [email, setEmail] = useState('maya.lin@vapt-demo.example');
  const [demoPasscode, setDemoPasscode] = useState('demo-only-not-stored');
  const [showPasscode, setShowPasscode] = useState(false);
  const [role, setRole] = useState<UserRole>('pentester');
  const [mode, setMode] = useState<WorkflowExperienceMode>(workflowMode);
  const [errors, setErrors] = useState<Record<string, string>>({});

  const selectPersonaPreset = (presetRole: UserRole) => {
    const matched = DEMO_USERS.find((u) => u.role === presetRole);
    setRole(presetRole);
    if (matched) setEmail(matched.email);
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const parsed = demoSignInSchema.safeParse({
      email,
      demoPasscode,
      role,
      workflowMode: mode,
    });
    if (!parsed.success) {
      const nextErrors: Record<string, string> = {};
      for (const issue of parsed.error.issues) {
        const key = String(issue.path[0] ?? 'form');
        nextErrors[key] = issue.message;
      }
      setErrors(nextErrors);
      return;
    }
    setErrors({});
    // Intentionally discards passcode; only sets in-memory synthetic demo persona.
    signInDemoPersona({
      email: parsed.data.email,
      role: parsed.data.role,
      workflowMode: parsed.data.workflowMode,
    });
    navigate('/');
  };

  return (
    <div className="min-h-dvh bg-canvas cyber-grid-bg flex flex-col items-center justify-center px-4 py-10">
      <div className="w-full max-w-4xl grid gap-6 lg:grid-cols-5 items-stretch">
        {/* Left Brand / Security Boundary Panel */}
        <section className="lg:col-span-2 flex flex-col justify-between rounded-2xl border border-border-subtle bg-card p-6 shadow-sm">
          <div className="space-y-5">
            <div className="flex items-center gap-3">
              <img src="/vapt-logo.png" alt="VAPT Platform logo" width={48} height={48} className="h-12 w-12" />
              <div>
                <p className="text-lg font-bold tracking-tight text-ink-primary">VAPT Platform</p>
                <p className="text-xs text-ink-secondary">Unified Web &amp; Android Security</p>
              </div>
            </div>

            <div className="space-y-2">
              <h1 id="main-content" tabIndex={-1} className="text-2xl font-bold tracking-tight text-ink-primary">
                Authorized Security Operations Portal
              </h1>
              <p className="text-xs leading-relaxed text-ink-secondary">
                Single self-hosted workspace aligning OWASP WSTG v4.2, OWASP API Top 10 (2023), OWASP Top 10 (2025), MASVS, and CVSS v4.0 across Web and Android engagements.
              </p>
            </div>

            <div className="rounded-xl border border-amber-500/40 bg-amber-500/10 p-3.5 text-xs space-y-1.5">
              <div className="flex items-center gap-2 font-semibold text-amber-900 dark:text-amber-200">
                <FlaskConical className="h-4 w-4 shrink-0" aria-hidden="true" />
                <span>Demonstration Auth Boundary</span>
              </div>
              <p className="leading-relaxed text-amber-950/90 dark:text-amber-100/90">
                This sign-in view selects an in-memory demonstration persona only. Real authentication (OIDC/SAML + HttpOnly cookies) and RBAC enforcement belong in the FastAPI backend. No passwords or tokens are saved in browser storage.
              </p>
            </div>
          </div>

          <div className="mt-6 space-y-2 border-t border-border-subtle pt-4 text-[11px] text-ink-secondary">
            <div className="flex items-center gap-2">
              <ShieldCheck className="h-3.5 w-3.5 text-emerald-500" aria-hidden="true" />
              <span>Zero arbitrary command execution in browser</span>
            </div>
            <div className="flex items-center gap-2">
              <ShieldCheck className="h-3.5 w-3.5 text-emerald-500" aria-hidden="true" />
              <span>Automated candidates strictly separated from validated findings</span>
            </div>
          </div>
        </section>

        {/* Right Sign-In Form */}
        <Card className="lg:col-span-3 rounded-2xl">
          <CardHeader>
            <CardTitle className="text-xl">Sign in to Demonstration Workspace</CardTitle>
            <CardDescription>
              Select a synthetic role persona and preferred workflow depth (Guided or Professional).
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleSubmit} noValidate className="space-y-5">
              <fieldset className="space-y-2">
                <legend className="text-xs font-semibold text-ink-secondary">
                  Quick Demo Persona Preset
                </legend>
                <div className="grid gap-2 sm:grid-cols-2">
                  {(Object.keys(ROLE_DESCRIPTIONS) as UserRole[]).map((r) => (
                    <button
                      key={r}
                      type="button"
                      onClick={() => selectPersonaPreset(r)}
                      aria-pressed={role === r}
                      className={cn(
                        'rounded-lg border p-2.5 text-left transition-colors cursor-pointer',
                        role === r
                          ? 'border-cyber bg-cyan-500/10 text-ink-primary'
                          : 'border-border-subtle bg-inset/60 text-ink-secondary hover:border-border-strong',
                      )}
                    >
                      <p className="text-xs font-semibold capitalize text-ink-primary">{r}</p>
                      <p className="mt-0.5 text-[11px] leading-snug text-ink-secondary">
                        {ROLE_DESCRIPTIONS[r]}
                      </p>
                    </button>
                  ))}
                </div>
              </fieldset>

              <div className="grid gap-4 sm:grid-cols-2">
                <div className="space-y-1.5">
                  <Label htmlFor="signin-email">Work Email (Synthetic)</Label>
                  <Input
                    id="signin-email"
                    name="email"
                    type="email"
                    autoComplete="username"
                    autoCapitalize="none"
                    spellCheck={false}
                    required
                    value={email}
                    onChange={(e) => {
                      setEmail(e.target.value);
                      if (errors.email) setErrors((p) => ({ ...p, email: '' }));
                    }}
                    aria-invalid={Boolean(errors.email)}
                    aria-describedby={errors.email ? 'signin-email-err' : undefined}
                  />
                  {errors.email && (
                    <p id="signin-email-err" className="text-xs text-rose-500" role="alert">
                      {errors.email}
                    </p>
                  )}
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="signin-role">Preview Role</Label>
                  <Select
                    id="signin-role"
                    name="role"
                    value={role}
                    onChange={(e) => selectPersonaPreset(e.target.value as UserRole)}
                  >
                    <option value="pentester">Pentester</option>
                    <option value="developer">Developer</option>
                    <option value="approver">Approver</option>
                    <option value="management">Management</option>
                    <option value="administrator">Administrator</option>
                  </Select>
                </div>
              </div>

              <div className="space-y-1.5">
                <div className="flex items-center justify-between">
                  <Label htmlFor="signin-passcode">Demo Passcode Placeholder</Label>
                  <span className="text-[11px] text-ink-muted">Discarded on submit — never stored</span>
                </div>
                <div className="relative">
                  <Input
                    id="signin-passcode"
                    name="demoPasscode"
                    type={showPasscode ? 'text' : 'password'}
                    autoComplete="current-password"
                    required
                    value={demoPasscode}
                    onChange={(e) => {
                      setDemoPasscode(e.target.value);
                      if (errors.demoPasscode) setErrors((p) => ({ ...p, demoPasscode: '' }));
                    }}
                    aria-invalid={Boolean(errors.demoPasscode)}
                    aria-describedby="signin-passcode-help"
                    className="pr-11"
                  />
                  <button
                    type="button"
                    aria-pressed={showPasscode}
                    aria-label={showPasscode ? 'Hide passcode' : 'Show passcode'}
                    onClick={() => setShowPasscode((v) => !v)}
                    className="absolute top-1/2 right-2.5 -translate-y-1/2 rounded p-1 text-ink-secondary hover:text-ink-primary cursor-pointer"
                  >
                    {showPasscode ? (
                      <EyeOff className="h-4 w-4" aria-hidden="true" />
                    ) : (
                      <Eye className="h-4 w-4" aria-hidden="true" />
                    )}
                  </button>
                </div>
                <p id="signin-passcode-help" className="text-[11px] text-ink-muted">
                  Enter any 6+ characters to preview the signed-in dashboard. Production FastAPI uses IdP/OIDC SSO.
                </p>
                {errors.demoPasscode && (
                  <p className="text-xs text-rose-500" role="alert">
                    {errors.demoPasscode}
                  </p>
                )}
              </div>

              <fieldset className="space-y-2">
                <legend className="text-xs font-semibold text-ink-secondary">
                  Initial Dashboard Experience Mode
                </legend>
                <div className="grid gap-2.5 sm:grid-cols-2">
                  <label
                    className={cn(
                      'flex items-start gap-2.5 rounded-lg border p-3 cursor-pointer',
                      mode === 'beginner'
                        ? 'border-cyber bg-cyan-500/10'
                        : 'border-border-subtle bg-inset/60',
                    )}
                  >
                    <input
                      type="radio"
                      name="workflowMode"
                      value="beginner"
                      checked={mode === 'beginner'}
                      onChange={() => setMode('beginner')}
                      className="mt-0.5"
                    />
                    <span className="space-y-0.5 text-xs">
                      <span className="flex items-center gap-1 font-semibold text-ink-primary">
                        <Sparkles className="h-3.5 w-3.5 text-cyber" aria-hidden="true" />
                        Guided (Beginner)
                      </span>
                      <span className="block text-[11px] text-ink-secondary">
                        Contextual OWASP tips, safe wizard presets, and clear terminology guidance.
                      </span>
                    </span>
                  </label>
                  <label
                    className={cn(
                      'flex items-start gap-2.5 rounded-lg border p-3 cursor-pointer',
                      mode === 'professional'
                        ? 'border-cyber bg-cyan-500/10'
                        : 'border-border-subtle bg-inset/60',
                    )}
                  >
                    <input
                      type="radio"
                      name="workflowMode"
                      value="professional"
                      checked={mode === 'professional'}
                      onChange={() => setMode('professional')}
                      className="mt-0.5"
                    />
                    <span className="space-y-0.5 text-xs">
                      <span className="flex items-center gap-1 font-semibold text-ink-primary">
                        <Terminal className="h-3.5 w-3.5 text-cyber" aria-hidden="true" />
                        Professional (Expert)
                      </span>
                      <span className="block text-[11px] text-ink-secondary">
                        Dense telemetry, raw rule IDs, CVSS v4.0 vectors, and JSON policy views.
                      </span>
                    </span>
                  </label>
                </div>
              </fieldset>

              <Button type="submit" size="lg" className="w-full">
                Enter VAPT Demonstration Dashboard
              </Button>
            </form>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
