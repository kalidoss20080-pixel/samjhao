import React, { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import {
  ArrowLeft,
  Download,
  Send,
  Mic,
  Save,
  Volume2,
  AlertTriangle,
  CheckCircle2,
} from 'lucide-react';
import { apiFetchBlob, apiRequest } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { NoticeCase } from '../types';
import { speakText } from '../components/VoiceAssistant';

export const ReplyGenerationPage: React.FC = () => {
  const { caseId } = useParams<{ caseId: string }>();
  const { preferredLang } = useAuth();
  const [notice, setNotice] = useState<NoticeCase | null>(null);
  const [subject, setSubject] = useState('');
  const [draftText, setDraftText] = useState('');
  const [approved, setApproved] = useState(false);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [demoResult, setDemoResult] = useState<{
    demo_submission_ref: string;
    disclaimer: string;
  } | null>(null);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!caseId) return;
    apiRequest<NoticeCase>(`/api/cases/${caseId}`)
      .then((data) => {
        setNotice(data);
        const rep = data.replies?.[0];
        if (rep) {
          setSubject(rep.subject);
          setDraftText(rep.draft_text);
          setApproved(rep.user_approved);
          if (rep.submitted_demo_mode && rep.demo_submission_ref) {
            setDemoResult({
              demo_submission_ref: rep.demo_submission_ref,
              disclaimer:
                'DEMO MODE: Simulated submission logged. No external government application was filed.',
            });
          }
        }
      })
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, [caseId]);

  const handleSaveDraft = async (): Promise<boolean> => {
    if (!caseId) return false;
    setSaving(true);
    setStatusMsg(null);
    setError(null);
    try {
      const updated = await apiRequest<NoticeCase>(`/api/cases/${caseId}/reply`, {
        method: 'PUT',
        body: JSON.stringify({ subject, draft_text: draftText, user_approved: approved }),
      });
      setNotice(updated);
      setStatusMsg('Reply draft saved successfully.');
      return true;
    } catch (e: any) {
      setError(e.message);
      return false;
    } finally {
      setSaving(false);
    }
  };

  const handleSubmitDemo = async () => {
    if (!caseId) return;
    if (!approved) {
      setError('Please check the explicit approval box before submitting in DEMO MODE.');
      return;
    }
    setError(null);
    setSubmitting(true);
    try {
      const saved = await handleSaveDraft();
      if (!saved) return;
      const res = await apiRequest<{
        demo_submission_ref: string;
        disclaimer: string;
        case: NoticeCase;
      }>(`/api/cases/${caseId}/reply/submit-demo`, {
        method: 'POST',
        body: JSON.stringify({ user_approved: true }),
      });
      setNotice(res.case);
      setDemoResult({
        demo_submission_ref: res.demo_submission_ref,
        disclaimer: res.disclaimer,
      });
    } catch (e: any) {
      setError(e.message);
    } finally {
      setSubmitting(false);
    }
  };

  const dictateRemark = () => {
    const SpeechRecognition =
      (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (!SpeechRecognition) {
      setStatusMsg('Speech dictation is unavailable in this browser; please edit text directly.');
      return;
    }
    const langMap = { ta: 'ta-IN', hi: 'hi-IN', or: 'or-IN', en: 'en-IN' };
    try {
      const rec = new SpeechRecognition();
      rec.lang = langMap[preferredLang] || 'en-IN';
      rec.onresult = (ev: any) => {
        const spoken = ev.results[0][0].transcript;
        setDraftText((prev) => `${prev}\n\nAdditional Citizen Note: ${spoken}`);
      };
      rec.onerror = () => {
        setStatusMsg('Could not capture voice note. Please edit the text box directly.');
      };
      rec.start();
    } catch {
      setStatusMsg('Voice dictation could not start in this browser.');
    }
  };

  const handleDownloadPdf = async () => {
    if (!notice) return;
    try {
      const blob = await apiFetchBlob(`/api/cases/${notice.case_id}/reply/pdf`);
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `${notice.case_id}_reply_draft.pdf`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
    } catch (e: any) {
      setError(e.message || 'Could not download PDF.');
    }
  };

  if (loading) return <div className="p-12 text-center text-slate-500">Loading reply studio...</div>;
  if (!notice) return <div className="p-12 text-center text-red-700">{error || 'Case not found'}</div>;

  const rep = notice.replies?.[0];

  return (
    <div className="mx-auto max-w-4xl px-4 py-8 space-y-6">
      <Link
        to={`/cases/${notice.case_id}`}
        className="inline-flex items-center gap-1.5 text-sm font-bold text-navy-800 hover:underline"
      >
        <ArrowLeft className="h-4 w-4" />
        <span>Back to Notice Analysis ({notice.case_id})</span>
      </Link>

      {/* Clear DEMO MODE Banner */}
      <div className="rounded-2xl border-2 border-amber-400 bg-amber-50 p-4 flex items-start gap-3">
        <AlertTriangle className="h-6 w-6 shrink-0 text-amber-700 mt-0.5" />
        <div>
          <div className="text-sm font-extrabold text-amber-900">
            DEMO MODE: Simulated Government Portal Submission
          </div>
          <p className="text-xs text-amber-900">
            SAMJHAO generates a real, downloadable PDF reply letter for you to review and submit at
            an authorized office or portal. Clicking "Submit in Demo Mode" simulates portal filing
            without submitting a real government application.
          </p>
        </div>
      </div>

      {/* Preferred Language Explanation of the Reply */}
      {rep?.explanation_local && (
        <div className="rounded-2xl border border-navy-200 bg-navy-50 p-5 flex items-start justify-between gap-3">
          <div>
            <div className="text-xs font-extrabold uppercase tracking-wide text-navy-800">
              What This Reply Letter Says (Plain Language)
            </div>
            <p className="mt-1 text-base font-semibold text-navy-900">{rep.explanation_local}</p>
          </div>
          <button
            type="button"
            onClick={() => speakText(rep.explanation_local!, preferredLang)}
            className="rounded-xl bg-white p-2.5 text-navy-800 shadow-sm"
          >
            <Volume2 className="h-5 w-5" />
          </button>
        </div>
      )}

      {error && <div className="rounded-xl bg-red-50 p-3 text-sm font-bold text-red-700">{error}</div>}
      {statusMsg && (
        <div className="rounded-xl bg-emerald-50 p-3 text-sm font-bold text-emerald-800">
          {statusMsg}
        </div>
      )}

      {demoResult && (
        <div className="rounded-2xl border-2 border-indiaGreen-600 bg-indiaGreen-50 p-5 space-y-1">
          <div className="flex items-center gap-2 text-base font-extrabold text-indiaGreen-700">
            <CheckCircle2 className="h-5 w-5" />
            <span>DEMO MODE Submission Recorded — Ref: {demoResult.demo_submission_ref}</span>
          </div>
          <p className="text-xs text-slate-700">{demoResult.disclaimer}</p>
        </div>
      )}

      <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h1 className="text-xl font-extrabold text-navy-900">Edit & Approve Formal Reply</h1>
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={dictateRemark}
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 px-3 py-2 text-xs font-bold text-slate-800 hover:bg-slate-50"
            >
              <Mic className="h-4 w-4 text-saffron-600" />
              <span>Add Voice Note</span>
            </button>
            <button
              type="button"
              onClick={handleDownloadPdf}
              className="inline-flex items-center gap-1.5 rounded-xl bg-navy-800 px-4 py-2 text-xs font-bold text-white hover:bg-navy-700"
            >
              <Download className="h-4 w-4" />
              <span>Download PDF</span>
            </button>
          </div>
        </div>

        <div>
          <label className="block text-xs font-bold text-slate-600 mb-1">Subject</label>
          <input
            type="text"
            value={subject}
            onChange={(e) => setSubject(e.target.value)}
            className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm font-semibold"
          />
        </div>

        <div>
          <label className="block text-xs font-bold text-slate-600 mb-1">
            Formal Letter Content (Editable)
          </label>
          <textarea
            rows={14}
            value={draftText}
            onChange={(e) => setDraftText(e.target.value)}
            className="w-full rounded-xl border border-slate-300 p-4 font-mono text-sm leading-relaxed"
          />
        </div>

        <label className="flex items-start gap-3 rounded-xl border border-slate-200 bg-slate-50 p-4 cursor-pointer">
          <input
            type="checkbox"
            checked={approved}
            onChange={(e) => setApproved(e.target.checked)}
            className="mt-1 h-5 w-5 accent-indiaGreen-600"
          />
          <span className="text-sm font-bold text-slate-900">
            I have reviewed and verified all details in this draft reply and explicitly approve
            generating/submitting this response (DEMO MODE).
          </span>
        </label>

        <div className="flex flex-wrap gap-3">
          <button
            type="button"
            onClick={handleSaveDraft}
            disabled={saving}
            className="inline-flex items-center gap-2 rounded-xl border border-navy-800 px-5 py-3 text-sm font-bold text-navy-900 hover:bg-navy-50"
          >
            <Save className="h-4 w-4" />
            <span>{saving ? 'Saving...' : 'Save Edits'}</span>
          </button>

          <button
            type="button"
            onClick={handleSubmitDemo}
            disabled={!approved || submitting || saving}
            className="inline-flex items-center gap-2 rounded-xl bg-saffron-600 px-6 py-3 text-sm font-extrabold text-white shadow hover:bg-saffron-500 disabled:opacity-50"
          >
            <Send className="h-4 w-4" />
            <span>{submitting ? 'Submitting...' : 'Submit Reply (DEMO MODE)'}</span>
          </button>
        </div>
      </div>
    </div>
  );
};
