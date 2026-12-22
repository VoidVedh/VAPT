import { useEffect, useMemo, useRef, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import Editor, { type OnMount } from '@monaco-editor/react';
import type * as Monaco from 'monaco-editor';
import { AlertTriangle, Code2, FileCode2, ShieldCheck } from 'lucide-react';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge, ModuleBadge, SeverityBadge, ValidationClassBadge } from '@/components/ui/badge';
import { Select } from '@/components/ui/input';
import { PageHeader } from '@/components/shared/PageHeader';
import {
  EmptyState,
  ErrorState,
  GuidanceCallout,
  LoadingState,
  PartialCoverageBanner,
} from '@/components/shared/StatePanels';
import { ensureLocalMonacoConfigured } from '@/utils/monaco-setup';
import { vaptApi } from '@/services/api-client';
import { useAppStore } from '@/state/app-store';
import { cn, formatDateTime } from '@/utils/helpers';

ensureLocalMonacoConfigured();

export function SourceExplorerPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const { resolvedTheme } = useAppStore();

  const engagementsQ = useQuery({
    queryKey: ['engagements'],
    queryFn: () => vaptApi.listEngagements(),
  });
  const filesQ = useQuery({
    queryKey: ['sourceFiles'],
    queryFn: () => vaptApi.listSourceFiles(),
  });
  const findingsQ = useQuery({
    queryKey: ['findings'],
    queryFn: () => vaptApi.listFindings(),
  });

  const engagements = useMemo(() => engagementsQ.data?.data ?? [], [engagementsQ.data]);
  const allFiles = useMemo(() => filesQ.data?.data ?? [], [filesQ.data]);
  const findings = useMemo(() => findingsQ.data?.data ?? [], [findingsQ.data]);

  const paramEng = searchParams.get('engagement');
  const paramFile = searchParams.get('file');
  const paramLine = Number(searchParams.get('line') ?? '0') || null;
  const paramFinding = searchParams.get('finding');

  const [selectedEngId, setSelectedEngId] = useState<string>(paramEng ?? 'ENG-WEB-01');
  const engagement = engagements.find((e) => e.id === selectedEngId) ?? engagements[0];
  const engagementFiles = allFiles.filter((f) => f.engagementId === selectedEngId);

  const activeFile =
    engagementFiles.find((f) => f.path === paramFile) ?? engagementFiles[0] ?? null;

  const editorRef = useRef<Monaco.editor.IStandaloneCodeEditor | null>(null);
  const monacoRef = useRef<typeof Monaco | null>(null);
  const decorationsRef = useRef<Monaco.editor.IEditorDecorationsCollection | null>(null);

  useEffect(() => {
    if (paramEng && paramEng !== selectedEngId) {
      setSelectedEngId(paramEng);
    }
  }, [paramEng, selectedEngId]);

  const applyHighlights = (
    editor: Monaco.editor.IStandaloneCodeEditor,
    monacoInstance: typeof Monaco,
    lines: number[],
    focusLine: number | null,
  ) => {
    decorationsRef.current?.clear();
    const targets = focusLine ? Array.from(new Set([...lines, focusLine])) : lines;
    decorationsRef.current = editor.createDecorationsCollection(
      targets.map((line) => ({
        range: new monacoInstance.Range(line, 1, line, 1),
        options: {
          isWholeLine: true,
          className: 'vapt-vulnerable-line',
          glyphMarginClassName: 'vapt-vulnerable-glyph',
        },
      })),
    );
    const scrollTarget = focusLine ?? lines[0];
    if (scrollTarget) {
      editor.revealLineInCenter(scrollTarget);
      editor.setPosition({ lineNumber: scrollTarget, column: 1 });
    }
  };

  const handleEditorMount: OnMount = (editor, monacoInstance) => {
    editorRef.current = editor;
    monacoRef.current = monacoInstance;
    if (activeFile) {
      applyHighlights(editor, monacoInstance, activeFile.highlightLines, paramLine);
    }
  };

  useEffect(() => {
    if (editorRef.current && monacoRef.current && activeFile) {
      applyHighlights(editorRef.current, monacoRef.current, activeFile.highlightLines, paramLine);
    }
  }, [activeFile, paramLine]);

  const linkedFindings = useMemo(() => {
    if (!activeFile) return [];
    return findings.filter((f) => activeFile.linkedFindingIds.includes(f.id));
  }, [activeFile, findings]);

  const isLoading = engagementsQ.isLoading || filesQ.isLoading || findingsQ.isLoading;
  const error = engagementsQ.error || filesQ.error || findingsQ.error;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Source Explorer"
        description="Read-only Monaco Editor inspecting backend-verified Web (PHP/React/MERN) and Android (Manifest/Kotlin) snapshots with exact vulnerable line highlights."
        actions={
          <Select
            aria-label="Select engagement source snapshot"
            value={selectedEngId}
            onChange={(e) => {
              setSelectedEngId(e.target.value);
              setSearchParams({ engagement: e.target.value });
            }}
            className="w-72"
          >
            {engagements.map((e) => (
              <option key={e.id} value={e.id}>
                {e.id} — {e.application} ({e.scopePolicy.sourceSnapshotStatus.replace('_', ' ')})
              </option>
            ))}
          </Select>
        }
      />

      <GuidanceCallout title="Verified vs. Unavailable Source Snapshots">
        Select <strong>ENG-WEB-03</strong> in the dropdown above to see how the platform honestly reports an unavailable source archive instead of fabricating code links. Select <strong>ENG-AND-01</strong> to inspect Android <code>AndroidManifest.xml</code> and Kotlin sources.
      </GuidanceCallout>

      {isLoading && <LoadingState label="Loading verified source snapshot tree..." />}
      {error && (
        <ErrorState
          message={error instanceof Error ? error.message : 'Unable to load source explorer.'}
          onRetry={() => {
            engagementsQ.refetch();
            filesQ.refetch();
          }}
        />
      )}

      {!isLoading && !error && engagement && engagementFiles.length === 0 && (
        <div className="space-y-4">
          <PartialCoverageBanner
            variant="warning"
            title={`Source Snapshot Unavailable for ${engagement.id}`}
            detail={engagement.scopePolicy.sourceSnapshotNote}
          />
          <EmptyState
            title="No backend-verified source files available for this engagement"
            description="The backend ingestion worker has not verified a source archive or decompiled APK snapshot for this engagement yet. Source references remain unavailable until snapshot verification succeeds."
          />
        </div>
      )}

      {!isLoading && !error && activeFile && (
        <>
          {engagement?.scopePolicy.sourceSnapshotStatus === 'partial_decompiled' && (
            <PartialCoverageBanner
              title="Partial Source Coverage (Android Decompilation)"
              detail={engagement.scopePolicy.sourceSnapshotNote}
            />
          )}

          <div className="grid gap-5 xl:grid-cols-12">
            {/* Left File Tree */}
            <Card className="xl:col-span-3">
              <CardHeader>
                <CardTitle className="text-sm">Verified Snapshot Files</CardTitle>
                <CardDescription>Synthetic read-only repository view.</CardDescription>
              </CardHeader>
              <CardContent className="space-y-1.5">
                {engagementFiles.map((file) => {
                  const isSelected = file.id === activeFile.id;
                  return (
                    <button
                      key={file.id}
                      type="button"
                      onClick={() =>
                        setSearchParams({
                          engagement: selectedEngId,
                          file: file.path,
                        })
                      }
                      className={cn(
                        'w-full rounded-lg border px-3 py-2.5 text-left text-xs transition-colors cursor-pointer',
                        isSelected
                          ? 'border-cyber bg-cyan-500/10 text-ink-primary'
                          : 'border-border-subtle bg-elevated/40 text-ink-secondary hover:border-border-strong',
                      )}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="flex items-center gap-1.5 font-mono font-medium truncate">
                          <FileCode2 className="h-3.5 w-3.5 shrink-0 text-cyber" aria-hidden="true" />
                          <span className="truncate">{file.path.split('/').pop()}</span>
                        </span>
                        <Badge className="border-rose-500/40 bg-rose-500/12 text-[10px] text-rose-700 dark:text-rose-300">
                          {file.linkedFindingIds.length}
                        </Badge>
                      </div>
                      <p className="mt-1 truncate font-mono text-[10px] text-ink-muted">{file.path}</p>
                    </button>
                  );
                })}
              </CardContent>
            </Card>

            {/* Center Monaco Read-Only Viewer */}
            <Card className="xl:col-span-6 overflow-hidden">
              <CardHeader className="border-b border-border-subtle pb-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2 min-w-0">
                    <Code2 className="h-4 w-4 shrink-0 text-cyber" aria-hidden="true" />
                    <span className="truncate font-mono text-xs font-semibold text-ink-primary">
                      {activeFile.path}
                    </span>
                  </div>
                  <div className="flex flex-wrap items-center gap-1.5">
                    <ModuleBadge module={activeFile.module} />
                    <Badge className="border-emerald-500/40 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300">
                      <ShieldCheck className="h-3 w-3" aria-hidden="true" />
                      SHA {activeFile.sha256Prefix}
                    </Badge>
                  </div>
                </div>
                <p className="text-[11px] text-ink-muted">
                  Read-only snapshot synced {formatDateTime(activeFile.lastSyncedAt)} · Highlighted lines:{' '}
                  <span className="font-mono">{activeFile.highlightLines.join(', ')}</span>
                  {paramFinding ? ` · Focused finding: ${paramFinding}` : ''}
                </p>
              </CardHeader>
              <div className="h-[480px] w-full">
                <Editor
                  height="480px"
                  language={activeFile.language}
                  value={activeFile.content}
                  theme={resolvedTheme === 'dark' ? 'vs-dark' : 'vs'}
                  onMount={handleEditorMount}
                  options={{
                    readOnly: true,
                    minimap: { enabled: false },
                    glyphMargin: true,
                    fontSize: 13,
                    lineNumbers: 'on',
                    scrollBeyondLastLine: false,
                    wordWrap: 'on',
                    domReadOnly: true,
                    automaticLayout: true,
                  }}
                />
              </div>
            </Card>

            {/* Right Linked Findings Panel */}
            <Card className="xl:col-span-3">
              <CardHeader>
                <CardTitle className="text-sm">Mapped Findings ({linkedFindings.length})</CardTitle>
                <CardDescription>Click a finding to inspect full remediation and lifecycle.</CardDescription>
              </CardHeader>
              <CardContent className="space-y-3">
                {linkedFindings.map((f) => (
                  <Link
                    key={f.id}
                    to={`/vulnerabilities/${f.id}`}
                    className={cn(
                      'block rounded-lg border p-3 text-xs space-y-1.5 transition-colors hover:border-cyber',
                      paramFinding === f.id
                        ? 'border-cyber bg-cyan-500/10'
                        : 'border-border-subtle bg-elevated/40',
                    )}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono font-semibold text-cyber">{f.id}</span>
                      <SeverityBadge severity={f.assessedSeverity ?? f.scannerSeverity} />
                    </div>
                    <ValidationClassBadge isValidated={f.isValidated} status={f.validationStatus} />
                    <p className="font-semibold text-ink-primary">{f.title}</p>
                    <p className="text-[11px] text-ink-secondary">{f.mappingConfidenceNote}</p>
                  </Link>
                ))}

                <div className="rounded-lg border border-dashed border-border-strong bg-inset p-3 text-[11px] text-ink-secondary space-y-1">
                  <p className="flex items-center gap-1.5 font-semibold text-ink-primary">
                    <AlertTriangle className="h-3.5 w-3.5 text-amber-500" aria-hidden="true" />
                    Read-Only Integrity
                  </p>
                  <p>
                    Source Explorer never executes commands or writes to target repositories. Code patches happen in engineering version control.
                  </p>
                </div>
              </CardContent>
            </Card>
          </div>
        </>
      )}
    </div>
  );
}
