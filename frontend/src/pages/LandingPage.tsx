import React from 'react';
import { Link } from 'react-router-dom';
import {
  FileText,
  Languages,
  ShieldCheck,
  UserCheck,
  CheckCircle2,
  ArrowRight,
  Sparkles,
  Scale,
  Clock,
  Lock,
} from 'lucide-react';

export const LandingPage: React.FC = () => {
  return (
    <div className="space-y-16 pb-16">
      {/* Hero Section */}
      <section className="relative overflow-hidden bg-gradient-to-br from-navy-900 via-navy-800 to-navy-700 text-white">
        <div className="mx-auto max-w-7xl px-4 py-16 sm:py-20">
          <div className="grid items-center gap-10 lg:grid-cols-12">
            <div className="space-y-6 lg:col-span-7">
              <div className="inline-flex items-center gap-2 rounded-full border border-white/20 bg-white/10 px-4 py-1.5 text-xs font-semibold tracking-wide text-saffron-100">
                <Sparkles className="h-4 w-4 text-saffron-500" />
                <span>Code Relay 5.0 • Governance & Public Services • Web2 – AI for Bharat</span>
              </div>

              <h1 className="text-4xl font-extrabold tracking-tight sm:text-5xl leading-tight">
                SAMJHAO
                <span className="mt-2 block text-2xl font-bold text-saffron-100 sm:text-3xl">
                  Understand the Notice. Know What to Do.
                </span>
              </h1>

              <p className="max-w-2xl text-lg text-slate-200 leading-relaxed">
                Millions of citizens miss pensions, scholarships, and welfare benefits because
                government notices arrive in complex English and technical codes. SAMJHAO turns
                any notice or SMS into simple, verified guidance in{' '}
                <strong>Tamil, Hindi, Odia, and English</strong>—with official government citations
                and human-in-the-loop safety.
              </p>

              <div className="flex flex-wrap gap-4 pt-2">
                <Link
                  to="/upload"
                  className="inline-flex items-center gap-2 rounded-xl bg-saffron-600 px-6 py-4 text-base font-bold text-white shadow-lg transition hover:bg-saffron-500"
                >
                  <span>Upload or Paste Notice Now</span>
                  <ArrowRight className="h-5 w-5" />
                </Link>
                <Link
                  to="/citizen"
                  className="inline-flex items-center gap-2 rounded-xl border-2 border-white/30 bg-white/10 px-6 py-4 text-base font-bold text-white transition hover:bg-white/20"
                >
                  <span>Open Citizen Portal</span>
                </Link>
                <Link
                  to="/helper/login"
                  className="inline-flex items-center gap-2 rounded-xl border border-white/20 px-5 py-4 text-sm font-semibold text-slate-100 hover:bg-white/10"
                >
                  <UserCheck className="h-4 w-4" />
                  <span>Helper / Admin Login</span>
                </Link>
              </div>
            </div>

            <div className="lg:col-span-5">
              <div className="rounded-2xl border border-white/15 bg-white/10 p-6 backdrop-blur space-y-4">
                <div className="text-xs font-bold uppercase tracking-wider text-saffron-100">
                  Live End-to-End Architecture
                </div>
                {[
                  {
                    step: '1. Capture & Privacy Masking',
                    desc: 'Upload JPG/PNG/PDF, Camera, or SMS. Explicit consent + automatic Aadhaar & bank masking.',
                  },
                  {
                    step: '2. OCR + Official Rule RAG',
                    desc: 'OpenCV + EasyOCR extraction matched against dated official government circulars via vector search.',
                  },
                  {
                    step: '3. Simple 7-Part Local Guidance',
                    desc: 'Plain-language Tamil, Hindi, Odia & English explanations with voice playback & action checklist.',
                  },
                  {
                    step: '4. Human Verification Safety Net',
                    desc: 'Uncertain or low-OCR notices automatically escalate to verified helpers with full audit logs.',
                  },
                ].map((item) => (
                  <div
                    key={item.step}
                    className="rounded-xl border border-white/10 bg-navy-900/60 p-3.5"
                  >
                    <div className="text-sm font-bold text-white">{item.step}</div>
                    <div className="mt-0.5 text-xs text-slate-300">{item.desc}</div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Core Problem & Solution */}
      <section className="mx-auto max-w-7xl px-4">
        <div className="text-center max-w-3xl mx-auto space-y-3">
          <h2 className="text-3xl font-extrabold text-navy-900">
            Why Citizens Lose Benefits — And How SAMJHAO Helps
          </h2>
          <p className="text-slate-600 text-base">
            Built by <strong>Team CODE PIRATES (Chennai Institute of Technology)</strong> for
            accessible, accountable digital governance.
          </p>
        </div>

        <div className="mt-10 grid gap-6 md:grid-cols-2 lg:grid-cols-3">
          {[
            {
              icon: Languages,
              title: 'Multilingual Simplicity (TA / HI / OR / EN)',
              desc: 'Converts legal jargon into 7 clear questions in everyday Tamil, Hindi, Odia, and English—with Text-to-Speech and Voice Assistant.',
            },
            {
              icon: Scale,
              title: 'Official Rule RAG (Zero Hallucinations)',
              desc: 'Every recommendation cites verified, dated government guidelines (NSAP, PM-KISAN, NSP, NFSA, MGNREGA) or flags when verification is unavailable.',
            },
            {
              icon: CheckCircle2,
              title: 'Step-by-Step Action & Reply PDF',
              desc: 'Tracks required documents, interactive action checklists, and generates a formal reply PDF (with explicit approval & Demo Mode simulation).',
            },
            {
              icon: UserCheck,
              title: 'Human-in-the-Loop Escalation',
              desc: 'Low OCR clarity, unknown schemes, or conflicting dates automatically create a prioritized Helper review case—with offline sync support.',
            },
            {
              icon: Clock,
              title: 'Smart Deadlines & Case Tracking',
              desc: 'Extracts real deadlines without inventing dates, alerts urgent/overdue cases, and tracks every case from SAM-2026-0001 to resolution.',
            },
            {
              icon: Lock,
              title: 'Privacy by Design',
              desc: 'Explicit citizen consent, automatic Aadhaar/bank/PAN masking, 7-day configurable image retention, and instant user-triggered deletion.',
            },
          ].map(({ icon: Icon, title, desc }) => (
            <div
              key={title}
              className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm transition hover:shadow-md"
            >
              <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-navy-50 text-navy-800">
                <Icon className="h-6 w-6" />
              </div>
              <h3 className="mt-4 text-lg font-bold text-navy-900">{title}</h3>
              <p className="mt-2 text-sm text-slate-600 leading-relaxed">{desc}</p>
            </div>
          ))}
        </div>
      </section>

      {/* Quick Demo Banner */}
      <section className="mx-auto max-w-7xl px-4">
        <div className="rounded-3xl bg-saffron-50 border-2 border-saffron-500/30 p-8 flex flex-col md:flex-row items-center justify-between gap-6">
          <div className="space-y-2 max-w-2xl">
            <div className="inline-flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-saffron-600">
              <FileText className="h-4 w-4" />
              <span>Hackathon Live Demonstration Ready</span>
            </div>
            <h3 className="text-2xl font-extrabold text-navy-900">
              Try the Pension Payment Hold (e-KYC Pending) Demo in Tamil
            </h3>
            <p className="text-sm text-slate-700">
              Run real EasyOCR on our synthetic pension notice image, see FAISS official rule
              citations, listen to the Tamil explanation, generate a PDF reply, and review it in
              the Helper Verification Dashboard.
            </p>
          </div>
          <Link
            to="/upload"
            className="shrink-0 rounded-xl bg-navy-800 px-6 py-4 text-base font-bold text-white shadow hover:bg-navy-700"
          >
            Launch Live Demo →
          </Link>
        </div>
      </section>
    </div>
  );
};
