import {
  Navigate,
  useLocation,
} from 'react-router-dom';

import { AppShell } from '@/components/layout/AppShell';
import { useAppStore } from '@/state/app-store';

export function LiveWorkspaceGate() {
  const { authenticatedUser } = useAppStore();
  const location = useLocation();

  if (!authenticatedUser) {
    return <Navigate to="/sign-in" replace />;
  }

  // Enable operational routes only after live API integration.
  const allowed =
    location.pathname === '/' ||
    location.pathname === '/engagements' ||
    location.pathname === '/scope' ||
    location.pathname === '/assessments/live' ||
    (
      location.pathname === '/approvals' &&
      ['administrator', 'pentester', 'approver'].includes(
        authenticatedUser.role,
      )
    ) ||
    (
      location.pathname === '/engagements/new' &&
      authenticatedUser.role === 'pentester'
    );

  if (!allowed) {
    return <Navigate to="/engagements" replace />;
  }

  return <AppShell />;
}
