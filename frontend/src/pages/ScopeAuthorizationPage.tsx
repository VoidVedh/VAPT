import { useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { CheckCircle2, FileWarning, ShieldAlert, ShieldCheck } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Input, Label, Select, Textarea } from '@/components/ui/input';
import { PageHeader } from '@/components/shared/PageHeader';
import { ErrorState, GuidanceCallout, LoadingState } from '@/components/shared/StatePanels';
import { scopePolicySchema } from '@/schemas/vapt';
import { vaptApi } from '@/services/api-client';
import { useAppStore } from '@/state/app-store';
import type { EngagementEnvironment } from '@/types/domain';
import { formatDateTime } from '@/utils/helpers';

const AVAILABLE_MODES = [
  { id: 'source_sast', label: 'Source SAST (Opengrep)' },
  { id: 'sca_dependencies', label: 'Dependency SCA (Trivy)' },
  { id: 'api_discovery', label: 'API Surface Discovery (Noir)' },
  { id: 'dast_baseline_isolated', label: 'Isolated ZAP DAST Baseline' },
  { id: 'manual_api_bruno', label: 'Manual API Assertions (Bruno)' },
  { id: 'android_manifest', label: 'Android Manifest & Component Audit' },
  { id: 'android_static_sast', label: 'Android Static MASVS SAST' },
  { id: 'android_jadx_mapping', label: 'JADX Source Mapping' },
];

export function ScopeAuthorizationPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const queryClient = useQueryClient();
  const { currentUser, workflowMode } = useAppStore();

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['engagements'],
    queryFn: () => vaptApi.listEngagements(),
  });

  const engagements = data?.data ?? [];
  const requestedId = searchParams.get('engagement');
  const selected = engagements.find((e) => e.id === requestedId) ?? engagements[0] ?? null;

  const [environment, setEnvironment] = useState<EngagementEnvironment>('staging');
  const [approvalReference, setApprovalReference] = useState('');
  const [expiresAt, setExpiresAt] = useState('');
  const [originsText, setOriginsText] = useState('');
  const [excludedText, setExcludedText] = useState('');
  const [modes, setModes] = useState<string[]>([]);
  const [allowRedirects, setAllowRedirects] = useState(false);
  const [validationError, setValidationError] = useState<string | null>(null);
  const [savedBanner, setSavedBanner] = useState<string | null>(null);

  useEffect(() => {
    if (!selected) return;
    setEnvironment(selected.scopePolicy.environment);
    setApprovalReference(selected.scopePolicy.authorization.approvalReference);
    setExpiresAt((selected.scopePolicy.authorization.expiresAt ?? '').slice(0, 10));
    setOriginsText(selected.scopePolicy.allowedOrigins.join('\n'));
    setExcludedText(selected.scopePolicy.excludedPaths.join('\n'));
    setModes(selected.scopePolicy.allowedAssessmentModes);
    setAllowRedirects(selected.scopePolicy.allowCrossOriginRedirects);
    setValidationError(null);
    setSavedBanner(null);
  }, [selected]);

  const updateMutation = useMutation({
    mutationFn: () => {
      if (!selected) throw new Error('No engagement selected');
      const allowedOrigins = originsText.split('\n').map((s) => s.trim()).filter(Boolean);
      const excludedPaths = excludedText.split('\n').map((s) => s.trim()).filter(Boolean);
      const check = scopePolicySchema.safeParse({
        engagementId: selected.id,
        environment,
        approvalReference,
        expiresAt,
        allowedOrigins,
        excludedPaths,
        allowedAssessmentModes: modes,
        allowCrossOriginRedirects: allowRedirects,
      });
      if (!check.success) {
        throw new Error(check.error.issues[0]?.message ?? 'Invalid scope policy.');
      }
      return vaptApi.updateScopePolicy(
        selected.id,
        {
          environment,
          approvalReference,
          expiresAt: `${expiresAt}T23:59:00Z`,
          allowedOrigins,
          excludedPaths,
          allowedAssessmentModes: modes,
          allowCrossOriginRedirects: allowRedirects,
        },
        currentUser.name,
        currentUser.role,
      );
    },
    onSuccess: () => {
      setValidationError(null);
      setSavedBanner('Scope policy saved to demonstration API store and recorded in Audit Logs.');
      queryClient.invalidateQueries({ queryKey: ['engagements'] });
      queryClient.invalidateQueries({ queryKey: ['auditLogs'] });
    },
    onError: (err) => {
      setSavedBanner(null);
      setValidationError(err instanceof Error ? err.message : 'Validation failed.');
    },
  });

  const toggleMode = (modeId: string) => {
    setModes((prev) =>
      prev.includes(modeId) ? prev.filter((m) => m !== modeId) : [...prev, modeId],
    );
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Scope & Authorization Policy"
        description="Enforce allowed origins, excluded paths, Android package boundaries, and written authorization expiry aligned with 00-governance/scope.example.json."
        actions={
          <Link to="/approvals">
            <Button variant="outline" size="sm">Open Approval Center</Button>
          </Link>
        }
      />

      <GuidanceCallout title="Why strict scope policies matter">
        The backend refuses to run automated scanners or promote findings against any host outside <code>allowed_origins</code> or any engagement whose written authorization has expired or lacks sign-off.
      </GuidanceCallout>

      {isLoading && <LoadingState label="Loading scope policies..." />}
      {error && (
        <ErrorState
          message={error instanceof Error ? error.message : 'Failed to load scope policies.'}
          onRetry={() => refetch()}
        />
      )}

      {!isLoading && !error && selected && (
        <div className="grid gap-6 xl:grid-cols-5">
          {/* Policy Editor */}
          <Card className="xl:col-span-3">
            <CardHeader>
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <CardTitle>Engagement Scope Policy</CardTitle>
                  <CardDescription>Select an engagement to inspect or update its authorized boundaries.</CardDescription>
                </div>
                <Select
                  aria-label="Select engagement for scope policy"
                  value={selected.id}
                  onChange={(e) => setSearchParams({ engagement: e.target.value })}
                  className="w-64"
                >
                  {engagements.map((e) => (
                    <option key={e.id} value={e.id}>
                      {e.id} — {e.application}
                    </option>
                  ))}
                </Select>
              </div>
            </CardHeader>
            <CardContent className="space-y-4">
              {validationError && (
                <p role="alert" className="rounded-lg border border-rose-500/45 bg-rose-500/10 px-3 py-2 text-xs text-rose-600 dark:text-rose-300">
                  {validationError}
                </p>
              )}
              {savedBanner && (
                <p role="status" className="rounded-lg border border-emerald-500/45 bg-emerald-500/10 px-3 py-2 text-xs text-emerald-700 dark:text-emerald-300">
                  {savedBanner}
                </p>
              )}

              <div className="grid gap-4 sm:grid-cols-3">
                <div className="space-y-1.5">
                  <Label htmlFor="scope-env">Environment</Label>
                  <Select
                    id="scope-env"
                    value={environment}
                    onChange={(e) => setEnvironment(e.target.value as EngagementEnvironment)}
                  >
                    <option value="lab">lab</option>
                    <option value="staging">staging</option>
                    <option value="pre-production">pre-production</option>
                    <option value="production-readonly">production-readonly</option>
                  </Select>
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="scope-ref">Approval Reference</Label>
                  <Input
                    id="scope-ref"
                    value={approvalReference}
                    onChange={(e) => setApprovalReference(e.target.value)}
                    className="font-mono"
                  />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="scope-exp">Authorization Expiry</Label>
                  <Input
                    id="scope-exp"
                    type="date"
                    value={expiresAt}
                    onChange={(e) => setExpiresAt(e.target.value)}
                  />
                </div>
              </div>

              <div className="grid gap-4 sm:grid-cols-2">
                <div className="space-y-1.5">
                  <Label htmlFor="scope-origins">Allowed Origins (1 per line)</Label>
                  <Textarea
                    id="scope-origins"
                    value={originsText}
                    onChange={(e) => setOriginsText(e.target.value)}
                    className="font-mono text-xs"
                  />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="scope-excluded">Excluded Paths (never scanned)</Label>
                  <Textarea
                    id="scope-excluded"
                    value={excludedText}
                    onChange={(e) => setExcludedText(e.target.value)}
                    className="font-mono text-xs"
                  />
                </div>
              </div>

              <fieldset className="space-y-2">
                <legend className="text-xs font-semibold text-ink-secondary">
                  Authorized Assessment Modes
                </legend>
                <div className="grid gap-2 sm:grid-cols-2">
                  {AVAILABLE_MODES.map((m) => (
                    <label
                      key={m.id}
                      className="flex items-center gap-2 rounded-lg border border-border-subtle bg-elevated/50 px-3 py-2 text-xs cursor-pointer"
                    >
                      <input
                        type="checkbox"
                        checked={modes.includes(m.id)}
                        onChange={() => toggleMode(m.id)}
                      />
                      <span>{m.label}</span>
                    </label>
                  ))}
                </div>
              </fieldset>

              <label className="inline-flex items-center gap-2 text-xs text-ink-secondary cursor-pointer">
                <input
                  type="checkbox"
                  checked={allowRedirects}
                  onChange={(e) => setAllowRedirects(e.target.checked)}
                />
                <span>Allow cross-origin redirects (`allow_cross_origin_redirects`)</span>
              </label>

              <div className="pt-2">
                <Button onClick={() => updateMutation.mutate()} disabled={updateMutation.isPending}>
                  {updateMutation.isPending ? 'Saving Policy...' : 'Save Scope Policy'}
                </Button>
              </div>
            </CardContent>
          </Card>

          {/* Right Status + Schema JSON Preview */}
          <div className="xl:col-span-2 space-y-4">
            <Card>
              <CardHeader>
                <CardTitle>Authorization &amp; Source Verification</CardTitle>
              </CardHeader>
              <CardContent className="space-y-3 text-xs">
                <div className="flex items-center justify-between">
                  <span className="text-ink-secondary">Approval State</span>
                  {selected.scopePolicy.authorization.approved ? (
                    <Badge className="border-emerald-500/45 bg-emerald-500/12 text-emerald-700 dark:text-emerald-300">
                      <ShieldCheck className="h-3 w-3" aria-hidden="true" />
                      Approved
                    </Badge>
                  ) : (
                    <Badge className="border-amber-500/45 bg-amber-500/12 text-amber-800 dark:text-amber-300">
                      <ShieldAlert className="h-3 w-3" aria-hidden="true" />
                      {selected.scopePolicy.authorization.status.replace('_', ' ')}
                    </Badge>
                  )}
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-ink-secondary">Signed By</span>
                  <span className="font-medium text-ink-primary">
                    {selected.scopePolicy.authorization.approverName ?? 'Pending Approver'}
                  </span>
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-ink-secondary">Approved At</span>
                  <span className="font-mono text-[11px] text-ink-primary">
                    {formatDateTime(selected.scopePolicy.authorization.approvedAt)}
                  </span>
                </div>

                <div className="border-t border-border-subtle pt-3 space-y-1.5">
                  <div className="flex items-center justify-between">
                    <span className="text-ink-secondary">Source Snapshot</span>
                    {selected.scopePolicy.sourceSnapshotStatus === 'verified_available' ? (
                      <Badge className="border-emerald-500/40 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300">
                        <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
                        Backend Verified
                      </Badge>
                    ) : (
                      <Badge className="border-dashed border-amber-500/45 bg-amber-500/10 text-amber-800 dark:text-amber-300">
                        <FileWarning className="h-3 w-3" aria-hidden="true" />
                        {selected.scopePolicy.sourceSnapshotStatus.replace('_', ' ')}
                      </Badge>
                    )}
                  </div>
                  <p className="text-[11px] leading-relaxed text-ink-secondary">
                    {selected.scopePolicy.sourceSnapshotNote}
                  </p>
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>
                  {workflowMode === 'professional' ? 'scope.json Policy Payload' : 'Machine-Readable Policy Preview'}
                </CardTitle>
                <CardDescription>Matches <code>00-governance/scope.example.json</code> schema v1.</CardDescription>
              </CardHeader>
              <CardContent>
                <pre className="max-h-72 overflow-auto rounded-lg border border-border-subtle bg-inset p-3 font-mono text-[11px] leading-relaxed text-ink-primary">
                  {JSON.stringify(
                    {
                      schema_version: 1,
                      engagement_id: selected.id,
                      environment,
                      authorization: {
                        approved: selected.scopePolicy.authorization.approved,
                        approval_reference: approvalReference,
                        expires_at: expiresAt ? `${expiresAt}T23:59:00Z` : null,
                      },
                      allowed_origins: originsText.split('\n').map((s) => s.trim()).filter(Boolean),
                      allowed_assessment_modes: modes,
                      allow_cross_origin_redirects: allowRedirects,
                    },
                    null,
                    2,
                  )}
                </pre>
              </CardContent>
            </Card>
          </div>
        </div>
      )}
    </div>
  );
}
