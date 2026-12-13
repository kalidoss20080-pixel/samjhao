import React, { useEffect, useState } from 'react';
import { BarChart3, Clock, AlertTriangle, CheckCircle2, ShieldAlert, RefreshCw } from 'lucide-react';
import { apiRequest } from '../api/client';
import { AnalyticsSummary } from '../types';

export const AnalyticsPage: React.FC = () => {
  const [data, setData] = useState<AnalyticsSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadAnalytics = () => {
    setLoading(true);
    setError(null);
    apiRequest<AnalyticsSummary>('/api/analytics/summary')
      .then((res) => setData(res))
      .catch((e) => {
        setData(null);
        setError(e?.message || 'Could not load analytics.');
      })
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadAnalytics();
  }, []);

  if (loading) return <div className="p-12 text-center text-slate-500">Loading live analytics...</div>;
  if (error || !data) {
    return (
      <div className="mx-auto max-w-2xl px-4 py-12 text-center space-y-4">
        <div className="rounded-2xl border border-red-200 bg-red-50 p-6 text-sm font-bold text-red-800">
          {error || 'Could not load analytics.'}
        </div>
        <button
          type="button"
          onClick={loadAnalytics}
          className="inline-flex items-center gap-2 rounded-xl bg-navy-800 px-5 py-2.5 text-sm font-bold text-white hover:bg-navy-700"
        >
          <RefreshCw className="h-4 w-4" />
          <span>Retry</span>
        </button>
      </div>
    );
  }

  const maxCat = Math.max(1, ...data.category_distribution.map((c) => c.count));
  const maxLang = Math.max(1, ...data.language_distribution.map((l) => l.count));

  return (
    <div className="mx-auto max-w-7xl px-4 py-8 space-y-6">
      <div className="flex items-center justify-between flex-wrap gap-2">
        <div>
          <h1 className="text-2xl font-extrabold text-navy-900">
            SAMJHAO Real-Time Operations Analytics
          </h1>
          <p className="text-xs text-slate-500">
            Computed directly from SQLite/PostgreSQL database records (no hardcoded statistics)
          </p>
        </div>
      </div>

      {/* KPI Cards */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {[
          { label: 'Total Cases Received', val: data.total_cases, icon: BarChart3, color: 'text-navy-800' },
          { label: 'Processed Successfully', val: data.processed_successfully, icon: CheckCircle2, color: 'text-indiaGreen-600' },
          { label: 'Awaiting Verification', val: data.awaiting_verification, icon: ShieldAlert, color: 'text-amber-600' },
          { label: 'Resolved Cases', val: data.resolved, icon: CheckCircle2, color: 'text-emerald-700' },
        ].map(({ label, val, icon: Icon, color }) => (
          <div key={label} className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold uppercase text-slate-500">{label}</span>
              <Icon className={`h-5 w-5 ${color}`} />
            </div>
            <div className="mt-2 text-3xl font-extrabold text-slate-900">{val}</div>
          </div>
        ))}
      </div>

      {/* Secondary Rate Cards */}
      <div className="grid gap-4 sm:grid-cols-3">
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex items-center gap-2 text-xs font-bold uppercase text-slate-500">
            <Clock className="h-4 w-4 text-navy-700" />
            <span>Average Processing Time</span>
          </div>
          <div className="mt-2 text-2xl font-extrabold text-navy-900">
            {data.avg_processing_time_ms} ms
          </div>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="text-xs font-bold uppercase text-slate-500">OCR Low-Confidence Rate</div>
          <div className="mt-2 text-2xl font-extrabold text-amber-700">{data.ocr_failure_rate}%</div>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="text-xs font-bold uppercase text-slate-500">Human Escalation Rate</div>
          <div className="mt-2 text-2xl font-extrabold text-saffron-600">
            {data.human_escalation_rate}%
          </div>
        </div>
      </div>

      {/* Charts */}
      <div className="grid gap-6 lg:grid-cols-2">
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm space-y-4">
          <h2 className="text-lg font-extrabold text-navy-900">Notice Categories</h2>
          {data.category_distribution.length === 0 ? (
            <p className="text-sm text-slate-500">No notice cases recorded yet.</p>
          ) : (
            <div className="space-y-3">
              {data.category_distribution.map((item) => (
                <div key={item.name} className="space-y-1">
                  <div className="flex justify-between text-xs font-bold text-slate-700">
                    <span>{item.name}</span>
                    <span>{item.count}</span>
                  </div>
                  <div className="h-3 w-full rounded-full bg-slate-100 overflow-hidden">
                    <div
                      className="h-full rounded-full bg-navy-800"
                      style={{ width: `${(item.count / maxCat) * 100}%` }}
                    />
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm space-y-4">
          <h2 className="text-lg font-extrabold text-navy-900">Citizen Language Distribution</h2>
          {data.language_distribution.length === 0 ? (
            <p className="text-sm text-slate-500">No language statistics recorded yet.</p>
          ) : (
            <div className="space-y-3">
              {data.language_distribution.map((item) => (
                <div key={item.name} className="space-y-1">
                  <div className="flex justify-between text-xs font-bold text-slate-700">
                    <span>{item.name}</span>
                    <span>{item.count}</span>
                  </div>
                  <div className="h-3 w-full rounded-full bg-slate-100 overflow-hidden">
                    <div
                      className="h-full rounded-full bg-saffron-600"
                      style={{ width: `${(item.count / maxLang) * 100}%` }}
                    />
                  </div>
                </div>
              ))}
            </div>
          )}

          <div className="pt-4 border-t border-slate-100">
            <div className="flex items-center gap-2 text-xs font-extrabold uppercase text-red-700 mb-2">
              <AlertTriangle className="h-4 w-4" />
              <span>Smart Deadline Alerts</span>
            </div>
            <div className="grid grid-cols-3 gap-2 text-center">
              <div className="rounded-xl bg-amber-50 p-2.5">
                <div className="text-lg font-extrabold text-amber-800">
                  {data.deadline_alerts.urgent}
                </div>
                <div className="text-[11px] font-bold text-amber-900">Urgent</div>
              </div>
              <div className="rounded-xl bg-red-50 p-2.5">
                <div className="text-lg font-extrabold text-red-800">
                  {data.deadline_alerts.overdue}
                </div>
                <div className="text-[11px] font-bold text-red-900">Overdue</div>
              </div>
              <div className="rounded-xl bg-purple-50 p-2.5">
                <div className="text-lg font-extrabold text-purple-800">
                  {data.deadline_alerts.conflict}
                </div>
                <div className="text-[11px] font-bold text-purple-900">Conflicts</div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
