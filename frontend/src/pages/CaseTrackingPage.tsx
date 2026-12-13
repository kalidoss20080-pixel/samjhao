import React, { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { Search, CheckCircle2, Clock, MessageSquare, ArrowRight } from 'lucide-react';
import { apiRequest } from '../api/client';
import { StatusBadge, PriorityBadge } from '../components/StatusBadge';
import { TimelineEvent } from '../types';

const STATUS_STEPS = [
  'Uploaded',
  'Processing',
  'AI Analysis Completed',
  'Awaiting Human Verification',
  'Verification Completed',
  'Action Required',
  'Resolved',
];

interface TrackResponse {
  case_id: string;
  status: string;
  priority: string;
  scheme_name: string;
  notice_category: string;
  deadline_text: string;
  deadline_status: string;
  escalation_triggered: boolean;
  human_reviewed: boolean;
  helper_comments?: string | null;
  created_at?: string;
  timeline: TimelineEvent[];
  sms_notifications: Array<{
    id: number;
    recipient_masked: string;
    message: string;
    provider_mode: string;
    delivery_status: string;
    created_at?: string;
  }>;
}

export const CaseTrackingPage: React.FC = () => {
  const { caseId: routeCaseId } = useParams<{ caseId: string }>();
  const [queryId, setQueryId] = useState(routeCaseId || '');
  const [data, setData] = useState<TrackResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const fetchTrack = async (cid: string) => {
    const clean = cid.trim().toUpperCase();
    if (!clean) {
      setError('Please enter a valid SAMJHAO Case ID (e.g., SAM-2026-0001).');
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const res = await apiRequest<TrackResponse>(`/api/cases/track/${clean}`);
      setData(res);
    } catch (e: any) {
      setData(null);
      setError(e.message || 'Case not found.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (routeCaseId) {
      setQueryId(routeCaseId);
      fetchTrack(routeCaseId);
    }
  }, [routeCaseId]);

  const timelineStatuses = new Set(data ? data.timeline.map((ev) => ev.status) : []);

  return (
    <div className="mx-auto max-w-5xl px-4 py-8 space-y-6">
      <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm space-y-4">
        <h1 className="text-2xl font-extrabold text-navy-900">Case Tracking & SMS Alerts</h1>
        <p className="text-sm text-slate-600">
          Enter your unique SAMJHAO Case ID (for example <code className="font-mono font-bold">SAM-2026-0001</code>) to see live status, verification updates, and SMS logs.
        </p>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            fetchTrack(queryId);
          }}
          className="flex flex-wrap gap-2"
        >
          <input
            type="text"
            value={queryId}
            onChange={(e) => setQueryId(e.target.value)}
            placeholder="SAM-2026-0001"
            className="flex-1 min-w-[220px] rounded-xl border-2 border-slate-200 px-4 py-3 font-mono text-base font-bold uppercase focus:border-navy-700 focus:outline-none"
          />
          <button
            type="submit"
            disabled={loading}
            className="inline-flex items-center gap-2 rounded-xl bg-navy-800 px-6 py-3 text-sm font-bold text-white hover:bg-navy-700"
          >
            <Search className="h-4 w-4" />
            <span>{loading ? 'Searching...' : 'Track Case'}</span>
          </button>
        </form>

        {error && <div className="rounded-xl bg-red-50 p-3 text-sm font-bold text-red-700">{error}</div>}
      </div>

      {data && (
        <div className="space-y-6 animate-fade-up">
          {/* Summary + Status Stepper */}
          <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm space-y-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex flex-wrap items-center gap-2.5">
                <span className="rounded-lg bg-navy-900 px-3 py-1 font-mono text-sm font-bold text-white">
                  {data.case_id}
                </span>
                <StatusBadge status={data.status} />
                <PriorityBadge priority={data.priority} />
              </div>

              <Link
                to={`/cases/${data.case_id}`}
                className="inline-flex items-center gap-1.5 text-sm font-bold text-navy-800 hover:underline"
              >
                <span>Open Full Analysis</span>
                <ArrowRight className="h-4 w-4" />
              </Link>
            </div>

            <div>
              <div className="text-lg font-extrabold text-slate-900">
                {data.notice_category} — {data.scheme_name}
              </div>
              <div className="text-xs text-slate-600 mt-0.5">
                Deadline: <strong>{data.deadline_text}</strong>
              </div>
            </div>

            {/* 7-Stage Status Bar */}
            <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-2 pt-2">
              {STATUS_STEPS.map((st) => {
                const current = data.status === st;
                const reached = current || timelineStatuses.has(st);
                return (
                  <div
                    key={st}
                    className={`rounded-xl border p-2.5 text-center text-[11px] font-bold ${
                      current
                        ? 'border-navy-800 bg-navy-800 text-white shadow'
                        : reached
                        ? 'border-indiaGreen-600/30 bg-indiaGreen-50 text-indiaGreen-700'
                        : 'border-slate-200 bg-slate-50 text-slate-400'
                    }`}
                  >
                    {st}
                  </div>
                );
              })}
            </div>

            {data.helper_comments && (
              <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-950">
                <strong>Helper Comment:</strong> {data.helper_comments}
              </div>
            )}
          </div>

          <div className="grid gap-6 lg:grid-cols-12">
            {/* Case History Timeline */}
            <div className="lg:col-span-7 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm space-y-4">
              <h2 className="text-lg font-extrabold text-navy-900">Case History Timeline</h2>
              <div className="space-y-4 border-l-2 border-navy-200 pl-4">
                {data.timeline.map((ev) => (
                  <div key={ev.id} className="relative">
                    <div className="absolute -left-[23px] top-1 h-3 w-3 rounded-full bg-navy-800 ring-4 ring-white" />
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="text-sm font-extrabold text-navy-900">{ev.title}</span>
                      <span className="text-[11px] font-medium text-slate-500">
                        {ev.created_at ? new Date(ev.created_at).toLocaleString() : ''}
                      </span>
                    </div>
                    <p className="mt-0.5 text-xs text-slate-600">{ev.description}</p>
                    <div className="mt-1 text-[11px] font-semibold text-slate-400">
                      Actor: {ev.actor_name} ({ev.actor_role})
                    </div>
                  </div>
                ))}
              </div>
            </div>

            {/* SMS Notification Simulator Log */}
            <div className="lg:col-span-5 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm space-y-4">
              <div className="flex items-center gap-2">
                <MessageSquare className="h-5 w-5 text-saffron-600" />
                <h2 className="text-lg font-extrabold text-navy-900">SMS Notification Log</h2>
              </div>
              <p className="text-xs text-slate-500">
                Uses configured SMS gateway when credentials are set; otherwise runs a clearly
                labeled local SMS simulator.
              </p>

              <div className="space-y-3">
                {data.sms_notifications.length === 0 ? (
                  <div className="text-sm text-slate-500">No SMS logs for this case yet.</div>
                ) : (
                  data.sms_notifications.map((sms) => (
                    <div
                      key={sms.id}
                      className="rounded-xl border border-slate-200 bg-slate-50 p-3 space-y-1"
                    >
                      <div className="flex items-center justify-between text-[11px] font-bold">
                        <span className="rounded bg-amber-100 px-2 py-0.5 text-amber-900">
                          {sms.provider_mode}
                        </span>
                        <span className="text-slate-500">To: {sms.recipient_masked}</span>
                      </div>
                      <p className="text-xs font-medium text-slate-800">{sms.message}</p>
                      <div className="text-[10px] text-slate-400">
                        {sms.delivery_status} •{' '}
                        {sms.created_at ? new Date(sms.created_at).toLocaleString() : ''}
                      </div>
                    </div>
                  ))
                )}
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
