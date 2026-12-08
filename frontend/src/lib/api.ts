/**
 * Small fetch wrapper. Cookies carry the session (httpOnly, never readable from JS).
 * On an expired access token it refreshes once and retries. Errors arrive as RFC 9457 problems.
 */
export interface Problem {
  status: number;
  code: string;
  detail?: string;
  errors?: Record<string, string[]>;
}

export class ApiError extends Error {
  constructor(public readonly problem: Problem) {
    super(problem.detail ?? problem.code);
  }
  get status() {
    return this.problem.status;
  }
  get code() {
    return this.problem.code;
  }
}

let refreshing: Promise<boolean> | null = null;

async function refresh(): Promise<boolean> {
  refreshing ??= fetch('/api/v1/auth/refresh', { method: 'POST', credentials: 'include' })
    .then((r) => r.ok)
    .finally(() => setTimeout(() => (refreshing = null), 0));
  return refreshing;
}

export async function api<T = unknown>(path: string, init: { method?: string; body?: unknown; query?: Record<string, string | number | undefined | null>; headers?: Record<string, string> } = {}, retry = true): Promise<T> {
  const qs = init.query
    ? '?' + new URLSearchParams(Object.entries(init.query).filter(([, v]) => v !== undefined && v !== null && v !== '').map(([k, v]) => [k, String(v)])).toString()
    : '';
  const res = await fetch(`/api/v1${path}${qs}`, {
    method: init.method ?? 'GET',
    credentials: 'include',
    headers: { ...(init.body !== undefined ? { 'Content-Type': 'application/json' } : {}), ...init.headers },
    body: init.body !== undefined ? JSON.stringify(init.body) : undefined,
  });
  if (res.status === 401 && retry && !path.startsWith('/auth/') && !path.startsWith('/portal/')) {
    if (await refresh()) return api<T>(path, init, false);
  }
  if (!res.ok) {
    let problem: Problem = { status: res.status, code: 'error' };
    try {
      problem = await res.json();
    } catch {
      /* not JSON */
    }
    throw new ApiError({ ...problem, status: res.status });
  }
  if (res.status === 204) return undefined as T;
  const type = res.headers.get('content-type') ?? '';
  return (type.includes('json') ? res.json() : res.text()) as Promise<T>;
}

/** Multipart upload (documents). The browser sets the boundary header itself. */
export async function upload<T = unknown>(path: string, form: FormData, headers?: Record<string, string>): Promise<T> {
  const res = await fetch(`/api/v1${path}`, { method: 'POST', credentials: 'include', body: form, headers });
  if (!res.ok) {
    let problem: Problem = { status: res.status, code: 'error' };
    try {
      problem = await res.json();
    } catch {
      /* not JSON */
    }
    throw new ApiError({ ...problem, status: res.status });
  }
  return res.json() as Promise<T>;
}

/** Server-side fetch for public pages (SEO): talks to the API directly inside the network. */
export async function serverApi<T>(path: string): Promise<T | null> {
  const base = process.env.API_INTERNAL_URL ?? 'http://localhost:4720';
  try {
    const res = await fetch(`${base}/api/v1${path}`, { next: { revalidate: 60 } });
    if (!res.ok) return null;
    return (await res.json()) as T;
  } catch {
    return null;
  }
}
