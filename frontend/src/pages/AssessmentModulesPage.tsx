import { Link } from 'react-router-dom';
import { ArrowRight, CheckCircle2, Globe, Lock, ShieldCheck, Smartphone } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { PageHeader } from '@/components/shared/PageHeader';
import { GuidanceCallout } from '@/components/shared/StatePanels';

export function AssessmentModulesPage() {
  return (
    <div className="space-y-6">
      <PageHeader
        title="Assessment Module Selection"
        description="Launch authorized automated baseline triage for Web VAPT or Android VAPT through one consistent governance workflow. Network VAPT remains disabled as a future module."
      />

      <GuidanceCallout title="Choosing the right assessment module">
        Select <strong>Web VAPT</strong> for PHP, React, MERN, or REST/GraphQL applications, or <strong>Android VAPT</strong> for APK/AAB mobile builds. Every automated run produces unverified candidate findings that are triaged in Pentester Review before entering developer queues.
      </GuidanceCallout>

      <div className="grid gap-6 lg:grid-cols-3">
        {/* Web VAPT */}
        <Card className="flex flex-col border-cyan-500/35">
          <CardHeader>
            <div className="flex items-center justify-between">
              <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-cyan-500/15 text-cyan-600 dark:text-cyan-300">
                <Globe className="h-6 w-6" aria-hidden="true" />
              </div>
              <Badge className="border-emerald-500/45 bg-emerald-500/12 text-emerald-700 dark:text-emerald-300">
                Enabled · v1
              </Badge>
            </div>
            <CardTitle className="pt-2 text-lg">Web Application &amp; API VAPT</CardTitle>
            <CardDescription>
              OWASP WSTG v4.2 · OWASP API Top 10 (2023) · OWASP Top 10 (2025)
            </CardDescription>
          </CardHeader>
          <CardContent className="flex-1 space-y-3 text-xs text-ink-secondary">
            <p>
              Unified pipeline targeting PHP, React, and MERN stacks with strict scope-origin enforcement and isolated container execution.
            </p>
            <ul className="space-y-1.5" role="list">
              {[
                'OWASP Noir source-to-endpoint attack surface mapping',
                'Opengrep SAST (p/security-audit & stack rulesets)',
                'Trivy filesystem SCA dependency vulnerability scanning',
                'Gitleaks leak hygiene with mandatory --redact=100',
                'Isolated Colima Docker OWASP ZAP baseline (Internal network)',
              ].map((item) => (
                <li key={item} className="flex items-start gap-2">
                  <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-500" aria-hidden="true" />
                  <span>{item}</span>
                </li>
              ))}
            </ul>
          </CardContent>
          <CardFooter>
            <Link to="/assessments/web/new" className="w-full">
              <Button className="w-full">
                Start Web Assessment Wizard
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Button>
            </Link>
          </CardFooter>
        </Card>

        {/* Android VAPT */}
        <Card className="flex flex-col border-indigo-500/35">
          <CardHeader>
            <div className="flex items-center justify-between">
              <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-indigo-500/15 text-indigo-600 dark:text-indigo-300">
                <Smartphone className="h-6 w-6" aria-hidden="true" />
              </div>
              <Badge className="border-emerald-500/45 bg-emerald-500/12 text-emerald-700 dark:text-emerald-300">
                Enabled · v1
              </Badge>
            </div>
            <CardTitle className="pt-2 text-lg">Android Mobile VAPT</CardTitle>
            <CardDescription>
              OWASP MASVS-L1 / L2 / R · Mobile Top 10 · APK &amp; AAB Analysis
            </CardDescription>
          </CardHeader>
          <CardContent className="flex-1 space-y-3 text-xs text-ink-secondary">
            <p>
              Static manifest auditing, Kotlin/Java source verification, and optional isolated emulator runtime checks with honest obfuscation reporting.
            </p>
            <ul className="space-y-1.5" role="list">
              {[
                'Apktool AndroidManifest.xml & exported component audit',
                'JADX decompilation & first-party source line mapping',
                'MobSF Static + Opengrep Android MASVS rules',
                'Gradle dependency vulnerability & weak cipher detection',
                'Honest unavailable-source flagging for R8-obfuscated SDKs',
              ].map((item) => (
                <li key={item} className="flex items-start gap-2">
                  <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-500" aria-hidden="true" />
                  <span>{item}</span>
                </li>
              ))}
            </ul>
          </CardContent>
          <CardFooter>
            <Link to="/assessments/android/new" className="w-full">
              <Button variant="cyber" className="w-full">
                Start Android Assessment Wizard
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Button>
            </Link>
          </CardFooter>
        </Card>

        {/* Network VAPT — Intentionally Disabled Future Module */}
        <Card className="flex flex-col border-dashed opacity-75 bg-inset/60">
          <CardHeader>
            <div className="flex items-center justify-between">
              <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-elevated text-ink-muted">
                <Lock className="h-6 w-6" aria-hidden="true" />
              </div>
              <Badge className="border-dashed border-border-strong bg-elevated text-ink-muted">
                Disabled · Future Module
              </Badge>
            </div>
            <CardTitle className="pt-2 text-lg text-ink-secondary">Network &amp; Perimeter VAPT</CardTitle>
            <CardDescription>
              CIDR Discovery · Service Fingerprinting · Infrastructure Auditing
            </CardDescription>
          </CardHeader>
          <CardContent className="flex-1 space-y-3 text-xs text-ink-muted">
            <p>
              Network VAPT is scoped as a future phase and is intentionally disabled in this release to keep execution boundaries limited to authorized Web and Android targets.
            </p>
            <div className="rounded-lg border border-dashed border-border-strong bg-card/50 p-3 space-y-1">
              <p className="flex items-center gap-1.5 font-semibold text-ink-secondary">
                <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
                Platform Safety Policy
              </p>
              <p className="text-[11px] leading-relaxed">
                No network scanners, CIDR sweeps, or raw host probes can be scheduled or executed from this frontend.
              </p>
            </div>
          </CardContent>
          <CardFooter>
            <Button variant="outline" disabled aria-disabled="true" className="w-full">
              <Lock className="h-4 w-4" aria-hidden="true" />
              Disabled (Future Release)
            </Button>
          </CardFooter>
        </Card>
      </div>
    </div>
  );
}
