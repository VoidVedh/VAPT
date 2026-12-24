export type BackendRole =
  | 'administrator'
  | 'pentester'
  | 'approver'
  | 'developer';

export interface BackendUser {
  id: string;
  name: string;
  email: string;
  role: BackendRole;
  team: string | null;
  status: 'active';
}

export interface BackendEnvelope<T> {
  data: T;
  provenance: 'backend';
  fetchedAt: string;
}

export class BackendApiError extends Error {
  constructor(
    message: string,
    public readonly status: number,
  ) {
    super(message);
    this.name = 'BackendApiError';
  }
}

interface Session {
  token: string;
  expiresAt: number;
}

interface RequestOptions {
  method?: 'GET' | 'POST' | 'PATCH' | 'PUT' | 'DELETE';
  body?: unknown;
}

let session: Session | null = null;
let generation = 0;

const invalidationListeners = new Set<() => void>();

export function subscribeSessionInvalidation(
  listener: () => void,
): () => void {
  invalidationListeners.add(listener);

  return () => {
    invalidationListeners.delete(listener);
  };
}

function clearSession(): void {
  session = null;
  generation++;

  for (const listener of invalidationListeners) {
    listener();
  }
}

function requireSession(): Session {
  if (!session || Date.now() >= session.expiresAt) {
    if (session) clearSession();

    throw new BackendApiError(
      'Authentication required.',
      401,
    );
  }

  return session;
}

function isObject(
  value: unknown,
): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null;
}

function validateUser(value: unknown): BackendUser {
  if (
    !isObject(value) ||
    typeof value.id !== 'string' ||
    typeof value.name !== 'string' ||
    typeof value.email !== 'string' ||
    (
      value.role !== 'administrator' &&
      value.role !== 'pentester' &&
      value.role !== 'approver' &&
      value.role !== 'developer'
    ) ||
    (
      value.team !== null &&
      typeof value.team !== 'string'
    ) ||
    value.status !== 'active'
  ) {
    throw new BackendApiError(
      'Invalid backend user response.',
      502,
    );
  }

  return {
    id: value.id,
    name: value.name,
    email: value.email,
    role: value.role,
    team: value.team,
    status: value.status,
  };
}

async function request(
  path: string,
  options: RequestOptions = {},
  token?: string,
): Promise<Response> {
  if (
    !path.startsWith('/') ||
    path.startsWith('//') ||
    /[\\\u0000-\u001f\u007f#]/.test(path)
  ) {
    throw new BackendApiError('Invalid API path.', 400);
  }

  const url = new URL(
    `/api/v1${path}`,
    'http://local.invalid',
  );

  if (!url.pathname.startsWith('/api/v1/')) {
    throw new BackendApiError('Invalid API path.', 400);
  }

  const headers: Record<string, string> = {
    Accept: 'application/json',
  };

  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  if (options.body !== undefined) {
    headers['Content-Type'] = 'application/json';
  }

  let response: Response;

  try {
    response = await fetch(url.pathname + url.search, {
      method: options.method ?? 'GET',
      headers,
      body: options.body === undefined
        ? undefined
        : JSON.stringify(options.body),
      cache: 'no-store',
      credentials: 'omit',
      redirect: 'error',
    });
  } catch {
    throw new BackendApiError(
      'Unable to connect to the backend.',
      503,
    );
  }

  if (!response.ok) {
    const message =
      response.status === 401
        ? 'Invalid credentials or expired session.'
        : response.status === 403
          ? 'Insufficient permissions.'
          : `Backend request failed (${response.status}).`;

    throw new BackendApiError(message, response.status);
  }

  return response;
}

async function readEnvelope<T>(
  response: Response,
): Promise<BackendEnvelope<T>> {
  let value: unknown;

  try {
    value = await response.json();
  } catch {
    throw new BackendApiError(
      'Invalid backend JSON response.',
      502,
    );
  }

  if (
    !isObject(value) ||
    value.provenance !== 'backend' ||
    typeof value.fetchedAt !== 'string' ||
    !Object.prototype.hasOwnProperty.call(value, 'data')
  ) {
    throw new BackendApiError(
      'Invalid backend response envelope.',
      502,
    );
  }

  return {
    data: value.data as T,
    provenance: 'backend',
    fetchedAt: value.fetchedAt,
  };
}

export async function backendRequest<T>(
  path: string,
  options: RequestOptions = {},
): Promise<BackendEnvelope<T>> {
  const current = requireSession();

  try {
    const response = await request(
      path,
      options,
      current.token,
    );

    const envelope = await readEnvelope<T>(response);

    if (session !== current) {
      throw new BackendApiError(
        'Session changed during request.',
        401,
      );
    }

    return envelope;
  } catch (error) {
    if (
      error instanceof BackendApiError &&
      error.status === 401 &&
      session === current
    ) {
      clearSession();
    }

    throw error;
  }
}

export const authApi = {
  getExpiresAt(): number | null {
    return session?.expiresAt ?? null;
  },

  async login(
    email: string,
    password: string,
  ): Promise<BackendUser> {
    if (session && Date.now() < session.expiresAt) {
      throw new BackendApiError(
        'Sign out before starting another session.',
        409,
      );
    }

    if (session) clearSession();

    const attempt = ++generation;

    const response = await request('/auth/login', {
      method: 'POST',
      body: { email: email.trim(), password },
    });

    const envelope = await readEnvelope<unknown>(response);
    const data = envelope.data;

    if (
      !isObject(data) ||
      typeof data.accessToken !== 'string' ||
      !/^[A-Za-z0-9_-]{43}$/.test(data.accessToken) ||
      data.tokenType !== 'Bearer' ||
      typeof data.expiresIn !== 'number' ||
      !Number.isSafeInteger(data.expiresIn) ||
      data.expiresIn <= 0
    ) {
      throw new BackendApiError(
        'Invalid authentication response.',
        502,
      );
    }

    const user = validateUser(data.user);

    if (attempt !== generation) {
      throw new BackendApiError(
        'Authentication attempt cancelled.',
        401,
      );
    }

    session = {
      token: data.accessToken,
      expiresAt: Date.now() + data.expiresIn * 1000,
    };

    return user;
  },

  async me(): Promise<BackendUser> {
    const response = await backendRequest<unknown>(
      '/auth/me',
    );

    return validateUser(response.data);
  },

  async logout(): Promise<void> {
    const current = session;

    clearSession();

    if (!current) return;

    try {
      const response = await request(
        '/auth/logout',
        { method: 'POST' },
        current.token,
      );

      if (response.status !== 204) {
        throw new BackendApiError(
          'Unexpected logout response.',
          502,
        );
      }
    } catch (error) {
      if (
        error instanceof BackendApiError &&
        error.status === 401
      ) {
        return;
      }

      throw error;
    }
  },
};
