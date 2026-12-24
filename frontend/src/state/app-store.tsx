import React, { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import {
  authApi,
  BackendApiError,
  subscribeSessionInvalidation,
} from '@/services/backend-api';
import type { BackendUser } from '@/services/backend-api';
import { vaptApi } from '@/services/api-client';
import type {
  DemoSimulationConfig,
  PlatformUser,
  ThemePreference,
  UserRole,
  WorkflowExperienceMode,
} from '@/types/domain';

interface AppSessionState {
  isSignedIn: boolean;
  authenticatedUser: BackendUser | null;
  sessionNotice: string | null;
  signIn: (email: string, password: string) => Promise<void>;
  signOut: () => Promise<void>;
  currentUser: PlatformUser;
  workflowMode: WorkflowExperienceMode;
  themePreference: ThemePreference;
  resolvedTheme: 'light' | 'dark';
  simulation: DemoSimulationConfig;
  signInDemoPersona: (params: {
    email: string;
    role: UserRole;
    workflowMode: WorkflowExperienceMode;
  }) => void;
  switchDemoRole: (role: UserRole) => void;
  signOutDemo: () => void;
  setWorkflowMode: (mode: WorkflowExperienceMode) => void;
  setThemePreference: (pref: ThemePreference) => void;
  toggleTwoStateTheme: () => void;
  updateSimulation: (patch: Partial<DemoSimulationConfig>) => void;
}

const AppStoreContext = createContext<AppSessionState | null>(null);

function getSystemColorScheme(): 'light' | 'dark' {
  if (typeof window === 'undefined' || !window.matchMedia) return 'dark';
  return window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
}

function readStoredThemePreference(): ThemePreference {
  try {
    const val = localStorage.getItem('color-scheme');
    if (val === 'light' || val === 'dark') return val;
  } catch {
    // Ignore storage access errors in private contexts
  }
  return 'system';
}

function applyThemeToDocument(pref: ThemePreference): 'light' | 'dark' {
  const resolved = pref === 'system' ? getSystemColorScheme() : pref;
  const meta = document.querySelector('meta[name="color-scheme"]');
  if (meta) {
    meta.setAttribute('content', pref === 'system' ? 'light dark' : pref);
  }
  document.documentElement.dataset.theme = resolved;
  document.documentElement.classList.toggle('dark', resolved === 'dark');
  return resolved;
}

export function AppStoreProvider({ children }: { children: React.ReactNode }) {
  const queryClient = useQueryClient();

  const [authenticatedUser, setAuthenticatedUser] =
    useState<BackendUser | null>(null);

  const [sessionNotice, setSessionNotice] =
    useState<string | null>(null);

  const isSignedIn = authenticatedUser !== null;

  // Compatibility with existing page types.
  // Not used as a source of authorization.
  const currentUser = useMemo<PlatformUser>(() => ({
    id: authenticatedUser?.id ?? '',
    name: authenticatedUser?.name ?? '',
    email: authenticatedUser?.email ?? '',
    role: authenticatedUser?.role ?? 'developer',
    team: authenticatedUser?.team ?? '',
    status: authenticatedUser ? 'active' : 'disabled',
    assignedEngagements: [],
    mfaEnrolled: false,
    lastActiveAt: '',
  }), [authenticatedUser]);

  const [workflowMode, setWorkflowMode] = useState<WorkflowExperienceMode>('beginner');
  const [themePreference, setThemePreferenceState] = useState<ThemePreference>(readStoredThemePreference);
  const [resolvedTheme, setResolvedTheme] = useState<'light' | 'dark'>(() =>
    applyThemeToDocument(readStoredThemePreference()),
  );
  const [simulation, setSimulation] = useState<DemoSimulationConfig>(() =>
    vaptApi.getSimulationConfig(),
  );

  const setThemePreference = useCallback((pref: ThemePreference) => {
    setThemePreferenceState(pref);
    try {
      if (pref === 'system') {
        localStorage.removeItem('color-scheme');
      } else {
        localStorage.setItem('color-scheme', pref);
      }
    } catch {
      // Theme still applies in-memory if localStorage is blocked
    }
    setResolvedTheme(applyThemeToDocument(pref));
  }, []);

  // Modern Web Guidance two-state header toggle: opposite of rendered scheme, reverting to system if it matches OS.
  const toggleTwoStateTheme = useCallback(() => {
    const target: 'light' | 'dark' = resolvedTheme === 'dark' ? 'light' : 'dark';
    const systemScheme = getSystemColorScheme();
    if (target === systemScheme) {
      setThemePreference('system');
    } else {
      setThemePreference(target);
    }
  }, [resolvedTheme, setThemePreference]);

  useEffect(() => {
    setResolvedTheme(applyThemeToDocument(themePreference));
  }, [themePreference]);

  useEffect(() => {
    const media = window.matchMedia('(prefers-color-scheme: dark)');
    const onSystemChange = () => {
      if (themePreference === 'system') {
        setResolvedTheme(applyThemeToDocument('system'));
      }
    };
    const onStorage = (e: StorageEvent) => {
      if (e.key === 'color-scheme') {
        const next = readStoredThemePreference();
        setThemePreferenceState(next);
        setResolvedTheme(applyThemeToDocument(next));
      }
    };
    media.addEventListener('change', onSystemChange);
    window.addEventListener('storage', onStorage);
    return () => {
      media.removeEventListener('change', onSystemChange);
      window.removeEventListener('storage', onStorage);
    };
  }, [themePreference]);

  useEffect(() => {
    return subscribeSessionInvalidation(() => {
      setAuthenticatedUser(null);
      queryClient.clear();
    });
  }, [queryClient]);

  const signIn = useCallback(
    async (email: string, password: string) => {
      setSessionNotice(null);
      queryClient.clear();

      const loginUser = await authApi.login(email, password);

      try {
        const verified = await authApi.me();

        if (verified.id !== loginUser.id) {
          throw new BackendApiError(
            'Session identity mismatch.',
            401,
          );
        }

        setAuthenticatedUser(verified);
      } catch (error) {
        await authApi.logout().catch(() => {});
        throw error;
      }
    },
    [queryClient],
  );

  const signOut = useCallback(async () => {
    setAuthenticatedUser(null);
    queryClient.clear();

    try {
      await authApi.logout();
    } catch {
      setSessionNotice(
        'Signed out locally. Server session revocation could not be confirmed.',
      );
    }
  }, [queryClient]);

  useEffect(() => {
    if (!authenticatedUser) return;

    const expiresAt = authApi.getExpiresAt();

    if (expiresAt === null) return;

    const timer = window.setTimeout(() => {
      void signOut();
    }, Math.max(0, expiresAt - Date.now()));

    return () => window.clearTimeout(timer);
  }, [authenticatedUser, signOut]);

  // Legacy demo entry points are disabled.
  const switchDemoRole = useCallback(() => {
    throw new BackendApiError('Role switching is disabled.', 403);
  }, []);

  const signInDemoPersona = useCallback(() => {
    throw new BackendApiError('Demo sign-in is disabled.', 403);
  }, []);

  const signOutDemo = useCallback(() => {
    void signOut();
  }, [signOut]);

  const updateSimulation = useCallback((patch: Partial<DemoSimulationConfig>) => {
    const next = vaptApi.updateSimulationConfig(patch);
    setSimulation(next);
  }, []);

  const value = useMemo<AppSessionState>(
    () => ({
      isSignedIn,
      authenticatedUser,
      sessionNotice,
      signIn,
      signOut,
      currentUser,
      workflowMode,
      themePreference,
      resolvedTheme,
      simulation,
      signInDemoPersona,
      switchDemoRole,
      signOutDemo,
      setWorkflowMode,
      setThemePreference,
      toggleTwoStateTheme,
      updateSimulation,
    }),
    [
      isSignedIn,
      authenticatedUser,
      sessionNotice,
      signIn,
      signOut,
      currentUser,
      workflowMode,
      themePreference,
      resolvedTheme,
      simulation,
      signInDemoPersona,
      switchDemoRole,
      signOutDemo,
      setThemePreference,
      toggleTwoStateTheme,
      updateSimulation,
    ],
  );

  return <AppStoreContext.Provider value={value}>{children}</AppStoreContext.Provider>;
}

export function useAppStore() {
  const ctx = useContext(AppStoreContext);
  if (!ctx) throw new Error('useAppStore must be used inside AppStoreProvider');
  return ctx;
}
