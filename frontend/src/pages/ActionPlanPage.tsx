import React, { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { CheckCircle2, Circle, ArrowLeft, FileText, Clock } from 'lucide-react';
import { apiRequest } from '../api/client';
import { NoticeCase } from '../types';
import { PriorityBadge } from '../components/StatusBadge';

export const ActionPlanPage: React.FC = () => {
  const { caseId } = useParams<{ caseId: string }>();
  const [notice, setNotice] = useState<NoticeCase | null>(null);
  const [loading, setLoading] = useState(true);
  const [updatingStepId, setUpdatingStepId] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!caseId) return;
    apiRequest<NoticeCase>(`/api/cases/${caseId}`)
      .then(setNotice)
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, [caseId]);

  const toggleStep = async (stepId: number, current: boolean) => {
    if (!caseId || updatingStepId !== null) return;
    setUpdatingStepId(stepId);
    setError(null);
    try {
      const updated = await apiRequest<NoticeCase>(`/api/cases/${caseId}/actions/${stepId}`, {
        method: 'PATCH',
        body: JSON.stringify({ completed: !current }),
      });
      setNotice(updated);
    } catch (e: any) {
      setError(e.message);
    } finally {
      setUpdatingStepId(null);
    }
  };

  if (loading) return <div className="p-12 text-center text-slate-500">Loading action plan...</div>;
  if (error || !notice) return <div className="p-12 text-center text-red-700">{error || 'Not found'}</div>;

  const steps = notice.action_plan || [];
  const doneCount = steps.filter((s) => s.completed).length;
  const pct = steps.length ? Math.round((doneCount / steps.length) * 100) : 0;

  return (
    <div className="mx-auto max-w-4xl px-4 py-8 space-y-6">
      <Link
        to={`/cases/${notice.case_id}`}
        className="inline-flex items-center gap-1.5 text-sm font-bold text-navy-800 hover:underline"
      >
        <ArrowLeft className="h-4 w-4" />
        <span>Back to Notice Analysis ({notice.case_id})</span>
      </Link>

      <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-extrabold text-navy-900">
              Personalized Step-by-Step Action Plan
            </h1>
            <p className="text-sm text-slate-600">
              {notice.scheme_name} • {notice.notice_category}
            </p>
          </div>
          <div className="text-right">
            <div className="text-2xl font-extrabold text-indiaGreen-700">
              {doneCount} / {steps.length} Done
            </div>
            <div className="text-xs text-slate-500">Case Status: {notice.status}</div>
          </div>
        </div>

        <div className="h-3 w-full rounded-full bg-slate-100 overflow-hidden">
          <div
            className="h-full rounded-full bg-indiaGreen-600 transition-all duration-300"
            style={{ width: `${pct}%` }}
          />
        </div>
      </div>

      <div className="space-y-4">
        {steps.map((step) => (
          <div
            key={step.id}
            onClick={() => toggleStep(step.id, step.completed)}
            className={`cursor-pointer rounded-2xl border-2 p-5 transition ${
              step.completed
                ? 'border-indiaGreen-600/40 bg-indiaGreen-50/70'
                : 'border-slate-200 bg-white hover:border-navy-600'
            }`}
          >
            <div className="flex items-start gap-4">
              <button type="button" className="mt-0.5 shrink-0">
                {step.completed ? (
                  <CheckCircle2 className="h-7 w-7 text-indiaGreen-600" />
                ) : (
                  <Circle className="h-7 w-7 text-slate-400" />
                )}
              </button>

              <div className="flex-1 space-y-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h2
                    className={`text-lg font-extrabold ${
                      step.completed ? 'line-through text-slate-500' : 'text-navy-900'
                    }`}
                  >
                    Step {step.step_order}: {step.title}
                  </h2>
                  <div className="flex items-center gap-2">
                    <PriorityBadge priority={step.priority} />
                    {step.deadline_text && (
                      <span className="inline-flex items-center gap-1 rounded-md bg-slate-100 px-2 py-0.5 text-xs font-semibold text-slate-700">
                        <Clock className="h-3 w-3" />
                        {step.deadline_text}
                      </span>
                    )}
                  </div>
                </div>

                <p className="text-sm text-slate-700 leading-relaxed">{step.description}</p>

                {step.required_documents.length > 0 && (
                  <div className="flex flex-wrap gap-1.5 pt-1">
                    {step.required_documents.map((doc) => (
                      <span
                        key={doc}
                        className="inline-flex items-center gap-1 rounded-lg bg-navy-50 px-2.5 py-1 text-xs font-semibold text-navy-800"
                      >
                        <FileText className="h-3 w-3" />
                        {doc}
                      </span>
                    ))}
                  </div>
                )}

                {step.source_reference && (
                  <div className="text-[11px] font-medium text-slate-500">
                    Source Reference: {step.source_reference}
                  </div>
                )}
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
};
