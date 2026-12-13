import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Camera,
  FileUp,
  MessageSquareText,
  FileSearch,
  Clock,
  ChevronRight,
  Shield,
  AlertTriangle,
} from 'lucide-react';
import { apiRequest, getGuestCaseSummaries } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { NoticeCase } from '../types';
import { StatusBadge, PriorityBadge } from '../components/StatusBadge';
import { VoiceAssistant } from '../components/VoiceAssistant';
import { UI_STRINGS } from '../i18n/uiTranslations';

export const CitizenDashboardPage: React.FC = () => {
  const { user, preferredLang } = useAuth();
  const [cases, setCases] = useState<NoticeCase[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const t = UI_STRINGS[preferredLang] || UI_STRINGS.en;

  useEffect(() => {
    setLoading(true);
    setError(null);
    apiRequest<NoticeCase[]>('/api/cases')
      .then((apiCases) => {
        if (!user) {
          const guestLocal = getGuestCaseSummaries();
          const seen = new Set(apiCases.map((c) => c.case_id));
          setCases([...apiCases, ...guestLocal.filter((g) => !seen.has(g.case_id))]);
        } else {
          setCases(apiCases);
        }
      })
      .catch((e) => {
        if (!user) {
          const guestLocal = getGuestCaseSummaries();
          if (guestLocal.length > 0) setCases(guestLocal);
        }
        setError(e.message);
      })
      .finally(() => setLoading(false));
  }, [user]);

  return (
    <div className="mx-auto max-w-7xl px-4 py-8 space-y-8">
      {/* Citizen Welcome Banner */}
      <div className="rounded-3xl bg-navy-900 p-6 sm:p-8 text-white shadow-lg flex flex-col lg:flex-row lg:items-center lg:justify-between gap-6">
        <div className="space-y-2">
          <div className="inline-flex items-center gap-2 rounded-full bg-white/10 px-3 py-1 text-xs font-semibold text-saffron-100">
            <Shield className="h-4 w-4" />
            <span>Citizen Assistance Portal • Simple, Private & Verified</span>
          </div>
          <h1 className="text-2xl sm:text-3xl font-extrabold">
            {user ? `Welcome, ${user.full_name}` : t.citizenWelcome}
          </h1>
          <p className="text-slate-200 text-base max-w-2xl">
            {t.citizenSubtitle}
          </p>
        </div>

        <Link
          to="/upload"
          className="inline-flex items-center justify-center gap-2 rounded-2xl bg-saffron-600 px-6 py-4 text-lg font-extrabold text-white shadow-md hover:bg-saffron-500 transition"
        >
          <FileUp className="h-6 w-6" />
          <span>{t.checkNewNotice}</span>
        </Link>
      </div>

      {/* Large Accessible Action Cards (Elderly & Low-Digital-Literacy Friendly) */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {[
          {
            to: '/upload?mode=upload',
            icon: FileUp,
            title: 'Upload Notice Photo / PDF',
            sub: 'JPG, PNG or PDF document',
            color: 'bg-blue-50 text-blue-700 border-blue-200',
          },
          {
            to: '/upload?mode=camera',
            icon: Camera,
            title: 'Take Photo with Camera',
            sub: 'Scan paper letter directly',
            color: 'bg-emerald-50 text-emerald-700 border-emerald-200',
          },
          {
            to: '/upload?mode=sms',
            icon: MessageSquareText,
            title: 'Paste SMS / Message',
            sub: 'Pension, PM-KISAN or NSP SMS',
            color: 'bg-saffron-50 text-saffron-600 border-orange-200',
          },
          {
            to: '/track',
            icon: FileSearch,
            title: 'Track My Case Status',
            sub: 'Enter Case ID (e.g. SAM-2026-0001)',
            color: 'bg-purple-50 text-purple-700 border-purple-200',
          },
        ].map(({ to, icon: Icon, title, sub, color }) => (
          <Link
            key={title}
            to={to}
            className="group flex flex-col justify-between rounded-2xl border-2 border-slate-200 bg-white p-6 shadow-sm transition hover:border-navy-700 hover:shadow-md"
          >
            <div className={`flex h-14 w-14 items-center justify-center rounded-2xl border ${color}`}>
              <Icon className="h-7 w-7" />
            </div>
            <div className="mt-4">
              <h2 className="text-lg font-bold text-navy-900 group-hover:text-navy-700">
                {title}
              </h2>
              <p className="mt-1 text-sm text-slate-600">{sub}</p>
            </div>
          </Link>
        ))}
      </div>

      {/* Multilingual Voice Assistant */}
      <VoiceAssistant caseId={cases[0]?.case_id} language={preferredLang} />

      {/* Recent Cases List */}
      <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
          <h2 className="text-xl font-extrabold text-navy-900">Your Recent Notice Cases</h2>
          <Link to="/track" className="text-sm font-semibold text-navy-700 hover:underline">
            Track by Case ID →
          </Link>
        </div>

        {loading && <div className="py-8 text-center text-slate-500">Loading your cases...</div>}
        {error && (
          <div className="rounded-xl bg-red-50 p-4 text-sm text-red-700">{error}</div>
        )}

        {!loading && cases.length === 0 && (
          <div className="rounded-xl border border-dashed border-slate-300 p-8 text-center">
            <p className="text-slate-600">No notices analyzed yet.</p>
            <Link
              to="/upload"
              className="mt-3 inline-block rounded-xl bg-navy-800 px-5 py-2.5 text-sm font-bold text-white"
            >
              Upload First Notice
            </Link>
          </div>
        )}

        <div className="divide-y divide-slate-100">
          {cases.map((c) => (
            <Link
              key={c.case_id}
              to={`/cases/${c.case_id}`}
              className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 py-4 hover:bg-slate-50 rounded-xl px-3 transition"
            >
              <div className="space-y-1">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-mono text-sm font-bold text-navy-800">{c.case_id}</span>
                  <StatusBadge status={c.status} />
                  <PriorityBadge priority={c.priority} />
                  {c.deadline_status === 'urgent' || c.deadline_status === 'overdue' ? (
                    <span className="inline-flex items-center gap-1 rounded-full bg-red-100 px-2.5 py-0.5 text-xs font-bold text-red-800">
                      <AlertTriangle className="h-3 w-3" />
                      Deadline: {c.deadline_text}
                    </span>
                  ) : null}
                </div>
                <div className="text-base font-bold text-slate-900">
                  {c.notice_category} — {c.scheme_name}
                </div>
                <div className="text-sm text-slate-600">{c.hold_or_rejection_reason}</div>
              </div>

              <div className="flex items-center gap-3 text-sm font-semibold text-navy-700">
                <span className="inline-flex items-center gap-1 text-xs text-slate-500">
                  <Clock className="h-3.5 w-3.5" />
                  {c.processing_time_ms} ms
                </span>
                <span>Open Analysis</span>
                <ChevronRight className="h-5 w-5" />
              </div>
            </Link>
          ))}
        </div>
      </div>
    </div>
  );
};
