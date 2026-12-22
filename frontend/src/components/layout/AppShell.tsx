import * as React from 'react';
import { useMemo, useState } from 'react';
import { Link, NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  Activity,
  Bell,
  Briefcase,
  CheckCheck,
  CheckSquare,
  ChevronLeft,
  ChevronRight,
  Code2,
  FileBarChart2,
  FlaskConical,
  FolderPlus,
  Gauge,
  Globe,
  Layers,
  LayoutDashboard,
  Lock,
  LogIn,
  LogOut,
  Menu,
  Moon,
  RotateCcw,
  ScrollText,
  Search,
  ShieldAlert,
  ShieldCheck,
  SlidersHorizontal,
  Smartphone,
  Sun,
  UserCog,
  Users,
  Wrench,
  X,
} from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { vaptApi } from '@/services/api-client';
import { useAppStore } from '@/state/app-store';
import type { UserRole } from '@/types/domain';
import { cn, formatDateTime } from '@/utils/helpers';

interface NavItem {
  label: string;
  to: string;
  icon: React.ComponentType<{ className?: string }>;
  badge?: string;
  disabled?: boolean;
}

interface NavGroup {
  heading: string;
  items: NavItem[];
}

const NAV_GROUPS: NavGroup[] = [
  {
    heading: 'Command Center',
    items: [
      { label: 'Main Dashboard', to: '/', icon: LayoutDashboard },
      { label: 'Projects & Engagements', to: '/engagements', icon: Briefcase },
      { label: 'Create Engagement', to: '/engagements/new', icon: FolderPlus },
    ],
  },
  {
    heading: 'Governance & Scope',
    items: [
      { label: 'Scope & Authorization', to: '/scope', icon: ShieldCheck },
      { label: 'Approval Center', to: '/approvals', icon: CheckSquare },
    ],
  },
  {
    heading: 'Assessments',
    items: [
      { label: 'Assessment Modules', to: '/assessments/new', icon: Layers },
      { label: 'Web Assessment Wizard', to: '/assessments/web/new', icon: Globe },
      { label: 'Android Assessment Wizard', to: '/assessments/android/new', icon: Smartphone },
      { label: 'Live Assessment Progress', to: '/assessments/live', icon: Activity },
      { label: 'Network VAPT', to: '/assessments/new', icon: Lock, badge: 'Future', disabled: true },
    ],
  },
  {
    heading: 'Findings & Lifecycle',
    items: [
      { label: 'Vulnerability Inventory', to: '/vulnerabilities', icon: ShieldAlert },
      { label: 'Source Explorer', to: '/source-explorer', icon: Code2 },
      { label: 'Pentester Review', to: '/review', icon: UserCog },
      { label: 'Developer Remediation', to: '/remediation', icon: Wrench },
      { label: 'Retest Management', to: '/retests', icon: RotateCcw },
    ],
  },
  {
    heading: 'Reporting & Admin',
    items: [
      { label: 'Reports', to: '/reports', icon: FileBarChart2 },
      { label: 'Tool Management', to: '/tools', icon: Gauge },
      { label: 'Users & Roles', to: '/users', icon: Users },
      { label: 'Audit Logs & Settings', to: '/audit-settings', icon: ScrollText },
    ],
  },
];

const ROUTE_LABELS: Record<string, string> = {
  '': 'Main Dashboard',
  engagements: 'Projects & Engagements',
  new: 'New',
  scope: 'Scope & Authorization',
  approvals: 'Approval Center',
  assessments: 'Assessments',
  web: 'Web Assessment Wizard',
  android: 'Android Assessment Wizard',
  live: 'Live Assessment Progress',
  vulnerabilities: 'Vulnerability Inventory',
  'source-explorer': 'Source Explorer',
  review: 'Pentester Review Workspace',
  remediation: 'Developer Remediation Workspace',
  retests: 'Retest Management',
  reports: 'Reports',
  tools: 'Tool Management',
  users: 'Users & Roles',
  'audit-settings': 'Audit Logs & Settings',
  'sign-in': 'Sign In',
};

const ROLE_LABELS: Record<UserRole, string> = {
  administrator: 'Administrator',
  pentester: 'Pentester',
  developer: 'Developer',
  approver: 'Approver',
  management: 'Management',
};

export function AppShell() {
  const location = useLocation();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const {
    currentUser,
    isSignedIn,
    workflowMode,
    resolvedTheme,
    simulation,
    setWorkflowMode,
    switchDemoRole,
    toggleTwoStateTheme,
    signOutDemo,
    updateSimulation,
  } = useAppStore();

  const [collapsed, setCollapsed] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [notificationsOpen, setNotificationsOpen] = useState(false);
  const [simBarOpen, setSimBarOpen] = useState(false);
  const [globalQuery, setGlobalQuery] = useState('');

  const { data: notificationsEnv } = useQuery({
    queryKey: ['notifications'],
    queryFn: () => vaptApi.listNotifications(),
    retry: false,
  });

  const notifications = notificationsEnv?.data ?? [];
  const unreadCount = notifications.filter((n) => !n.read).length;

  const markReadMutation = useMutation({
    mutationFn: () => vaptApi.markAllNotificationsRead(),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['notifications'] });
    },
  });

  const breadcrumbs = useMemo(() => {
    const segments = location.pathname.split('/').filter(Boolean);
    if (segments.length === 0) return [{ label: 'Main Dashboard', to: '/' }];
    const trail: { label: string; to: string }[] = [{ label: 'Dashboard', to: '/' }];
    let acc = '';
    for (const seg of segments) {
      acc += `/${seg}`;
      trail.push({
        label: ROUTE_LABELS[seg] ?? decodeURIComponent(seg),
        to: acc,
      });
    }
    return trail;
  }, [location.pathname]);

  const handleGlobalSearch = (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = globalQuery.trim();
    navigate(trimmed ? `/vulnerabilities?q=${encodeURIComponent(trimmed)}` : '/vulnerabilities');
  };

  const handleSimulationToggle = (patch: Parameters<typeof updateSimulation>[0]) => {
    updateSimulation(patch);
    queryClient.invalidateQueries();
  };

  const sidebarContent = (
    <div className="flex h-full flex-col bg-sidebar border-r border-border-subtle">
      <div className="flex h-16 items-center justify-between gap-2 border-b border-border-subtle px-4">
        <Link to="/" className="flex items-center gap-2.5 min-w-0" onClick={() => setMobileMenuOpen(false)}>
          <img
            src="/vapt-logo.png"
            alt="VAPT Platform"
            width={32}
            height={32}
            className="h-8 w-8 shrink-0"
          />
          {!collapsed && (
            <div className="min-w-0">
              <div className="flex items-center gap-1.5">
                <span className="font-bold tracking-tight text-ink-primary">VAPT</span>
                <span className="rounded bg-brand/15 px-1.5 py-0.5 font-mono text-[10px] font-semibold text-ink-primary dark:text-brand">
                  UNIFIED
                </span>
              </div>
              <p className="truncate text-[10px] text-ink-muted">Web &amp; Android Platform</p>
            </div>
          )}
        </Link>
        <Button
          variant="ghost"
          size="icon"
          className="hidden lg:inline-flex"
          aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
          aria-expanded={!collapsed}
          onClick={() => setCollapsed((c) => !c)}
        >
          {collapsed ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}
        </Button>
        <Button
          variant="ghost"
          size="icon"
          className="lg:hidden"
          aria-label="Close navigation drawer"
          onClick={() => setMobileMenuOpen(false)}
        >
          <X className="h-4 w-4" />
        </Button>
      </div>

      <nav aria-label="Primary" className="flex-1 overflow-y-auto px-3 py-4 space-y-5">
        {NAV_GROUPS.map((group) => (
          <div key={group.heading} className="space-y-1">
            {!collapsed && (
              <p className="px-2.5 pb-1 text-[10px] font-semibold uppercase tracking-widest text-ink-muted">
                {group.heading}
              </p>
            )}
            <ul className="space-y-0.5" role="list">
              {group.items.map((item) => {
                const Icon = item.icon;
                if (item.disabled) {
                  return (
                    <li key={item.label}>
                      <span
                        aria-disabled="true"
                        className="flex items-center justify-between gap-2 rounded-lg px-2.5 py-2 text-xs text-ink-muted opacity-60 cursor-not-allowed"
                        title="Network VAPT is a future module and remains disabled."
                      >
                        <span className="flex items-center gap-2.5 min-w-0">
                          <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                          {!collapsed && <span className="truncate">{item.label}</span>}
                        </span>
                        {!collapsed && item.badge && (
                          <span className="rounded border border-dashed border-border-strong px-1.5 py-0.5 text-[10px]">
                            {item.badge}
                          </span>
                        )}
                      </span>
                    </li>
                  );
                }
                return (
                  <li key={item.to}>
                    <NavLink
                      to={item.to}
                      end={item.to === '/' || item.to === '/engagements' || item.to === '/assessments/new'}
                      onClick={() => setMobileMenuOpen(false)}
                      className={({ isActive }) =>
                        cn(
                          'flex items-center justify-between gap-2 rounded-lg px-2.5 py-2 text-xs font-medium transition-colors',
                          isActive
                            ? 'bg-brand text-brand-fg font-semibold shadow-xs'
                            : 'text-ink-secondary hover:bg-elevated hover:text-ink-primary',
                        )
                      }
                      title={collapsed ? item.label : undefined}
                    >
                      <span className="flex items-center gap-2.5 min-w-0">
                        <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                        {!collapsed && <span className="truncate">{item.label}</span>}
                      </span>
                    </NavLink>
                  </li>
                );
              })}
            </ul>
          </div>
        ))}
      </nav>

      <div className="border-t border-border-subtle p-3">
        {!collapsed ? (
          <div className="rounded-lg border border-border-subtle bg-elevated/70 p-2.5 text-xs space-y-2">
            <div className="flex items-center justify-between gap-2">
              <div className="min-w-0">
                <p className="truncate font-semibold text-ink-primary">{currentUser.name}</p>
                <p className="truncate text-[11px] text-ink-muted">
                  {ROLE_LABELS[currentUser.role]} (Demo)
                </p>
              </div>
              <Link
                to="/sign-in"
                onClick={() => {
                  signOutDemo();
                  setMobileMenuOpen(false);
                }}
                aria-label="Switch demo account or sign in"
                className="rounded-md p-1.5 text-ink-secondary hover:bg-card hover:text-ink-primary"
                title="Go to Sign In"
              >
                {isSignedIn ? <LogOut className="h-4 w-4" /> : <LogIn className="h-4 w-4" />}
              </Link>
            </div>
            <Link
              to="/sign-in"
              className="block text-center rounded-md border border-border-subtle bg-card py-1 text-[11px] font-medium text-ink-secondary hover:text-ink-primary"
            >
              Open Sign-In Screen
            </Link>
          </div>
        ) : (
          <Link
            to="/sign-in"
            aria-label="Sign in screen"
            className="flex h-9 w-full items-center justify-center rounded-lg border border-border-subtle text-ink-secondary hover:bg-elevated hover:text-ink-primary"
          >
            <LogIn className="h-4 w-4" />
          </Link>
        )}
      </div>
    </div>
  );

  return (
    <div className="flex min-h-dvh bg-canvas text-ink-primary">
      <a
        href="#main-content"
        className="visually-hidden fixed top-3 left-3 z-50 rounded-lg bg-brand px-4 py-2 text-xs font-semibold text-brand-fg shadow-lg"
      >
        Skip to main content
      </a>

      {/* Desktop Sidebar */}
      <aside
        className={cn(
          'hidden lg:block shrink-0 transition-[width] duration-200 sticky top-0 h-dvh',
          collapsed ? 'w-[72px]' : 'w-64',
        )}
      >
        {sidebarContent}
      </aside>

      {/* Mobile Drawer Overlay */}
      {mobileMenuOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-slate-950/70 backdrop-blur-xs"
            onClick={() => setMobileMenuOpen(false)}
            aria-hidden="true"
          />
          <aside className="relative z-10 w-72 max-w-[85vw] h-full">{sidebarContent}</aside>
        </div>
      )}

      {/* Main Content Area */}
      <div className="flex flex-1 flex-col min-w-0">
        {/* Persistent Demonstration Provenance Strip */}
        <div className="border-b border-amber-500/30 bg-amber-500/10 px-4 py-1.5 text-[11px] text-amber-950 dark:text-amber-200">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2 min-w-0">
              <FlaskConical className="h-3.5 w-3.5 shrink-0 text-amber-600 dark:text-amber-300" aria-hidden="true" />
              <span className="font-semibold">DEMONSTRATION MODE — SYNTHETIC DATA:</span>
              <span className="truncate">
                Frontend-only mock FastAPI service. No live scanners execute; client role switch is for preview only.
              </span>
            </div>
            <button
              type="button"
              onClick={() => setSimBarOpen((v) => !v)}
              aria-expanded={simBarOpen}
              className="inline-flex items-center gap-1 rounded border border-amber-500/40 bg-card/70 px-2 py-0.5 text-[11px] font-medium text-ink-primary hover:bg-card cursor-pointer"
            >
              <SlidersHorizontal className="h-3 w-3" aria-hidden="true" />
              State Simulator
            </button>
          </div>
          {simBarOpen && (
            <div className="mt-2 flex flex-wrap items-center gap-4 border-t border-amber-500/25 pt-2 text-xs">
              <label className="inline-flex items-center gap-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={simulation.simulateBackendUnavailable}
                  onChange={(e) =>
                    handleSimulationToggle({ simulateBackendUnavailable: e.target.checked })
                  }
                />
                <span>Simulate Backend Error (HTTP 503)</span>
              </label>
              <label className="inline-flex items-center gap-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={simulation.simulateEmptyInventory}
                  onChange={(e) =>
                    handleSimulationToggle({ simulateEmptyInventory: e.target.checked })
                  }
                />
                <span>Simulate Empty Dataset</span>
              </label>
              <label className="inline-flex items-center gap-2">
                <span>Mock Latency:</span>
                <select
                  aria-label="Mock network latency"
                  value={simulation.simulateNetworkLatencyMs}
                  onChange={(e) =>
                    handleSimulationToggle({ simulateNetworkLatencyMs: Number(e.target.value) })
                  }
                  className="rounded border border-border-strong bg-card px-2 py-0.5 text-xs text-ink-primary"
                >
                  <option value={0}>0 ms (Instant)</option>
                  <option value={180}>180 ms (Normal)</option>
                  <option value={1200}>1200 ms (Slow / Skeleton preview)</option>
                </select>
              </label>
            </div>
          )}
        </div>

        {/* Sticky Top Header */}
        <header className="sticky top-0 z-30 flex flex-wrap items-center justify-between gap-3 border-b border-border-subtle bg-sidebar/90 px-4 py-2.5 backdrop-blur-md lg:px-6">
          <div className="flex items-center gap-3 min-w-0">
            <Button
              variant="ghost"
              size="icon"
              className="lg:hidden"
              aria-label="Open navigation menu"
              onClick={() => setMobileMenuOpen(true)}
            >
              <Menu className="h-5 w-5" />
            </Button>
            <nav aria-label="Breadcrumb" className="hidden sm:block min-w-0">
              <ol className="flex items-center gap-1.5 text-xs text-ink-secondary">
                {breadcrumbs.map((crumb, idx) => {
                  const isLast = idx === breadcrumbs.length - 1;
                  return (
                    <li key={crumb.to} className="flex items-center gap-1.5 min-w-0">
                      {idx > 0 && <span aria-hidden="true" className="text-ink-muted">/</span>}
                      {isLast ? (
                        <span aria-current="page" className="truncate font-semibold text-ink-primary">
                          {crumb.label}
                        </span>
                      ) : (
                        <Link to={crumb.to} className="truncate hover:text-ink-primary">
                          {crumb.label}
                        </Link>
                      )}
                    </li>
                  );
                })}
              </ol>
            </nav>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {/* Global Search */}
            <search className="hidden xl:block">
              <form onSubmit={handleGlobalSearch} className="relative">
                <label htmlFor="global-vapt-search" className="visually-hidden">
                  Search findings, endpoints, or engagements
                </label>
                <Search
                  className="pointer-events-none absolute top-1/2 left-2.5 h-3.5 w-3.5 -translate-y-1/2 text-ink-muted"
                  aria-hidden="true"
                />
                <input
                  id="global-vapt-search"
                  type="search"
                  value={globalQuery}
                  onChange={(e) => setGlobalQuery(e.target.value)}
                  placeholder="Search findings, CWE, path..."
                  className="h-9 w-56 rounded-lg border border-border-subtle bg-inset pl-8 pr-3 text-xs text-ink-primary placeholder:text-ink-muted focus:border-cyber"
                />
              </form>
            </search>

            {/* Beginner vs Professional Mode Toggle */}
            <div
              role="group"
              aria-label="Workflow experience mode"
              className="inline-flex rounded-lg border border-border-subtle bg-inset p-0.5 text-xs"
            >
              <button
                type="button"
                aria-pressed={workflowMode === 'beginner'}
                onClick={() => setWorkflowMode('beginner')}
                className={cn(
                  'rounded-md px-2.5 py-1 font-medium transition-colors cursor-pointer',
                  workflowMode === 'beginner'
                    ? 'bg-brand text-brand-fg font-semibold'
                    : 'text-ink-secondary hover:text-ink-primary',
                )}
              >
                Guided
              </button>
              <button
                type="button"
                aria-pressed={workflowMode === 'professional'}
                onClick={() => setWorkflowMode('professional')}
                className={cn(
                  'rounded-md px-2.5 py-1 font-medium transition-colors cursor-pointer',
                  workflowMode === 'professional'
                    ? 'bg-brand text-brand-fg font-semibold'
                    : 'text-ink-secondary hover:text-ink-primary',
                )}
              >
                Pro
              </button>
            </div>

            {/* Demo Persona Switcher (explicitly labeled Demo Only) */}
            <div className="flex items-center gap-1.5">
              <label htmlFor="demo-persona-select" className="visually-hidden">
                Demonstration role preview
              </label>
              <select
                id="demo-persona-select"
                value={currentUser.role}
                onChange={(e) => switchDemoRole(e.target.value as UserRole)}
                title="Demonstration persona preview only — real RBAC is enforced by FastAPI backend"
                className="h-9 rounded-lg border border-border-subtle bg-inset px-2.5 text-xs font-medium text-ink-primary"
              >
                <option value="pentester">Demo: Pentester</option>
                <option value="developer">Demo: Developer</option>
                <option value="approver">Demo: Approver</option>
                <option value="management">Demo: Management</option>
                <option value="administrator">Demo: Administrator</option>
              </select>
            </div>

            {/* Notifications Dropdown */}
            <div className="relative">
              <Button
                variant="outline"
                size="icon"
                aria-label={`Notifications (${unreadCount} unread)`}
                aria-expanded={notificationsOpen}
                onClick={() => setNotificationsOpen((o) => !o)}
                className="relative"
              >
                <Bell className="h-4 w-4" aria-hidden="true" />
                {unreadCount > 0 && (
                  <span className="absolute -top-1 -right-1 flex h-4 min-w-4 items-center justify-center rounded-full bg-rose-500 px-1 font-mono text-[10px] font-bold text-white">
                    {unreadCount}
                  </span>
                )}
              </Button>
              {notificationsOpen && (
                <div
                  role="region"
                  aria-label="Platform notifications"
                  className="absolute right-0 mt-2 w-80 max-w-[90vw] rounded-xl border border-border-strong bg-card p-3 shadow-xl z-50"
                >
                  <div className="flex items-center justify-between border-b border-border-subtle pb-2">
                    <span className="text-xs font-semibold text-ink-primary">
                      Notifications ({unreadCount} unread)
                    </span>
                    <button
                      type="button"
                      onClick={() => markReadMutation.mutate()}
                      className="inline-flex items-center gap-1 text-[11px] font-medium text-cyber hover:underline cursor-pointer"
                    >
                      <CheckCheck className="h-3.5 w-3.5" aria-hidden="true" />
                      Mark all read
                    </button>
                  </div>
                  <ul className="mt-2 max-h-72 space-y-2 overflow-y-auto">
                    {notifications.map((n) => (
                      <li key={n.id}>
                        <Link
                          to={n.linkTo}
                          onClick={() => setNotificationsOpen(false)}
                          className={cn(
                            'block rounded-lg border p-2.5 text-xs transition-colors hover:bg-elevated',
                            n.read
                              ? 'border-border-subtle opacity-75'
                              : 'border-cyber/35 bg-elevated/60',
                          )}
                        >
                          <div className="flex items-center justify-between gap-2">
                            <span className="font-semibold text-ink-primary">{n.title}</span>
                            {!n.read && (
                              <Badge className="border-cyan-500/40 bg-cyan-500/15 text-[10px] text-cyber">
                                New
                              </Badge>
                            )}
                          </div>
                          <p className="mt-1 text-[11px] leading-relaxed text-ink-secondary">
                            {n.message}
                          </p>
                          <p className="mt-1 font-mono text-[10px] text-ink-muted">
                            {formatDateTime(n.timestamp)}
                          </p>
                        </Link>
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </div>

            {/* Light / Dark Theme Toggle */}
            <Button
              variant="outline"
              size="icon"
              onClick={toggleTwoStateTheme}
              aria-label={
                resolvedTheme === 'dark' ? 'Switch to light theme' : 'Switch to dark theme'
              }
              title={resolvedTheme === 'dark' ? 'Switch to light theme' : 'Switch to dark theme'}
            >
              {resolvedTheme === 'dark' ? (
                <Sun className="h-4 w-4 text-amber-300" aria-hidden="true" />
              ) : (
                <Moon className="h-4 w-4 text-slate-700" aria-hidden="true" />
              )}
            </Button>
          </div>
        </header>

        {/* Page Main Content */}
        <main className="flex-1 px-4 py-6 lg:px-8 max-w-[1600px] w-full mx-auto">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
