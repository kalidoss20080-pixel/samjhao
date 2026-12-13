import { NoticeCase } from '../types';

const API_BASE = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/+$/, '');
const CASE_TOKENS_KEY = 'samjhao_case_tokens';
const GUEST_CASES_KEY = 'samjhao_guest_cases';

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
  const match = path.match(/\/api\/cases\/(SAM-[A-Za-z0-9-]+)/i);
  if (!match) return null;
  try {
    const map = JSON.parse(localStorage.getItem(CASE_TOKENS_KEY) || '{}');
    return map[match[1].toUpperCase()] || null;
  } catch {
    return null;
  }
}

export function saveGuestCaseSummary(c: NoticeCase): void {
  if (!c?.case_id) return;
  try {
    const existing: NoticeCase[] = JSON.parse(localStorage.getItem(GUEST_CASES_KEY) || '[]');
    const filtered = existing.filter((item) => item.case_id !== c.case_id);
    const summary: NoticeCase = {
      id: c.id,
      case_id: c.case_id,
      preferred_language: c.preferred_language,
      source_type: c.source_type,
      original_filename: c.original_filename,
      has_uploaded_file: c.has_uploaded_file,
      file_deleted: c.file_deleted,
      file_expires_at: c.file_expires_at,
      consent_given: c.consent_given,
      consent_timestamp: c.consent_timestamp,
      status: c.status,
      priority: c.priority,
      scheme_name: c.scheme_name,
      notice_category: c.notice_category,
      hold_or_rejection_reason: c.hold_or_rejection_reason,
      deadline_text: c.deadline_text,
      deadline_status: c.deadline_status,
      confidence: c.confidence,
      escalation_triggered: c.escalation_triggered,
      escalation_reasons: c.escalation_reasons,
      rule_verification_status: c.rule_verification_status,
      processing_time_ms: c.processing_time_ms,
      human_reviewed: c.human_reviewed,
      created_at: c.created_at,
    };
    localStorage.setItem(GUEST_CASES_KEY, JSON.stringify([summary, ...filtered].slice(0, 15)));
  } catch {
    // ignore storage errors
  }
}

export function getGuestCaseSummaries(): NoticeCase[] {
  try {
    const parsed = JSON.parse(localStorage.getItem(GUEST_CASES_KEY) || '[]');
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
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

function handleUnauthorized(status: number) {
  if (status === 401 && getToken()) {
    localStorage.removeItem('samjhao_token');
    window.dispatchEvent(new Event('samjhao-auth-expired'));
  }
}

export async function apiRequest<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const headers = buildAuthHeaders(path, options.headers, options.body);
  let res: Response;
  try {
    res = await fetch(`${API_BASE}${path}`, {
      ...options,
      headers,
    });
  } catch {
    throw new Error('Unable to reach the SAMJHAO backend server. Please check your connection or try again shortly.');
  }

  handleUnauthorized(res.status);
  const contentType = (res.headers.get('content-type') || '').toLowerCase();

  if (!res.ok) {
    let errMsg = `Request failed (${res.status})`;
    if (contentType.includes('application/json')) {
      try {
        const data = await res.json();
        errMsg = data.detail || data.message || errMsg;
      } catch {
        // ignore json parse failure
      }
    } else if (res.status === 404 || res.status === 405) {
      errMsg = `Backend API endpoint unavailable (${res.status}). Please verify backend deployment and VITE_API_BASE_URL.`;
    }
    throw new Error(errMsg);
  }

  if (contentType.includes('text/html') || !contentType.includes('application/json')) {
    throw new Error(
      'Backend API returned an unexpected non-JSON response. Please ensure the backend server is connected (VITE_API_BASE_URL).'
    );
  }

  return res.json() as Promise<T>;
}

export async function apiFetchBlob(path: string): Promise<Blob> {
  const headers = buildAuthHeaders(path);
  headers.delete('Content-Type');
  let res: Response;
  try {
    res = await fetch(`${API_BASE}${path}`, { headers });
  } catch {
    throw new Error('Unable to reach the SAMJHAO backend server for file download.');
  }

  handleUnauthorized(res.status);
  const contentType = (res.headers.get('content-type') || '').toLowerCase();

  if (!res.ok) {
    let errMsg = `Download failed (${res.status})`;
    if (contentType.includes('application/json')) {
      try {
        const data = await res.json();
        errMsg = data.detail || data.message || errMsg;
      } catch {
        // ignore
      }
    }
    throw new Error(errMsg);
  }

  if (contentType.includes('text/html')) {
    throw new Error('File endpoint returned HTML instead of a document. Please check backend connection.');
  }

  return res.blob();
}

export function getApiUrl(path: string): string {
  return `${API_BASE}${path}`;
}
