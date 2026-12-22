import React, { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { DEMO_USERS } from '@/data/demo-dataset';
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
  // Strictly in-memory demonstration session — zero passwords/tokens persisted in browser storage.
  const [isSignedIn, setIsSignedIn] = useState(true);
  const [currentUser, setCurrentUser] = useState<PlatformUser>(DEMO_USERS[1]); // Maya Lin (Pentester)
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

  const switchDemoRole = useCallback((role: UserRole) => {
    const matched = DEMO_USERS.find((u) => u.role === role) ?? DEMO_USERS[0];
    setCurrentUser(matched);
    setIsSignedIn(true);
  }, []);

  const signInDemoPersona = useCallback(
    (params: { email: string; role: UserRole; workflowMode: WorkflowExperienceMode }) => {
      const template = DEMO_USERS.find((u) => u.role === params.role) ?? DEMO_USERS[1];
      setCurrentUser({
        ...template,
        email: params.email,
      });
      setWorkflowMode(params.workflowMode);
      setIsSignedIn(true);
    },
    [],
  );

  const signOutDemo = useCallback(() => {
    setIsSignedIn(false);
  }, []);

  const updateSimulation = useCallback((patch: Partial<DemoSimulationConfig>) => {
    const next = vaptApi.updateSimulationConfig(patch);
    setSimulation(next);
  }, []);

  const value = useMemo<AppSessionState>(
    () => ({
      isSignedIn,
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
