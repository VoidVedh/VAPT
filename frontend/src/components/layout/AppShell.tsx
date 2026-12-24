import { NavLink, Outlet } from 'react-router-dom';
import {
  Briefcase,
  LogOut,
  Moon,
  Sun,
} from 'lucide-react';

import { Button } from '@/components/ui/button';
import { useAppStore } from '@/state/app-store';

export function AppShell() {
  const {
    authenticatedUser,
    resolvedTheme,
    toggleTwoStateTheme,
    signOut,
  } = useAppStore();

  if (!authenticatedUser) return null;

  return (
    <div className="min-h-dvh flex bg-canvas text-ink-primary">

      <aside className="hidden lg:flex w-64 shrink-0 flex-col border-r border-border-subtle bg-sidebar">

        <div className="flex items-center gap-3 p-5 border-b border-border-subtle">
          <img
            src="/vapt-logo.png"
            alt="VAPT Platform"
            width={36}
            height={36}
          />
          <div>
            <p className="font-bold">VAPT Platform</p>
            <p className="text-xs text-ink-secondary">
              Security Operations
            </p>
          </div>
        </div>

        <nav aria-label="Primary navigation" className="flex-1 p-3">
          <NavLink
            to="/"
            className="flex items-center gap-2 rounded-lg bg-brand text-brand-fg px-3 py-3 text-sm font-medium"
          >
            <Briefcase className="h-4 w-4" />
            Workspace
          </NavLink>
          <NavLink
            to="/engagements"
            className="flex items-center gap-2 rounded-lg bg-brand text-brand-fg px-3 py-3 text-sm font-medium"
          >
            <Briefcase className="h-4 w-4" />
            Projects &amp; Engagements
          </NavLink>

          {['administrator', 'pentester', 'approver'].includes(
            authenticatedUser.role,
          ) && (
            <NavLink
              to="/approvals"
              className="block rounded-lg px-3 py-3 text-sm font-medium text-ink-primary hover:bg-elevated"
            >
              Approval Center
            </NavLink>
          )}
        </nav>

        <div className="border-t border-border-subtle p-4 space-y-3">
          <p className="text-sm font-semibold">
            {authenticatedUser.name}
          </p>

          <p className="text-xs text-ink-secondary capitalize">
            {authenticatedUser.role}
          </p>

          <Button
            variant="outline"
            className="w-full"
            onClick={() => void signOut()}
          >
            <LogOut className="h-4 w-4" />
            Sign out
          </Button>
        </div>
      </aside>

      <div className="flex-1 min-w-0">
        <header className="sticky top-0 z-30 flex items-center justify-between gap-3 border-b border-border-subtle bg-sidebar px-4 py-3 lg:px-6">

          <NavLink
            to="/"
            className="text-sm font-semibold"
          >
            Workspace
          </NavLink>
          <NavLink
            to="/engagements"
            className="text-sm font-semibold"
          >
            Projects &amp; Engagements
          </NavLink>

          <div className="flex items-center gap-2">
            {['administrator', 'pentester', 'approver'].includes(
              authenticatedUser.role,
            ) && (
              <NavLink
                to="/approvals"
                className="lg:hidden text-xs text-ink-primary"
              >
                Approvals
              </NavLink>
            )}
            <span className="hidden sm:block text-xs text-ink-secondary capitalize">
              {authenticatedUser.role}
            </span>

            <Button
              variant="outline"
              size="icon"
              onClick={toggleTwoStateTheme}
              aria-label="Toggle color theme"
            >
              {resolvedTheme === 'dark'
                ? <Sun className="h-4 w-4" />
                : <Moon className="h-4 w-4" />}
            </Button>

            <Button
              variant="outline"
              size="icon"
              className="lg:hidden"
              aria-label="Sign out"
              onClick={() => void signOut()}
            >
              <LogOut className="h-4 w-4" />
            </Button>
          </div>
        </header>

        <main className="p-4 lg:p-8">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
