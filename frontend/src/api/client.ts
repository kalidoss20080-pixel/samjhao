const API_BASE = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/+$/, '');
const CASE_TOKENS_KEY = 'samjhao_case_tokens';

export function getToken(): string | null {
  return localStorage.getItem('samjhao_token');
}

export function saveCaseAccessToken(caseId: string, token?: string): void {
  if (!caseId || !token) return;
  try {
    const map = JSON.parse(localStorage.getItem(CASE_TOKENS_KEY) || '{}');
    map[caseId] = token;
    localStorage.setItem(CASE_TOKENS_KEY, JSON.stringify(map));
  } catch {
    // ignore storage errors
  }
}

export function getCaseAccessTokenFromPath(path: string): string | null {
  const match = path.match(/\/api\/cases\/(SAM-[A-Za-z0-9-]+)/);
  if (!match) return null;
  try {
    const map = JSON.parse(localStorage.getItem(CASE_TOKENS_KEY) || '{}');
    return map[match[1]] || null;
  } catch {
    return null;
  }
}

function buildAuthHeaders(path: string, initialHeaders?: HeadersInit, body?: BodyInit | null): Headers {
  const token = getToken();
  const caseToken = getCaseAccessTokenFromPath(path);
  const headers = new Headers(initialHeaders || {});
  if (!(body instanceof FormData) && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }
  if (token) {
    headers.set('Authorization', `Bearer ${token}`);
  }
  if (caseToken) {
    headers.set('X-Case-Token', caseToken);
  }
  return headers;
}

export async function apiRequest<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const headers = buildAuthHeaders(path, options.headers, options.body);
  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (!res.ok) {
    let errMsg = `Request failed (${res.status})`;
    try {
      const data = await res.json();
      errMsg = data.detail || data.message || errMsg;
    } catch {
      // ignore non-json error
    }
    throw new Error(errMsg);
  }
  return res.json() as Promise<T>;
}

export async function apiFetchBlob(path: string): Promise<Blob> {
  const headers = buildAuthHeaders(path);
  headers.delete('Content-Type');
  const res = await fetch(`${API_BASE}${path}`, { headers });
  if (!res.ok) {
    throw new Error(`Download failed (${res.status})`);
  }
  return res.blob();
}

export function getApiUrl(path: string): string {
  return `${API_BASE}${path}`;
}
