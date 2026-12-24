import { lazy, Suspense } from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { AppStoreProvider } from '@/state/app-store';
import { LiveWorkspaceGate } from '@/components/layout/LiveWorkspaceGate';
import { LoadingState } from '@/components/shared/StatePanels';
import { SignInPage } from '@/pages/SignInPage';
import { EngagementsPage } from '@/pages/EngagementsPage';
import { CreateEngagementWizardPage } from '@/pages/CreateEngagementWizardPage';
import { ScopeAuthorizationPage } from '@/pages/ScopeAuthorizationPage';
import { ApprovalCenterPage } from '@/pages/ApprovalCenterPage';
import { AssessmentModulesPage } from '@/pages/AssessmentModulesPage';
import { WebAssessmentWizardPage } from '@/pages/WebAssessmentWizardPage';
import { AndroidAssessmentWizardPage } from '@/pages/AndroidAssessmentWizardPage';
import { LiveAssessmentProgressPage } from '@/pages/LiveAssessmentProgressPage';
import { VulnerabilityInventoryPage } from '@/pages/VulnerabilityInventoryPage';
import { VulnerabilityDetailPage } from '@/pages/VulnerabilityDetailPage';
import { PentesterReviewWorkspacePage } from '@/pages/PentesterReviewWorkspacePage';
import { DeveloperRemediationWorkspacePage } from '@/pages/DeveloperRemediationWorkspacePage';
import { RetestManagementPage } from '@/pages/RetestManagementPage';
import { ReportsPage } from '@/pages/ReportsPage';
import { ToolManagementPage } from '@/pages/ToolManagementPage';
import { UsersRolesPage } from '@/pages/UsersRolesPage';
import { AuditLogsSettingsPage } from '@/pages/AuditLogsSettingsPage';

const DashboardPage = lazy(() =>
  import('@/pages/LiveDashboardPage').then((m) => ({ default: m.LiveDashboardPage })),
);
const SourceExplorerPage = lazy(() =>
  import('@/pages/SourceExplorerPage').then((m) => ({ default: m.SourceExplorerPage })),
);

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 15_000,
      retry: false,
      refetchOnWindowFocus: false,
    },
  },
});

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <AppStoreProvider>
        <BrowserRouter>
          <Routes>
            {/* 1. Sign In */}
            <Route path="/sign-in" element={<SignInPage />} />

            {/* Authenticated Workspace Shell (Pages 2–20) */}
            <Route element={<LiveWorkspaceGate />}>
              {/* 2. Main Dashboard */}
              <Route
                path="/"
                element={
                  <Suspense fallback={<LoadingState label="Loading dashboard telemetry..." />}>
                    <DashboardPage />
                  </Suspense>
                }
              />
              {/* 3. Projects & Engagements */}
              <Route path="/engagements" element={<EngagementsPage />} />
              {/* 4. Create Engagement Wizard */}
              <Route path="/engagements/new" element={<CreateEngagementWizardPage />} />
              {/* 5. Scope & Authorization */}
              <Route path="/scope" element={<ScopeAuthorizationPage />} />
              {/* 6. Approval Center */}
              <Route path="/approvals" element={<ApprovalCenterPage />} />
              {/* 7. Assessment Module Selection */}
              <Route path="/assessments/new" element={<AssessmentModulesPage />} />
              {/* 8. Web Assessment Wizard */}
              <Route path="/assessments/web/new" element={<WebAssessmentWizardPage />} />
              {/* 9. Android Assessment Wizard */}
              <Route path="/assessments/android/new" element={<AndroidAssessmentWizardPage />} />
              {/* 10. Live Assessment Progress */}
              <Route path="/assessments/live" element={<LiveAssessmentProgressPage />} />
              <Route path="/assessments/:runId" element={<LiveAssessmentProgressPage />} />
              {/* 11. Vulnerability Inventory */}
              <Route path="/vulnerabilities" element={<VulnerabilityInventoryPage />} />
              {/* 12. Vulnerability Details */}
              <Route path="/vulnerabilities/:findingId" element={<VulnerabilityDetailPage />} />
              {/* 13. Source Explorer */}
              <Route
                path="/source-explorer"
                element={
                  <Suspense fallback={<LoadingState label="Loading Monaco Source Explorer..." />}>
                    <SourceExplorerPage />
                  </Suspense>
                }
              />
              {/* 14. Pentester Review Workspace */}
              <Route path="/review" element={<PentesterReviewWorkspacePage />} />
              {/* 15. Developer Remediation Workspace */}
              <Route path="/remediation" element={<DeveloperRemediationWorkspacePage />} />
              {/* 16. Retest Management */}
              <Route path="/retests" element={<RetestManagementPage />} />
              {/* 17. Reports */}
              <Route path="/reports" element={<ReportsPage />} />
              {/* 18. Tool Management */}
              <Route path="/tools" element={<ToolManagementPage />} />
              {/* 19. Users & Roles */}
              <Route path="/users" element={<UsersRolesPage />} />
              {/* 20. Audit Logs & Settings */}
              <Route path="/audit-settings" element={<AuditLogsSettingsPage />} />
              <Route path="*" element={<Navigate to="/" replace />} />
            </Route>
          </Routes>
        </BrowserRouter>
      </AppStoreProvider>
    </QueryClientProvider>
  );
}

export default App;
