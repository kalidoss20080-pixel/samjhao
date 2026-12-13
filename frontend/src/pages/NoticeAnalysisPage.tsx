import React, { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import {
  Volume2,
  VolumeX,
  ExternalLink,
  CheckCircle2,
  ShieldAlert,
  ClipboardList,
  FileSignature,
  Trash2,
  UserCheck,
  Eye,
  Clock,
  Info,
  Sparkles,
} from 'lucide-react';
import { apiFetchBlob, apiRequest } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { LanguageCode, NoticeCase } from '../types';
import { StatusBadge, PriorityBadge } from '../components/StatusBadge';
import { VoiceAssistant, speakText, stopSpeaking } from '../components/VoiceAssistant';

const LANG_LABELS: Record<LanguageCode, string> = {
  ta: 'தமிழ் (Tamil)',
  hi: 'हिन्दी (Hindi)',
  or: 'ଓଡ଼ିଆ (Odia)',
  en: 'English',
};

export const NoticeAnalysisPage: React.FC = () => {
  const { caseId } = useParams<{ caseId: string }>();
  const { preferredLang, setPreferredLang } = useAuth();
  const [notice, setNotice] = useState<NoticeCase | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [actionMsg, setActionMsg] = useState<string | null>(null);
  const [showRawOcr, setShowRawOcr] = useState(false);

  const loadCase = () => {
    if (!caseId) return;
    setLoading(true);
    apiRequest<NoticeCase>(`/api/cases/${caseId}`)
      .then((data) => {
        setNotice(data);
        setError(null);
      })
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadCase();
  }, [caseId]);

  const handleRequestHelper = async () => {
    if (!caseId) return;
    try {
      const updated = await apiRequest<NoticeCase>(`/api/cases/${caseId}/escalate`, {
        method: 'POST',
        body: JSON.stringify({ reason: 'Citizen requested human helper verification.' }),
      });
      setNotice(updated);
      setActionMsg('Case escalated to a verified human helper for review.');
    } catch (e: any) {
      setError(e.message);
    }
  };

  const handleDeleteDocument = async () => {
    if (!caseId) return;
    if (!window.confirm('Permanently delete your uploaded notice image/PDF from storage?')) {
      return;
    }
    try {
      await apiRequest(`/api/cases/${caseId}/document`, { method: 'DELETE' });
      setActionMsg('Uploaded image/PDF permanently deleted for your privacy.');
      loadCase();
    } catch (e: any) {
      setError(e.message);
    }
  };

  const handlePreviewDocument = async () => {
    if (!notice) return;
    try {
      const blob = await apiFetchBlob(`/api/cases/${notice.case_id}/document`);
      const url = URL.createObjectURL(blob);
      window.open(url, '_blank', 'noopener,noreferrer');
    } catch (e: any) {
      setError(e.message || 'Could not open uploaded document.');
    }
  };

  if (loading) {
    return <div className="mx-auto max-w-5xl px-4 py-16 text-center text-slate-600">Loading analysis...</div>;
  }

  if (error || !notice) {
    return (
      <div className="mx-auto max-w-4xl px-4 py-12 space-y-4">
        <div className="rounded-2xl border border-red-200 bg-red-50 p-6 text-red-800 space-y-3">
          <div className="font-bold">{error || 'Notice case not found.'}</div>
          <div className="flex flex-wrap gap-2">
            <Link
              to="/helper/login"
              className="rounded-xl bg-navy-800 px-4 py-2 text-xs font-bold text-white hover:bg-navy-700"
            >
              Sign In
            </Link>
            <Link
              to="/citizen"
              className="rounded-xl border border-slate-300 bg-white px-4 py-2 text-xs font-bold text-slate-800 hover:bg-slate-50"
            >
              Back to Citizen Portal
            </Link>
          </div>
        </div>
      </div>
    );
  }

  const localExp = notice.explanations?.local_languages?.[preferredLang];
  const sections = localExp?.sections || notice.explanations?.simplified_english?.sections || [];
  const why = notice.explanations?.why_samjhao_says_this;
  const conf = notice.confidence;

  const speakAllSections = () => {
    const fullText = sections.map((s) => `${s.heading}. ${s.content}`).join(' ');
    speakText(fullText, preferredLang);
  };

  return (
    <div className="mx-auto max-w-6xl px-4 py-8 space-y-6">
      {/* Top Case Banner */}
      <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2.5">
            <span className="rounded-lg bg-navy-900 px-3 py-1 font-mono text-sm font-bold text-white">
              {notice.case_id}
            </span>
            <StatusBadge status={notice.status} />
            <PriorityBadge priority={notice.priority} />
            {notice.human_reviewed && (
              <span className="inline-flex items-center gap-1 rounded-full bg-emerald-100 px-3 py-1 text-xs font-bold text-emerald-800">
                <CheckCircle2 className="h-3.5 w-3.5" />
                Helper Verified
              </span>
            )}
          </div>

          <div className="flex flex-wrap gap-2">
            <Link
              to={`/cases/${notice.case_id}/action-plan`}
              className="inline-flex items-center gap-1.5 rounded-xl bg-indiaGreen-600 px-4 py-2.5 text-sm font-bold text-white hover:bg-indiaGreen-700"
            >
              <ClipboardList className="h-4 w-4" />
              <span>Action Plan ({notice.action_plan?.length || 0})</span>
            </Link>
            <Link
              to={`/cases/${notice.case_id}/reply`}
              className="inline-flex items-center gap-1.5 rounded-xl bg-navy-800 px-4 py-2.5 text-sm font-bold text-white hover:bg-navy-700"
            >
              <FileSignature className="h-4 w-4" />
              <span>Generate Reply PDF</span>
            </Link>
            <Link
              to={`/track/${notice.case_id}`}
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-4 py-2.5 text-sm font-bold text-slate-800 hover:bg-slate-50"
            >
              <Clock className="h-4 w-4" />
              <span>Track Timeline</span>
            </Link>
          </div>
        </div>

        <div>
          <h1 className="text-2xl sm:text-3xl font-extrabold text-navy-900">
            {notice.notice_category}
          </h1>
          <p className="mt-1 text-base font-semibold text-slate-700">
            Scheme: {notice.scheme_name} • Department: {notice.issuing_department}
          </p>
        </div>

        {/* Highlights Strip */}
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5 pt-2">
          {(notice.explanations?.highlights || []).map((h) => (
            <div key={h.label} className="rounded-xl border border-slate-200 bg-slate-50 p-3">
              <div className="text-[11px] font-bold uppercase tracking-wide text-slate-500">
                {h.label}
              </div>
              <div className="mt-0.5 text-sm font-bold text-slate-900 break-words">
                {h.value}
              </div>
            </div>
          ))}
        </div>

        {/* Escalation / Low OCR / Deadline Warnings */}
        {notice.escalation_triggered && (
          <div className="rounded-2xl border-2 border-amber-300 bg-amber-50 p-4 flex items-start gap-3">
            <ShieldAlert className="h-6 w-6 shrink-0 text-amber-700 mt-0.5" />
            <div className="space-y-1">
              <div className="text-sm font-extrabold text-amber-900">
                Human-in-the-Loop Verification Triggered
              </div>
              <ul className="list-disc pl-5 text-xs text-amber-900 space-y-0.5">
                {notice.escalation_reasons.map((r, i) => (
                  <li key={i}>{r}</li>
                ))}
              </ul>
            </div>
          </div>
        )}

        {notice.helper_comments && (
          <div className="rounded-2xl border-2 border-emerald-300 bg-emerald-50 p-4">
            <div className="text-xs font-extrabold uppercase tracking-wide text-emerald-800">
              Verified Helper Feedback ({notice.review_decision})
            </div>
            <p className="mt-1 text-sm font-semibold text-emerald-950">{notice.helper_comments}</p>
          </div>
        )}

        {actionMsg && (
          <div className="rounded-xl bg-blue-50 border border-blue-200 px-4 py-3 text-sm font-semibold text-blue-900">
            {actionMsg}
          </div>
        )}
      </div>

      {/* Language Switcher + Text-to-Speech Controls */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-200 bg-white px-5 py-4 shadow-sm">
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-sm font-bold text-slate-700">Explanation Language:</span>
          {(['ta', 'hi', 'or', 'en'] as LanguageCode[]).map((code) => (
            <button
              key={code}
              type="button"
              onClick={() => setPreferredLang(code)}
              className={`rounded-xl px-4 py-2 text-sm font-bold transition ${
                preferredLang === code
                  ? 'bg-navy-800 text-white shadow'
                  : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
              }`}
            >
              {LANG_LABELS[code]}
            </button>
          ))}
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={speakAllSections}
            className="inline-flex items-center gap-2 rounded-xl bg-saffron-600 px-5 py-2.5 text-sm font-extrabold text-white shadow hover:bg-saffron-500"
          >
            <Volume2 className="h-5 w-5" />
            <span>Listen to Full Explanation</span>
          </button>
          <button
            type="button"
            onClick={stopSpeaking}
            title="Stop audio playback"
            aria-label="Stop audio playback"
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-sm font-bold text-slate-700 hover:bg-slate-50"
          >
            <VolumeX className="h-4 w-4" />
            <span>Stop</span>
          </button>
        </div>
      </div>

      {/* LLM Optional Summary if enabled */}
      {notice.explanations?.llm_enhanced_summary && (
        <div className="rounded-2xl border border-indigo-200 bg-indigo-50 p-5">
          <div className="flex items-center gap-2 text-xs font-extrabold uppercase tracking-wide text-indigo-800">
            <Sparkles className="h-4 w-4" />
            <span>AI Quick Summary ({notice.explanations.reasoning_engine})</span>
          </div>
          <p className="mt-1.5 text-base font-medium text-indigo-950">
            {notice.explanations.llm_enhanced_summary}
          </p>
        </div>
      )}

      {/* 7 MANDATORY SIMPLE EXPLANATION SECTIONS */}
      <div className="grid gap-4 md:grid-cols-2">
        {sections.map((sec, idx) => (
          <div
            key={sec.key}
            className={`rounded-2xl border border-slate-200 bg-white p-5 shadow-sm ${
              idx === 0 ? 'md:col-span-2 border-navy-200 bg-navy-50/40' : ''
            }`}
          >
            <div className="flex items-start justify-between gap-2">
              <h2 className="text-base font-extrabold text-navy-900">{sec.heading}</h2>
              <button
                type="button"
                onClick={() => speakText(`${sec.heading}. ${sec.content}`, preferredLang)}
                title="Listen to this section"
                className="rounded-lg p-1.5 text-navy-700 hover:bg-navy-100"
              >
                <Volume2 className="h-4 w-4" />
              </button>
            </div>
            <p className="mt-2 text-base leading-relaxed text-slate-800">{sec.content}</p>
          </div>
        ))}
      </div>

      {/* Voice & Question Assistant */}
      <VoiceAssistant caseId={notice.case_id} language={preferredLang} />

      {/* Explainable AI ("Why SAMJHAO Says This") + Confidence Engine */}
      <div className="grid gap-6 lg:grid-cols-12">
        {/* Why SAMJHAO Says This */}
        <div className="lg:col-span-7 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm space-y-4">
          <div className="flex items-center gap-2">
            <Info className="h-5 w-5 text-navy-800" />
            <h3 className="text-lg font-extrabold text-navy-900">Why SAMJHAO Says This</h3>
          </div>

          <div>
            <div className="text-xs font-bold uppercase tracking-wide text-slate-500">
              Extracted Evidence From Your Notice (PII Masked)
            </div>
            <ul className="mt-1.5 space-y-1">
              {(why?.extracted_evidence || []).map((q, i) => (
                <li
                  key={i}
                  className="rounded-lg bg-slate-50 px-3 py-1.5 font-mono text-xs text-slate-700 border border-slate-200"
                >
                  “{q}”
                </li>
              ))}
            </ul>
          </div>

          <div>
            <div className="text-xs font-bold uppercase tracking-wide text-slate-500">
              Matched Official Government Rule
            </div>
            <p className="mt-1 text-sm text-slate-800">{why?.relevant_official_rule}</p>
            <p className="mt-1 text-xs text-slate-600">{why?.matching_explanation}</p>
          </div>

          <div>
            <div className="text-xs font-bold uppercase tracking-wide text-slate-500 mb-1.5">
              Supporting Official Sources (RAG)
            </div>
            {notice.rule_verification_status === 'unavailable' ? (
              <div className="rounded-xl border border-red-200 bg-red-50 p-3 text-sm font-bold text-red-800">
                Official rule verification is unavailable. Please contact a government office or
                verified helper.
              </div>
            ) : (
              <div className="space-y-2">
                {(why?.supporting_sources || []).map((src, i) => (
                  <div
                    key={i}
                    className={`rounded-xl border p-3 ${
                      src.is_outdated
                        ? 'border-amber-300 bg-amber-50'
                        : 'border-emerald-200 bg-emerald-50/50'
                    }`}
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="text-sm font-bold text-navy-900">{src.source_name}</span>
                      <span className="text-xs font-semibold text-slate-600">
                        Updated: {src.published_date}
                      </span>
                    </div>
                    <div className="mt-1 flex flex-wrap items-center justify-between gap-2">
                      <a
                        href={src.official_url}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-1 text-xs font-bold text-navy-700 underline"
                      >
                        <span>{src.official_url}</span>
                        <ExternalLink className="h-3 w-3" />
                      </a>
                      <span
                        className={`text-[11px] font-bold ${
                          src.is_outdated ? 'text-amber-800' : 'text-emerald-700'
                        }`}
                      >
                        {src.freshness_note}
                      </span>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>

          {(why?.unverified_information?.length || 0) > 0 && (
            <div>
              <div className="text-xs font-bold uppercase tracking-wide text-amber-700">
                Unconfirmed / Unverified Information (Not Invented)
              </div>
              <ul className="mt-1 list-disc pl-5 text-xs text-slate-700">
                {why!.unverified_information.map((u, i) => (
                  <li key={i}>{u}</li>
                ))}
              </ul>
            </div>
          )}
        </div>

        {/* Confidence & Reliability + Privacy Panel */}
        <div className="lg:col-span-5 space-y-6">
          <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm space-y-4">
            <h3 className="text-lg font-extrabold text-navy-900">
              AI Confidence & Reliability Engine
            </h3>
            {[
              { label: 'OCR Text Extraction', val: conf.ocr_extraction },
              { label: 'Notice Classification', val: conf.notice_classification },
              { label: 'Scheme Identification', val: conf.scheme_identification },
              { label: 'Official-Rule Matching', val: conf.rule_matching },
            ].map((item) => {
              const pct = Math.round((item.val || 0) * 100);
              const barColor =
                pct >= 75 ? 'bg-indiaGreen-600' : pct >= 55 ? 'bg-amber-500' : 'bg-red-600';
              return (
                <div key={item.label} className="space-y-1">
                  <div className="flex justify-between text-xs font-bold text-slate-700">
                    <span>{item.label}</span>
                    <span>{pct}%</span>
                  </div>
                  <div className="h-2.5 w-full rounded-full bg-slate-100 overflow-hidden">
                    <div className={`h-full rounded-full ${barColor}`} style={{ width: `${pct}%` }} />
                  </div>
                </div>
              );
            })}
            <p className="text-[11px] text-slate-500 leading-relaxed">
              {conf.scoring_note}
            </p>
          </div>

          <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm space-y-3">
            <h3 className="text-base font-extrabold text-navy-900">
              Extracted Text & Privacy Controls
            </h3>
            <button
              type="button"
              onClick={() => setShowRawOcr((v) => !v)}
              className="inline-flex items-center gap-2 rounded-xl border border-slate-300 px-3.5 py-2 text-xs font-bold text-slate-700 hover:bg-slate-50"
            >
              <Eye className="h-4 w-4" />
              <span>{showRawOcr ? 'Hide Masked OCR Text' : 'View Masked OCR Text'}</span>
            </button>

            {showRawOcr && (
              <pre className="max-h-48 overflow-auto rounded-xl bg-slate-900 p-3 text-xs text-slate-100 whitespace-pre-wrap">
                {notice.raw_ocr_text_masked}
              </pre>
            )}

            <div className="flex flex-wrap gap-2 pt-2">
              {!notice.escalation_triggered && (
                <button
                  type="button"
                  onClick={handleRequestHelper}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-navy-700 px-3.5 py-2 text-xs font-bold text-navy-800 hover:bg-navy-50"
                >
                  <UserCheck className="h-4 w-4" />
                  <span>Request Human Helper</span>
                </button>
              )}

              {notice.has_uploaded_file && (
                <>
                  <button
                    type="button"
                    onClick={handlePreviewDocument}
                    className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 px-3.5 py-2 text-xs font-bold text-slate-700 hover:bg-slate-50"
                  >
                    <span>View Uploaded File</span>
                  </button>
                  <button
                    type="button"
                    onClick={handleDeleteDocument}
                    className="inline-flex items-center gap-1.5 rounded-xl border border-red-300 bg-red-50 px-3.5 py-2 text-xs font-bold text-red-700 hover:bg-red-100"
                  >
                    <Trash2 className="h-4 w-4" />
                    <span>Delete File Now</span>
                  </button>
                </>
              )}
              {notice.file_deleted && (
                <span className="text-xs font-semibold text-emerald-700">
                  Original uploaded file deleted for privacy.
                </span>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
