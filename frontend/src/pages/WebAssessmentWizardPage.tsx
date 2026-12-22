import { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { AlertTriangle, FlaskConical, Globe, ShieldCheck } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from '@/components/ui/card';
import { Input, Label, Select } from '@/components/ui/input';
import { PageHeader } from '@/components/shared/PageHeader';
import { ErrorState, GuidanceCallout, LoadingState } from '@/components/shared/StatePanels';
import { webAssessmentWizardSchema, type WebAssessmentWizardValues } from '@/schemas/vapt';
import { vaptApi } from '@/services/api-client';
import { useAppStore } from '@/state/app-store';

export function WebAssessmentWizardPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { currentUser, workflowMode } = useAppStore();

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['engagements'],
    queryFn: () => vaptApi.listEngagements(),
  });

  const webEngagements = (data?.data ?? []).filter((e) => e.modules.includes('web'));

  const [form, setForm] = useState<WebAssessmentWizardValues>({
    engagementId: 'ENG-WEB-01',
    profileMode: workflowMode,
    targetOrigin: 'https://staging-finledger.internal.example',
    sourceSnapshotRef: 'commit:9a4f21c (staging-verified)',
    runNoirDiscovery: true,
    runOpengrepSast: true,
    runTrivySca: true,
    runLeakDetection: true,
    runIsolatedZapBaseline: true,
    sastRulesetProfile: 'p/security-audit',
    authorizationConfirmed: false,
  });
  const [formError, setFormError] = useState<string | null>(null);

  const selectedEng = webEngagements.find((e) => e.id === form.engagementId) ?? webEngagements[0];

  useEffect(() => {
    setForm((p) => ({ ...p, profileMode: workflowMode }));
  }, [workflowMode]);

  useEffect(() => {
    if (selectedEng) {
      setForm((p) => ({
        ...p,
        engagementId: selectedEng.id,
        targetOrigin: selectedEng.scopePolicy.allowedOrigins[0] ?? p.targetOrigin,
      }));
    }
  }, [selectedEng]);

  const launchMutation = useMutation({
    mutationFn: (payload: WebAssessmentWizardValues) =>
      vaptApi.createWebAssessmentRun(payload, currentUser.name, currentUser.role),
    onSuccess: (env) => {
      queryClient.invalidateQueries({ queryKey: ['runs'] });
      queryClient.invalidateQueries({ queryKey: ['auditLogs'] });
      navigate(`/assessments/${env.data.id}`);
    },
    onError: (err) => {
      setFormError(err instanceof Error ? err.message : 'Unable to queue Web VAPT run.');
    },
  });

  const applyBeginnerPreset = (kind: 'source_only' | 'full_staging') => {
    setForm((p) => ({
      ...p,
      runNoirDiscovery: true,
      runOpengrepSast: true,
      runTrivySca: true,
      runLeakDetection: true,
      runIsolatedZapBaseline: kind === 'full_staging',
      sastRulesetProfile: kind === 'source_only' ? 'p/security-audit' : 'owasp-php-react',
    }));
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const parsed = webAssessmentWizardSchema.safeParse(form);
    if (!parsed.success) {
      setFormError(parsed.error.issues[0]?.message ?? 'Check form fields.');
      return;
    }
    setFormError(null);
    launchMutation.mutate(parsed.data);
  };

  return (
    <div className="space-y-6 max-w-4xl">
      <PageHeader
        title="Web Assessment Wizard"
        description="Configure an authorized Web Application & API assessment (Noir, Opengrep, Trivy, redacted Gitleaks, and isolated ZAP container baseline)."
        badge={
          <span className="inline-flex items-center gap-1 rounded-md border border-cyan-500/35 bg-cyan-500/10 px-2 py-0.5 text-xs font-medium text-cyan-800 dark:text-cyan-300">
            <Globe className="h-3.5 w-3.5" aria-hidden="true" />
            Web VAPT
          </span>
        }
      />

      <GuidanceCallout title="Recommended starter profile">
        If this is your first run against a PHP or React/MERN target, start with <strong>Safe Source-Only Baseline</strong> (Noir + Opengrep + Trivy + Redacted Gitleaks). Enable <strong>Isolated ZAP Baseline</strong> only on approved lab or staging targets.
      </GuidanceCallout>

      {isLoading && <LoadingState label="Loading authorized Web engagements..." />}
      {error && (
        <ErrorState
          message={error instanceof Error ? error.message : 'Failed to load Web engagements.'}
          onRetry={() => refetch()}
        />
      )}

      {!isLoading && !error && (
        <form onSubmit={handleSubmit} noValidate>
          <Card>
            <CardHeader>
              <CardTitle>Target &amp; Scanner Configuration</CardTitle>
              <CardDescription>
                Demonstration mode queues a synthetic run object in the mock FastAPI layer — no live scanners execute in the browser.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-5">
              {selectedEng && !selectedEng.scopePolicy.authorization.approved && (
                <div
                  role="alert"
                  className="flex items-start gap-3 rounded-xl border border-rose-500/45 bg-rose-500/10 p-3.5 text-xs text-rose-800 dark:text-rose-200"
                >
                  <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                  <div className="space-y-1">
                    <p className="font-semibold">Scope Authorization Blocked ({selectedEng.id})</p>
                    <p>
                      This engagement does not yet have written approval. Attempting to launch will be blocked by policy until approved in{' '}
                      <Link to="/approvals" className="underline font-semibold">Approval Center</Link>.
                    </p>
                  </div>
                </div>
              )}

              {formError && (
                <p role="alert" className="rounded-lg border border-rose-500/45 bg-rose-500/10 px-3 py-2 text-xs text-rose-600 dark:text-rose-300">
                  {formError}
                </p>
              )}

              <div className="flex flex-wrap gap-2">
                <Button variant="cyber" size="sm" onClick={() => applyBeginnerPreset('source_only')}>
                  Guided Preset: Safe Source-Only Baseline
                </Button>
                <Button variant="cyber" size="sm" onClick={() => applyBeginnerPreset('full_staging')}>
                  Guided Preset: Staging Source + Isolated ZAP
                </Button>
              </div>

              <div className="grid gap-4 sm:grid-cols-2">
                <div className="space-y-1.5">
                  <Label htmlFor="web-eng">Authorized Engagement *</Label>
                  <Select
                    id="web-eng"
                    value={form.engagementId}
                    onChange={(e) => setForm({ ...form, engagementId: e.target.value })}
                  >
                    {webEngagements.map((e) => (
                      <option key={e.id} value={e.id}>
                        {e.id} — {e.application} ({e.authorizationStatus})
                      </option>
                    ))}
                  </Select>
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="web-origin">Target Origin (Must match scope policy) *</Label>
                  <Input
                    id="web-origin"
                    value={form.targetOrigin}
                    onChange={(e) => setForm({ ...form, targetOrigin: e.target.value })}
                    className="font-mono text-xs"
                  />
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="web-snap">Backend Source Snapshot Reference *</Label>
                  <Input
                    id="web-snap"
                    value={form.sourceSnapshotRef}
                    onChange={(e) => setForm({ ...form, sourceSnapshotRef: e.target.value })}
                    className="font-mono text-xs"
                  />
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="web-ruleset">Opengrep SAST Ruleset Profile</Label>
                  <Select
                    id="web-ruleset"
                    value={form.sastRulesetProfile}
                    onChange={(e) =>
                      setForm({
                        ...form,
                        sastRulesetProfile: e.target.value as WebAssessmentWizardValues['sastRulesetProfile'],
                      })
                    }
                  >
                    <option value="p/security-audit">p/security-audit (Baseline Default)</option>
                    <option value="owasp-php-react">owasp-php-react (PHP + React/MERN Pack)</option>
                    <option value="strict-asvs-l2">strict-asvs-l2 (Professional Deep Audit)</option>
                  </Select>
                </div>
              </div>

              <fieldset className="space-y-2">
                <legend className="text-xs font-semibold text-ink-secondary">
                  Pipeline Stages (No arbitrary CLI arguments permitted)
                </legend>
                <div className="grid gap-2.5 sm:grid-cols-2">
                  {[
                    { key: 'runNoirDiscovery', label: 'OWASP Noir — API Endpoint Discovery' },
                    { key: 'runOpengrepSast', label: 'Opengrep — Static Code Analysis (SAST)' },
                    { key: 'runTrivySca', label: 'Trivy — Dependency Vulnerability Scan (SCA)' },
                    { key: 'runLeakDetection', label: 'Gitleaks — Hardcoded Token Hygiene (--redact=100)' },
                    { key: 'runIsolatedZapBaseline', label: 'OWASP ZAP — Isolated Docker Baseline (vapt-lab)' },
                  ].map((item) => (
                    <label
                      key={item.key}
                      className="flex items-center gap-2.5 rounded-lg border border-border-subtle bg-elevated/50 px-3 py-2.5 text-xs cursor-pointer"
                    >
                      <input
                        type="checkbox"
                        checked={form[item.key as keyof WebAssessmentWizardValues] as boolean}
                        onChange={(e) =>
                          setForm({ ...form, [item.key]: e.target.checked })
                        }
                      />
                      <span className="text-ink-primary">{item.label}</span>
                    </label>
                  ))}
                </div>
              </fieldset>

              <div className="rounded-xl border border-amber-500/35 bg-amber-500/8 p-3.5 text-xs space-y-2">
                <div className="flex items-center gap-2 font-semibold text-amber-900 dark:text-amber-200">
                  <FlaskConical className="h-4 w-4 shrink-0" aria-hidden="true" />
                  <span>Authorization &amp; Demonstration Boundary Confirmation</span>
                </div>
                <label className="flex items-start gap-2.5 cursor-pointer text-ink-primary">
                  <input
                    type="checkbox"
                    checked={form.authorizationConfirmed}
                    onChange={(e) => setForm({ ...form, authorizationConfirmed: e.target.checked })}
                    className="mt-0.5"
                  />
                  <span>
                    I confirm written authorization exists for the selected engagement scope, understand automated outputs are unverified candidates only, and acknowledge this frontend queues a synthetic demonstration run.
                  </span>
                </label>
              </div>
            </CardContent>
            <CardFooter>
              <Link to="/assessments/new">
                <Button variant="outline">Back to Modules</Button>
              </Link>
              <Button type="submit" disabled={launchMutation.isPending}>
                <ShieldCheck className="h-4 w-4" aria-hidden="true" />
                {launchMutation.isPending ? 'Queueing Demo Run...' : 'Queue Web Assessment Run (Demo)'}
              </Button>
            </CardFooter>
          </Card>
        </form>
      )}
    </div>
  );
}
