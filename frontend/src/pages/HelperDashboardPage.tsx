import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  UserCheck,
  AlertTriangle,
  Wifi,
  WifiOff,
  RefreshCw,
  CheckCircle2,
  XCircle,
  ExternalLink,
  ShieldAlert,
} from 'lucide-react';
import { apiFetchBlob, apiRequest } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { NoticeCase } from '../types';
import { PriorityBadge, StatusBadge } from '../components/StatusBadge';

interface OfflineQueuedReview {
  idempotency_key: string;
  case_id: string;
  saved_at: string;
  review: {
    decision: string;
    helper_comments: string;
    corrected_scheme_name?: string;
    corrected_notice_category?: string;
    corrected_reason?: string;
    corrected_recommended_action?: string;
    corrected_deadline_text?: string;
    notify_citizen: boolean;
    idempotency_key: string;
  };
}

const OFFLINE_QUEUE_KEY = 'samjhao_helper_offline_queue';

export const HelperDashboardPage: React.FC = () => {
  const { user } = useAuth();
  const [cases, setCases] = useState<NoticeCase[]>([]);
  const [selected, setSelected] = useState<NoticeCase | null>(null);
  const [filterStatus, setFilterStatus] = useState<'pending' | 'urgent' | 'all'>('pending');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);

  // Editable review form fields
  const [schemeName, setSchemeName] = useState('');
  const [category, setCategory] = useState('');
  const [reason, setReason] = useState('');
  const [recommendedAction, setRecommendedAction] = useState('');
  const [deadlineText, setDeadlineText] = useState('');
  const [comments, setComments] = useState('');

  // Offline-Friendly Helper Mode
  const [simulateOffline, setSimulateOffline] = useState(!navigator.onLine);
  const [offlineQueue, setOfflineQueue] = useState<OfflineQueuedReview[]>(() => {
    try {
      return JSON.parse(localStorage.getItem(OFFLINE_QUEUE_KEY) || '[]');
    } catch {
      return [];
    }
  });

  const saveOfflineQueue = (next: OfflineQueuedReview[]) => {
    setOfflineQueue(next);
    localStorage.setItem(OFFLINE_QUEUE_KEY, JSON.stringify(next));
  };

  const loadCases = async () => {
    setLoading(true);
    setError(null);
    try {
      const list = await apiRequest<NoticeCase[]>(`/api/helper/cases?filter_status=${filterStatus}`);
      setCases(list);
      // Cache case summaries for offline viewing
      localStorage.setItem('samjhao_helper_cached_cases', JSON.stringify(list));
      if (list.length === 0) {
        setSelected(null);
      } else if (!selected || !list.some((c) => c.case_id === selected.case_id)) {
        selectCase(list[0].case_id);
      }
    } catch (e: any) {
      const cached = localStorage.getItem('samjhao_helper_cached_cases');
      if (cached) {
        try {
          setCases(JSON.parse(cached));
        } catch {
          // ignore corrupted cache
        }
      }
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  const openUploadedDocument = async (caseId: string) => {
    setError(null);
    try {
      const blob = await apiFetchBlob(`/api/cases/${caseId}/document`);
      const url = URL.createObjectURL(blob);
      window.open(url, '_blank', 'noopener,noreferrer');
    } catch (e: any) {
      setError(e?.message || 'Could not open uploaded notice file.');
    }
  };

  const selectCase = async (caseId: string) => {
    try {
      const detail = await apiRequest<NoticeCase>(`/api/helper/cases/${caseId}`);
      setSelected(detail);
      setSchemeName(detail.scheme_name || '');
      setCategory(detail.notice_category || '');
      setReason(detail.hold_or_rejection_reason || '');
      setRecommendedAction(detail.recommended_action || '');
      setDeadlineText(detail.deadline_text || '');
      setComments(detail.helper_comments || '');
    } catch (e: any) {
      setError(e.message);
    }
  };

  useEffect(() => {
    if (user && (user.role === 'helper' || user.role === 'admin')) {
      loadCases();
    } else {
      setLoading(false);
    }
  }, [user, filterStatus]);

  const submitReview = async (decision: 'approved' | 'corrected' | 'rejected') => {
    if (!selected) return;
    setMsg(null);
    setError(null);
    const idempKey = `helper-${selected.case_id}-${Date.now()}`;
    const reviewPayload = {
      decision,
      helper_comments: comments || `Helper marked case as ${decision}.`,
      corrected_scheme_name: schemeName,
      corrected_notice_category: category,
      corrected_reason: reason,
      corrected_recommended_action: recommendedAction,
      corrected_deadline_text: deadlineText,
      notify_citizen: true,
      idempotency_key: idempKey,
    };

    if (simulateOffline) {
      const queued: OfflineQueuedReview = {
        idempotency_key: idempKey,
        case_id: selected.case_id,
        saved_at: new Date().toISOString(),
        review: reviewPayload,
      };
      saveOfflineQueue([...offlineQueue, queued]);
      setMsg(
        `Saved Locally (Pending Sync) for ${selected.case_id}. Will synchronize idempotently when online.`
      );
      return;
    }

    try {
      const res = await apiRequest<{ case: NoticeCase }>(
        `/api/helper/cases/${selected.case_id}/review`,
        {
          method: 'POST',
          body: JSON.stringify(reviewPayload),
        }
      );
      setSelected(res.case);
      setMsg(`Synchronized! Case ${selected.case_id} updated (${decision}) and citizen notified.`);
      loadCases();
    } catch (e: any) {
      setError(e.message);
    }
  };

  const syncOfflineReviews = async () => {
    if (offlineQueue.length === 0) return;
    setError(null);
    try {
      const res = await apiRequest<{ synced_count: number }>('/api/helper/sync-offline', {
        method: 'POST',
        body: JSON.stringify(offlineQueue),
      });
      saveOfflineQueue([]);
      setMsg(`Synchronized ${res.synced_count} offline review(s) with idempotency protection.`);
      loadCases();
    } catch (e: any) {
      setError(`Sync failed: ${e.message}`);
    }
  };

  if (!user || (user.role !== 'helper' && user.role !== 'admin')) {
    return (
      <div className="mx-auto max-w-xl px-4 py-16 text-center space-y-4">
        <ShieldAlert className="mx-auto h-12 w-12 text-amber-600" />
        <h1 className="text-2xl font-extrabold text-navy-900">
          Human Helper / Admin Authentication Required
        </h1>
        <p className="text-sm text-slate-600">
          Citizen and Helper access are strictly separated. Please sign in with a Verified Helper
          or Admin account.
        </p>
        <Link
          to="/helper/login"
          className="inline-block rounded-xl bg-navy-800 px-6 py-3 text-sm font-bold text-white"
        >
          Go to Helper Sign-In
        </Link>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-7xl px-4 py-8 space-y-6">
      {/* Header + Offline Controls */}
      <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <UserCheck className="h-6 w-6 text-navy-800" />
            <h1 className="text-2xl font-extrabold text-navy-900">
              Human-in-the-Loop Verification Dashboard
            </h1>
          </div>
          <p className="text-xs text-slate-600 mt-0.5">
            Review escalated cases, verify official RAG sources, edit extracted fields, and return
            verified guidance to citizens.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => setSimulateOffline((v) => !v)}
            className={`inline-flex items-center gap-1.5 rounded-xl px-3.5 py-2 text-xs font-bold border ${
              simulateOffline
                ? 'border-amber-400 bg-amber-100 text-amber-900'
                : 'border-emerald-300 bg-emerald-50 text-emerald-800'
            }`}
          >
            {simulateOffline ? <WifiOff className="h-4 w-4" /> : <Wifi className="h-4 w-4" />}
            <span>{simulateOffline ? 'Offline Mode (Local Queue)' : 'Online & Synced'}</span>
          </button>

          {offlineQueue.length > 0 && (
            <button
              type="button"
              onClick={syncOfflineReviews}
              disabled={simulateOffline}
              className="inline-flex items-center gap-1.5 rounded-xl bg-saffron-600 px-4 py-2 text-xs font-extrabold text-white disabled:opacity-50"
            >
              <RefreshCw className="h-4 w-4" />
              <span>Sync {offlineQueue.length} Local Review(s)</span>
            </button>
          )}
        </div>
      </div>

      {msg && <div className="rounded-xl bg-emerald-50 border border-emerald-200 p-3 text-sm font-bold text-emerald-900">{msg}</div>}
      {error && <div className="rounded-xl bg-red-50 border border-red-200 p-3 text-sm font-bold text-red-800">{error}</div>}

      <div className="grid gap-6 lg:grid-cols-12">
        {/* Case Queue */}
        <div className="lg:col-span-4 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm space-y-4">
          <div className="flex gap-1.5">
            {(['pending', 'urgent', 'all'] as const).map((f) => (
              <button
                key={f}
                type="button"
                onClick={() => setFilterStatus(f)}
                className={`flex-1 rounded-lg py-2 text-xs font-bold capitalize ${
                  filterStatus === f
                    ? 'bg-navy-800 text-white'
                    : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
                }`}
              >
                {f}
              </button>
            ))}
          </div>

          {loading ? (
            <div className="py-6 text-center text-xs text-slate-500">Loading queue...</div>
          ) : cases.length === 0 ? (
            <div className="py-6 text-center text-xs text-slate-500">No cases in this filter.</div>
          ) : (
            <div className="space-y-2 max-h-[600px] overflow-auto">
              {cases.map((c) => {
                const isQueuedOffline = offlineQueue.some((q) => q.case_id === c.case_id);
                return (
                  <button
                    key={c.case_id}
                    type="button"
                    onClick={() => selectCase(c.case_id)}
                    className={`w-full text-left rounded-xl border p-3 transition ${
                      selected?.case_id === c.case_id
                        ? 'border-navy-800 bg-navy-50'
                        : 'border-slate-200 hover:bg-slate-50'
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono text-xs font-extrabold text-navy-900">
                        {c.case_id}
                      </span>
                      <PriorityBadge priority={c.priority} />
                    </div>
                    <div className="mt-1 text-sm font-bold text-slate-900">{c.notice_category}</div>
                    <div className="text-xs text-slate-600 truncate">{c.scheme_name}</div>
                    <div className="mt-2 flex flex-wrap items-center gap-1.5">
                      <StatusBadge status={c.status} />
                      {isQueuedOffline && (
                        <span className="rounded bg-amber-100 px-2 py-0.5 text-[10px] font-bold text-amber-900">
                          Locally Saved (Pending Sync)
                        </span>
                      )}
                    </div>
                  </button>
                );
              })}
            </div>
          )}
        </div>

        {/* Review Workspace */}
        <div className="lg:col-span-8">
          {!selected ? (
            <div className="rounded-2xl border border-slate-200 bg-white p-10 text-center text-slate-500">
              Select a case from the queue to inspect and verify.
            </div>
          ) : (
            <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm space-y-5">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-4">
                <div>
                  <span className="font-mono text-sm font-extrabold text-navy-900">
                    {selected.case_id}
                  </span>
                  <h2 className="text-xl font-extrabold text-slate-900">
                    {selected.notice_category}
                  </h2>
                </div>
                <StatusBadge status={selected.status} />
              </div>

              {selected.escalation_reasons.length > 0 && (
                <div className="rounded-xl border border-amber-300 bg-amber-50 p-3 space-y-1">
                  <div className="flex items-center gap-1.5 text-xs font-extrabold text-amber-900">
                    <AlertTriangle className="h-4 w-4" />
                    <span>Escalation Triggers</span>
                  </div>
                  <ul className="list-disc pl-5 text-xs text-amber-900">
                    {selected.escalation_reasons.map((r, i) => (
                      <li key={i}>{r}</li>
                    ))}
                  </ul>
                </div>
              )}

              {/* Masked OCR + Uploaded Notice Preview */}
              <div className="grid gap-4 md:grid-cols-2">
                <div>
                  <div className="text-xs font-bold uppercase text-slate-500 mb-1">
                    Masked OCR Text (PII Protected)
                  </div>
                  <pre className="max-h-48 overflow-auto rounded-xl bg-slate-900 p-3 text-xs text-slate-100 whitespace-pre-wrap">
                    {selected.raw_ocr_text_masked}
                  </pre>
                </div>
                <div className="space-y-2">
                  <div className="text-xs font-bold uppercase text-slate-500">
                    Confidence & Official Source
                  </div>
                  <div className="rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs space-y-1">
                    <div>OCR: {Math.round((selected.confidence.ocr_extraction || 0) * 100)}%</div>
                    <div>Scheme Match: {Math.round((selected.confidence.scheme_identification || 0) * 100)}%</div>
                    <div>Rule Match: {Math.round((selected.confidence.rule_matching || 0) * 100)}%</div>
                    <div>Verification: <strong>{selected.rule_verification_status}</strong></div>
                  </div>
                  {selected.has_uploaded_file && (
                    <button
                      type="button"
                      onClick={() => openUploadedDocument(selected.case_id)}
                      className="inline-flex items-center gap-1 text-xs font-bold text-navy-700 underline"
                    >
                      <span>Open Uploaded Notice File</span>
                      <ExternalLink className="h-3 w-3" />
                    </button>
                  )}
                </div>
              </div>

              {/* Editable Extraction Fields */}
              <div className="grid gap-3 sm:grid-cols-2 pt-2 border-t border-slate-100">
                <div>
                  <label className="block text-xs font-bold text-slate-600 mb-1">Scheme Name</label>
                  <input
                    type="text"
                    value={schemeName}
                    onChange={(e) => setSchemeName(e.target.value)}
                    className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-bold text-slate-600 mb-1">Notice Category</label>
                  <input
                    type="text"
                    value={category}
                    onChange={(e) => setCategory(e.target.value)}
                    className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-bold text-slate-600 mb-1">Hold / Rejection Reason</label>
                  <input
                    type="text"
                    value={reason}
                    onChange={(e) => setReason(e.target.value)}
                    className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-bold text-slate-600 mb-1">Verified Deadline</label>
                  <input
                    type="text"
                    value={deadlineText}
                    onChange={(e) => setDeadlineText(e.target.value)}
                    className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>
                <div className="sm:col-span-2">
                  <label className="block text-xs font-bold text-slate-600 mb-1">Recommended Action</label>
                  <input
                    type="text"
                    value={recommendedAction}
                    onChange={(e) => setRecommendedAction(e.target.value)}
                    className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>
                <div className="sm:col-span-2">
                  <label className="block text-xs font-bold text-slate-600 mb-1">Helper Comments (Sent to Citizen)</label>
                  <textarea
                    rows={2}
                    value={comments}
                    onChange={(e) => setComments(e.target.value)}
                    placeholder="Add clear instructions or verification remarks for the citizen..."
                    className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>
              </div>

              <div className="flex flex-wrap gap-3">
                <button
                  type="button"
                  onClick={() => submitReview('approved')}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-indiaGreen-600 px-5 py-2.5 text-sm font-bold text-white hover:bg-indiaGreen-700"
                >
                  <CheckCircle2 className="h-4 w-4" />
                  <span>Approve & Notify Citizen</span>
                </button>
                <button
                  type="button"
                  onClick={() => submitReview('corrected')}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-navy-800 px-5 py-2.5 text-sm font-bold text-white hover:bg-navy-700"
                >
                  <span>Save Corrections & Return</span>
                </button>
                <button
                  type="button"
                  onClick={() => submitReview('rejected')}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-red-300 bg-red-50 px-4 py-2.5 text-sm font-bold text-red-700 hover:bg-red-100"
                >
                  <XCircle className="h-4 w-4" />
                  <span>Reject AI Advice</span>
                </button>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
