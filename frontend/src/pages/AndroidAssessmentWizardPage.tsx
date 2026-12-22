import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { AlertTriangle, ShieldCheck, Smartphone } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from '@/components/ui/card';
import { Input, Label, Select } from '@/components/ui/input';
import { PageHeader } from '@/components/shared/PageHeader';
import { ErrorState, GuidanceCallout, LoadingState } from '@/components/shared/StatePanels';
import { androidAssessmentWizardSchema, type AndroidAssessmentWizardValues } from '@/schemas/vapt';
import { vaptApi } from '@/services/api-client';
import { useAppStore } from '@/state/app-store';

export function AndroidAssessmentWizardPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { currentUser, workflowMode } = useAppStore();

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['engagements'],
    queryFn: () => vaptApi.listEngagements(),
  });

  const androidEngagements = (data?.data ?? []).filter((e) => e.modules.includes('android'));

  const [form, setForm] = useState<AndroidAssessmentWizardValues>({
    engagementId: androidEngagements[0]?.id ?? 'ENG-AND-01',
    profileMode: workflowMode,
    packageId: 'com.caretrack.patient.demo',
    artifactName: 'caretrack-patient-1.9.2-debug-demo.apk',
    targetSdk: 'API 35 (Android 15)',
    runManifestAnalysis: true,
    runJadxSourceMapping: true,
    runStaticRules: true,
    runDependencyCheck: true,
    runDynamicEmulatorLab: false,
    masvsProfile: 'MASVS-L2',
    authorizationConfirmed: false,
  });
  const [formError, setFormError] = useState<string | null>(null);

  const launchMutation = useMutation({
    mutationFn: (payload: AndroidAssessmentWizardValues) =>
      vaptApi.createAndroidAssessmentRun(payload, currentUser.name, currentUser.role),
    onSuccess: (env) => {
      queryClient.invalidateQueries({ queryKey: ['runs'] });
      queryClient.invalidateQueries({ queryKey: ['auditLogs'] });
      navigate(`/assessments/${env.data.id}`);
    },
    onError: (err) => {
      setFormError(err instanceof Error ? err.message : 'Unable to queue Android assessment.');
    },
  });

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const parsed = androidAssessmentWizardSchema.safeParse({
      ...form,
      profileMode: workflowMode,
    });
    if (!parsed.success) {
      setFormError(parsed.error.issues[0]?.message ?? 'Please check Android configuration fields.');
      return;
    }
    setFormError(null);
    launchMutation.mutate(parsed.data);
  };

  return (
    <div className="space-y-6 max-w-4xl">
      <PageHeader
        title="Android Assessment Wizard"
        description="Configure an authorized APK/AAB static & MASVS assessment with manifest extraction, JADX source reference mapping, and honest obfuscation/emulator coverage reporting."
        badge={
          <span className="inline-flex items-center gap-1 rounded-md border border-indigo-500/35 bg-indigo-500/10 px-2 py-0.5 text-xs font-medium text-indigo-800 dark:text-indigo-300">
            <Smartphone className="h-3.5 w-3.5" aria-hidden="true" />
            Android VAPT
          </span>
        }
      />

      <GuidanceCallout title="Static vs. Dynamic Android Coverage">
        Start with <strong>Static + Manifest + JADX Source Mapping</strong> (MASVS-L2). Notice that the isolated Android AVD emulator worker is currently offline awaiting approval <code>APR-2026-103</code>; enabling dynamic emulator checks will transparently report <strong>Partial Coverage</strong> rather than simulating a pass.
      </GuidanceCallout>

      {isLoading && <LoadingState label="Loading authorized Android engagements..." />}
      {error && (
        <ErrorState
          message={error instanceof Error ? error.message : 'Failed to load Android engagements.'}
          onRetry={() => refetch()}
        />
      )}

      {!isLoading && !error && (
        <form onSubmit={handleSubmit} noValidate>
          <Card>
            <CardHeader>
              <CardTitle>Android Artifact &amp; OWASP MASVS Configuration</CardTitle>
              <CardDescription>
                Synthetic demonstration queue only — no real APK binaries are uploaded or decompiled in the browser.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-5">
              {formError && (
                <p role="alert" className="rounded-lg border border-rose-500/45 bg-rose-500/10 px-3 py-2 text-xs text-rose-600 dark:text-rose-300">
                  {formError}
                </p>
              )}

              <div className="grid gap-4 sm:grid-cols-2">
                <div className="space-y-1.5">
                  <Label htmlFor="and-eng">Authorized Android Engagement *</Label>
                  <Select
                    id="and-eng"
                    value={form.engagementId}
                    onChange={(e) => setForm({ ...form, engagementId: e.target.value })}
                  >
                    {androidEngagements.map((e) => (
                      <option key={e.id} value={e.id}>
                        {e.id} — {e.application}
                      </option>
                    ))}
                  </Select>
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="and-pkg">Android Package ID *</Label>
                  <Input
                    id="and-pkg"
                    value={form.packageId}
                    onChange={(e) => setForm({ ...form, packageId: e.target.value })}
                    className="font-mono text-xs"
                  />
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="and-art">Registered APK / AAB Artifact Name *</Label>
                  <Input
                    id="and-art"
                    value={form.artifactName}
                    onChange={(e) => setForm({ ...form, artifactName: e.target.value })}
                    className="font-mono text-xs"
                  />
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="and-sdk">Target SDK / API Level</Label>
                  <Input
                    id="and-sdk"
                    value={form.targetSdk}
                    onChange={(e) => setForm({ ...form, targetSdk: e.target.value })}
                  />
                </div>

                <div className="space-y-1.5 sm:col-span-2">
                  <Label htmlFor="and-masvs">OWASP MASVS Verification Profile</Label>
                  <Select
                    id="and-masvs"
                    value={form.masvsProfile}
                    onChange={(e) =>
                      setForm({
                        ...form,
                        masvsProfile: e.target.value as AndroidAssessmentWizardValues['masvsProfile'],
                      })
                    }
                  >
                    <option value="MASVS-L1">MASVS-L1 — Standard Mobile Security Baseline</option>
                    <option value="MASVS-L2">MASVS-L2 — Defense-in-Depth (Healthcare / FinTech)</option>
                    <option value="MASVS-R">MASVS-R — Resilience &amp; Anti-Tampering Checks</option>
                  </Select>
                </div>
              </div>

              <fieldset className="space-y-2">
                <legend className="text-xs font-semibold text-ink-secondary">Android Analysis Stages</legend>
                <div className="grid gap-2.5 sm:grid-cols-2">
                  {[
                    { key: 'runManifestAnalysis', label: 'Apktool — Manifest & Exported Components' },
                    { key: 'runJadxSourceMapping', label: 'JADX — Decompilation & Source Reference Mapping' },
                    { key: 'runStaticRules', label: 'MobSF Static + Opengrep Android MASVS Rules' },
                    { key: 'runDependencyCheck', label: 'Trivy — Gradle Dependency & SDK Advisories' },
                    {
                      key: 'runDynamicEmulatorLab',
                      label: 'Isolated AVD Emulator Harness (Currently Offline — Partial Result)',
                    },
                  ].map((item) => (
                    <label
                      key={item.key}
                      className="flex items-center gap-2.5 rounded-lg border border-border-subtle bg-elevated/50 px-3 py-2.5 text-xs cursor-pointer"
                    >
                      <input
                        type="checkbox"
                        checked={form[item.key as keyof AndroidAssessmentWizardValues] as boolean}
                        onChange={(e) => setForm({ ...form, [item.key]: e.target.checked })}
                      />
                      <span className="text-ink-primary">{item.label}</span>
                    </label>
                  ))}
                </div>
              </fieldset>

              {form.runDynamicEmulatorLab && (
                <div className="flex items-start gap-2.5 rounded-xl border border-amber-500/45 bg-amber-500/10 p-3 text-xs text-amber-900 dark:text-amber-200">
                  <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                  <p>
                    <strong>Honest Availability Notice:</strong> The isolated Android AVD emulator worker is currently offline. Queueing with Dynamic Emulator enabled will produce a <strong>Partial Coverage</strong> state until approval <code>APR-2026-103</code> activates the worker.
                  </p>
                </div>
              )}

              <label className="flex items-start gap-2.5 rounded-xl border border-border-subtle bg-inset p-3.5 text-xs cursor-pointer">
                <input
                  type="checkbox"
                  checked={form.authorizationConfirmed}
                  onChange={(e) => setForm({ ...form, authorizationConfirmed: e.target.checked })}
                  className="mt-0.5"
                />
                <span className="text-ink-primary">
                  I confirm written authorization for package <code className="font-mono">{form.packageId}</code> and understand this demo frontend queues synthetic progress without executing mobile scanners.
                </span>
              </label>
            </CardContent>
            <CardFooter>
              <Link to="/assessments/new">
                <Button variant="outline">Back to Modules</Button>
              </Link>
              <Button type="submit" disabled={launchMutation.isPending}>
                <ShieldCheck className="h-4 w-4" aria-hidden="true" />
                {launchMutation.isPending ? 'Queueing Demo Run...' : 'Queue Android Assessment Run (Demo)'}
              </Button>
            </CardFooter>
          </Card>
        </form>
      )}
    </div>
  );
}
