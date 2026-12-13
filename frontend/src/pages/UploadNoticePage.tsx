import React, { useEffect, useRef, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import {
  UploadCloud,
  Camera,
  MessageSquareText,
  FileEdit,
  ShieldCheck,
  CheckCircle2,
  Sparkles,
  Loader2,
  AlertCircle,
  Lock,
  Trash2,
} from 'lucide-react';
import { apiRequest, getApiUrl, saveCaseAccessToken, saveGuestCaseSummary } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { LanguageCode, NoticeCase, SampleNotice } from '../types';

type InputMode = 'upload' | 'camera' | 'sms' | 'manual';
type WizardStep = 'input' | 'consent' | 'processing';

const PROCESSING_STAGES = [
  'Uploading & encrypting notice payload...',
  'Preprocessing image (denoise, contrast enhancement)...',
  'Running OCR text extraction & confidence scoring...',
  'Masking Aadhaar, bank account, PAN & phone PII...',
  'Detecting language & classifying notice category...',
  'Retrieving official government rules via vector RAG...',
  'Generating simple 7-part explanation & action plan...',
];

export const UploadNoticePage: React.FC = () => {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const { preferredLang, setPreferredLang } = useAuth();

  const initialMode = (searchParams.get('mode') as InputMode) || 'upload';
  const [mode, setMode] = useState<InputMode>(
    ['upload', 'camera', 'sms', 'manual'].includes(initialMode) ? initialMode : 'upload'
  );
  const [step, setStep] = useState<WizardStep>('input');

  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [noticeText, setNoticeText] = useState('');
  const [citizenPhone, setCitizenPhone] = useState('');
  const [requestHumanHelp, setRequestHumanHelp] = useState(false);

  // Consent fields
  const [consentGiven, setConsentGiven] = useState(false);
  const [allowExternalLlm, setAllowExternalLlm] = useState(false);

  // Samples & camera
  const [samples, setSamples] = useState<SampleNotice[]>([]);
  const [cameraActive, setCameraActive] = useState(false);
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const streamRef = useRef<MediaStream | null>(null);

  const [error, setError] = useState<string | null>(null);
  const [samplesError, setSamplesError] = useState<string | null>(null);
  const [stageIndex, setStageIndex] = useState(0);

  const stopCameraStream = () => {
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    }
    setCameraActive(false);
  };

  useEffect(() => {
    const paramMode = searchParams.get('mode') as InputMode | null;
    if (paramMode && ['upload', 'camera', 'sms', 'manual'].includes(paramMode)) {
      setMode(paramMode);
      if (paramMode !== 'camera') {
        stopCameraStream();
      }
    }
  }, [searchParams]);

  useEffect(() => {
    apiRequest<{ samples: SampleNotice[] }>('/api/samples')
      .then((res) => {
        setSamples(res.samples || []);
        setSamplesError(null);
      })
      .catch((e) => setSamplesError(e.message || 'Demo samples are currently unavailable.'));
    return () => {
      if (streamRef.current) {
        streamRef.current.getTracks().forEach((t) => t.stop());
      }
    };
  }, []);

  useEffect(() => {
    return () => {
      if (previewUrl) URL.revokeObjectURL(previewUrl);
    };
  }, [previewUrl]);

  const handleFileChange = (file: File | null) => {
    setError(null);
    if (file) {
      const ext = file.name.split('.').pop()?.toLowerCase() || '';
      if (!['jpg', 'jpeg', 'png', 'webp', 'pdf'].includes(ext)) {
        setError('Unsupported file type. Please choose a JPG, PNG, WEBP, or PDF file.');
        return;
      }
      if (file.size > 10 * 1024 * 1024) {
        setError('File size exceeds the 10 MB limit. Please upload a smaller image or PDF.');
        return;
      }
    }
    setSelectedFile(file);
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    if (file && file.type.startsWith('image/')) {
      setPreviewUrl(URL.createObjectURL(file));
    } else {
      setPreviewUrl(null);
    }
  };

  const loadSyntheticDemoImage = async () => {
    setError(null);
    try {
      const resp = await fetch(getApiUrl('/api/samples/demo-pension-image'));
      const contentType = (resp.headers.get('content-type') || '').toLowerCase();
      if (!resp.ok || !contentType.startsWith('image/')) {
        throw new Error('Demo pension image endpoint did not return a valid image. Please check backend connection.');
      }
      const blob = await resp.blob();
      const file = new File([blob], 'synthetic_pension_hold_notice.png', { type: 'image/png' });
      stopCameraStream();
      setMode('upload');
      handleFileChange(file);
      setPreferredLang('ta');
    } catch (e: any) {
      setError(e?.message || 'Could not load synthetic demo image.');
    }
  };

  const loadSampleText = (sample: SampleNotice) => {
    setMode(sample.source_type === 'manual' ? 'manual' : 'sms');
    setNoticeText(sample.text);
    setSelectedFile(null);
    setPreviewUrl(null);
    setError(null);
  };

  const startLiveCamera = async () => {
    setError(null);
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: 'environment' },
      });
      streamRef.current = stream;
      setCameraActive(true);
      setTimeout(() => {
        if (videoRef.current) {
          videoRef.current.srcObject = stream;
        }
      }, 100);
    } catch {
      setError('Camera permission denied or unavailable. Please use file upload or paste SMS.');
    }
  };

  const capturePhoto = () => {
    if (!videoRef.current) return;
    const video = videoRef.current;
    const canvas = document.createElement('canvas');
    canvas.width = video.videoWidth || 1024;
    canvas.height = video.videoHeight || 768;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
    canvas.toBlob((blob) => {
      if (blob) {
        const file = new File([blob], 'camera_notice_capture.png', { type: 'image/png' });
        handleFileChange(file);
      }
      if (streamRef.current) {
        streamRef.current.getTracks().forEach((t) => t.stop());
      }
      setCameraActive(false);
    }, 'image/png');
  };

  const proceedToConsent = () => {
    setError(null);
    if ((mode === 'upload' || mode === 'camera') && !selectedFile) {
      setError('Please select or capture a government notice image/PDF first.');
      return;
    }
    if ((mode === 'sms' || mode === 'manual') && noticeText.trim().length < 10) {
      setError('Please paste or enter at least 10 characters of notice text.');
      return;
    }
    stopCameraStream();
    setStep('consent');
  };

  const submitWithConsent = async () => {
    if (!consentGiven) {
      setError('You must check the explicit consent box before processing.');
      return;
    }
    setError(null);
    setStep('processing');
    setStageIndex(0);

    const timer = window.setInterval(() => {
      setStageIndex((prev) => (prev < PROCESSING_STAGES.length - 1 ? prev + 1 : prev));
    }, 650);

    try {
      let result: NoticeCase;
      if (mode === 'upload' || mode === 'camera') {
        const form = new FormData();
        form.append('file', selectedFile!);
        form.append('preferred_language', preferredLang);
        form.append('source_type', mode);
        form.append('consent_given', 'true');
        form.append('allow_external_llm', String(allowExternalLlm));
        if (citizenPhone.trim()) form.append('citizen_phone', citizenPhone.trim());
        form.append('request_human_help', String(requestHumanHelp));

        result = await apiRequest<NoticeCase>('/api/cases/upload', {
          method: 'POST',
          body: form,
        });
      } else {
        result = await apiRequest<NoticeCase>('/api/cases/text', {
          method: 'POST',
          body: JSON.stringify({
            notice_text: noticeText,
            preferred_language: preferredLang,
            source_type: mode,
            consent_given: true,
            allow_external_llm: allowExternalLlm,
            citizen_phone: citizenPhone.trim() || undefined,
            request_human_help: requestHumanHelp,
          }),
        });
      }
      window.clearInterval(timer);
      if (result.case_access_token) {
        saveCaseAccessToken(result.case_id, result.case_access_token);
        saveGuestCaseSummary(result);
      }
      navigate(`/cases/${result.case_id}`);
    } catch (err: any) {
      window.clearInterval(timer);
      setStep('consent');
      setError(err.message || 'Processing failed.');
    }
  };

  return (
    <div className="mx-auto max-w-4xl px-4 py-8 space-y-6">
      {/* Step Indicator */}
      <div className="flex items-center justify-between rounded-2xl border border-slate-200 bg-white px-6 py-4 shadow-sm">
        {[
          { key: 'input', label: '1. Provide Notice' },
          { key: 'consent', label: '2. Privacy Consent' },
          { key: 'processing', label: '3. AI & RAG Analysis' },
        ].map((s, idx) => {
          const active = step === s.key;
          const done =
            (s.key === 'input' && step !== 'input') ||
            (s.key === 'consent' && step === 'processing');
          return (
            <div key={s.key} className="flex items-center gap-2">
              <div
                className={`flex h-8 w-8 items-center justify-center rounded-full text-sm font-bold ${
                  done
                    ? 'bg-indiaGreen-600 text-white'
                    : active
                    ? 'bg-navy-800 text-white'
                    : 'bg-slate-200 text-slate-600'
                }`}
              >
                {done ? '✓' : idx + 1}
              </div>
              <span
                className={`text-sm font-bold ${
                  active ? 'text-navy-900' : 'text-slate-500'
                }`}
              >
                {s.label}
              </span>
            </div>
          );
        })}
      </div>

      {error && (
        <div className="flex items-center gap-2 rounded-xl border border-red-200 bg-red-50 p-4 text-sm font-semibold text-red-800">
          <AlertCircle className="h-5 w-5 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {/* STEP 1: INPUT */}
      {step === 'input' && (
        <div className="rounded-3xl border border-slate-200 bg-white p-6 sm:p-8 shadow-sm space-y-6 animate-fade-up">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <h1 className="text-2xl font-extrabold text-navy-900">
                Understand Your Government Notice
              </h1>
              <p className="text-sm text-slate-600">
                Choose how you want to share your notice and your preferred explanation language.
              </p>
            </div>
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                onClick={loadSyntheticDemoImage}
                className="inline-flex items-center gap-1.5 rounded-xl bg-saffron-100 px-3.5 py-2 text-xs font-extrabold text-saffron-600 hover:bg-saffron-50"
              >
                <Sparkles className="h-4 w-4" />
                <span>Load Demo Pension Image (OCR + Tamil)</span>
              </button>
            </div>
          </div>

          {/* Preferred Language Big Buttons */}
          <div>
            <label className="block text-sm font-bold text-slate-800 mb-2">
              Select Your Language / உங்கள் மொழி / भाषा / ଭାଷା
            </label>
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
              {[
                { code: 'ta' as LanguageCode, label: 'தமிழ் (Tamil)' },
                { code: 'hi' as LanguageCode, label: 'हिन्दी (Hindi)' },
                { code: 'or' as LanguageCode, label: 'ଓଡ଼ିଆ (Odia)' },
                { code: 'en' as LanguageCode, label: 'English' },
              ].map((l) => (
                <button
                  key={l.code}
                  type="button"
                  onClick={() => setPreferredLang(l.code)}
                  className={`rounded-xl border-2 py-3 px-4 text-base font-bold transition ${
                    preferredLang === l.code
                      ? 'border-navy-800 bg-navy-800 text-white shadow'
                      : 'border-slate-200 bg-slate-50 text-slate-800 hover:border-navy-600'
                  }`}
                >
                  {l.label}
                </button>
              ))}
            </div>
          </div>

          {/* Input Mode Tabs */}
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
            {[
              { id: 'upload' as InputMode, label: 'Upload JPG/PNG/PDF', icon: UploadCloud },
              { id: 'camera' as InputMode, label: 'Camera Capture', icon: Camera },
              { id: 'sms' as InputMode, label: 'Paste SMS', icon: MessageSquareText },
              { id: 'manual' as InputMode, label: 'Type Manually', icon: FileEdit },
            ].map(({ id, label, icon: Icon }) => (
              <button
                key={id}
                type="button"
                onClick={() => {
                  if (id !== 'camera') stopCameraStream();
                  setMode(id);
                  setError(null);
                }}
                className={`flex items-center justify-center gap-2 rounded-xl px-3 py-3 text-sm font-bold transition ${
                  mode === id
                    ? 'bg-navy-50 text-navy-900 border-2 border-navy-700'
                    : 'bg-slate-100 text-slate-600 border-2 border-transparent hover:bg-slate-200'
                }`}
              >
                <Icon className="h-4 w-4" />
                <span>{label}</span>
              </button>
            ))}
          </div>

          {/* Mode Body */}
          {(mode === 'upload' || mode === 'camera') && (
            <div className="space-y-4">
              {mode === 'camera' && (
                <div className="rounded-2xl border border-slate-200 bg-slate-50 p-4 space-y-3">
                  <div className="flex flex-wrap gap-3">
                    <button
                      type="button"
                      onClick={startLiveCamera}
                      className="inline-flex items-center gap-2 rounded-xl bg-navy-800 px-4 py-2.5 text-sm font-bold text-white"
                    >
                      <Camera className="h-4 w-4" />
                      <span>Open Live Camera</span>
                    </button>
                    <label className="inline-flex cursor-pointer items-center gap-2 rounded-xl border border-slate-300 bg-white px-4 py-2.5 text-sm font-bold text-slate-800">
                      <span>Or Choose Camera Image</span>
                      <input
                        type="file"
                        accept="image/*"
                        capture="environment"
                        className="hidden"
                        onChange={(e) => handleFileChange(e.target.files?.[0] || null)}
                      />
                    </label>
                  </div>
                  {cameraActive && (
                    <div className="space-y-3">
                      <video
                        ref={videoRef}
                        autoPlay
                        playsInline
                        className="w-full max-h-72 rounded-xl bg-black object-contain"
                      />
                      <button
                        type="button"
                        onClick={capturePhoto}
                        className="rounded-xl bg-indiaGreen-600 px-5 py-2.5 text-sm font-bold text-white"
                      >
                        Capture Notice Photo
                      </button>
                    </div>
                  )}
                </div>
              )}

              <label className="flex flex-col items-center justify-center rounded-2xl border-2 border-dashed border-slate-300 bg-slate-50 p-8 cursor-pointer hover:border-navy-700 hover:bg-navy-50/40 transition">
                <UploadCloud className="h-12 w-12 text-navy-700" />
                <span className="mt-3 text-base font-bold text-navy-900">
                  {selectedFile ? selectedFile.name : 'Tap here to choose JPG, PNG, or PDF'}
                </span>
                <span className="mt-1 text-xs text-slate-500">
                  Max 10 MB • Aadhaar & bank account numbers are masked automatically
                </span>
                <input
                  type="file"
                  accept=".jpg,.jpeg,.png,.webp,.pdf"
                  className="hidden"
                  onChange={(e) => handleFileChange(e.target.files?.[0] || null)}
                />
              </label>

              {previewUrl && (
                <div className="rounded-2xl border border-slate-200 p-3 bg-white">
                  <div className="text-xs font-bold text-slate-500 mb-2">Notice Preview:</div>
                  <img
                    src={previewUrl}
                    alt="Uploaded notice preview"
                    className="max-h-72 mx-auto rounded-lg object-contain"
                  />
                </div>
              )}
            </div>
          )}

          {(mode === 'sms' || mode === 'manual') && (
            <div className="space-y-3">
              <textarea
                rows={6}
                value={noticeText}
                onChange={(e) => setNoticeText(e.target.value)}
                placeholder="Paste your government SMS or type the notice text here..."
                className="w-full rounded-2xl border-2 border-slate-200 p-4 text-base focus:border-navy-700 focus:outline-none"
              />
              {samples.length > 0 && (
                <div className="space-y-1.5">
                  <div className="text-xs font-bold uppercase tracking-wide text-slate-500">
                    Synthetic Hackathon Sample Notices (Click to Fill):
                  </div>
                  <div className="flex flex-wrap gap-2">
                    {samples.map((s) => (
                      <button
                        key={s.id}
                        type="button"
                        onClick={() => loadSampleText(s)}
                        className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-semibold text-navy-800 hover:bg-navy-50"
                      >
                        {s.title}
                      </button>
                    ))}
                  </div>
                </div>
              )}
              {samplesError && samples.length === 0 && (
                <div className="rounded-xl border border-amber-200 bg-amber-50 px-3 py-2 text-xs font-semibold text-amber-800">
                  {samplesError}
                </div>
              )}
            </div>
          )}

          {/* Optional SMS & Helper Checkbox */}
          <div className="grid gap-4 sm:grid-cols-2 pt-2 border-t border-slate-100">
            <div>
              <label className="block text-xs font-bold text-slate-700 mb-1">
                Mobile Number for Status Updates (Optional, Masked)
              </label>
              <input
                type="tel"
                value={citizenPhone}
                onChange={(e) => setCitizenPhone(e.target.value)}
                placeholder="e.g., 9876543210"
                className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm"
              />
            </div>
            <label className="flex items-center gap-3 rounded-xl border border-slate-200 bg-slate-50 p-3 cursor-pointer">
              <input
                type="checkbox"
                checked={requestHumanHelp}
                onChange={(e) => setRequestHumanHelp(e.target.checked)}
                className="h-5 w-5 accent-navy-800"
              />
              <span className="text-sm font-semibold text-slate-800">
                Also request Human Helper verification
              </span>
            </label>
          </div>

          <button
            type="button"
            onClick={proceedToConsent}
            className="w-full rounded-2xl bg-saffron-600 py-4 text-lg font-extrabold text-white shadow hover:bg-saffron-500 transition"
          >
            Continue to Privacy Consent →
          </button>
        </div>
      )}

      {/* STEP 2: EXPLICIT CONSENT SCREEN */}
      {step === 'consent' && (
        <div className="rounded-3xl border-2 border-navy-700 bg-white p-6 sm:p-8 shadow-md space-y-6 animate-fade-up">
          <div className="flex items-center gap-3">
            <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-navy-100 text-navy-800">
              <ShieldCheck className="h-7 w-7" />
            </div>
            <div>
              <h2 className="text-2xl font-extrabold text-navy-900">
                Citizen Privacy & Consent Screen
              </h2>
              <p className="text-sm text-slate-600">
                SAMJHAO protects your personal information before processing.
              </p>
            </div>
          </div>

          <div className="grid gap-3 sm:grid-cols-2">
            {[
              {
                icon: Lock,
                title: 'Automatic PII Masking',
                desc: 'Aadhaar numbers, bank account numbers, PAN, and phone numbers are masked automatically.',
              },
              {
                icon: Trash2,
                title: '7-Day Auto-Deletion Policy',
                desc: 'Uploaded notice images/PDFs are scheduled for automatic deletion after 7 days, or you can delete immediately.',
              },
            ].map(({ icon: Icon, title, desc }) => (
              <div key={title} className="rounded-2xl border border-slate-200 bg-slate-50 p-4">
                <div className="flex items-center gap-2 font-bold text-navy-900 text-sm">
                  <Icon className="h-4 w-4 text-indiaGreen-600" />
                  <span>{title}</span>
                </div>
                <p className="mt-1 text-xs text-slate-600">{desc}</p>
              </div>
            ))}
          </div>

          <div className="space-y-3 rounded-2xl border border-slate-200 p-4">
            <label className="flex items-start gap-3 cursor-pointer">
              <input
                type="checkbox"
                checked={consentGiven}
                onChange={(e) => setConsentGiven(e.target.checked)}
                className="mt-1 h-5 w-5 accent-indiaGreen-600"
              />
              <span className="text-sm font-bold text-slate-900">
                I give explicit consent for SAMJHAO to extract text from my notice, mask sensitive
                numbers, match verified government rules, and generate an explanation in my
                chosen language.
              </span>
            </label>

            <label className="flex items-start gap-3 cursor-pointer pt-2 border-t border-slate-100">
              <input
                type="checkbox"
                checked={allowExternalLlm}
                onChange={(e) => setAllowExternalLlm(e.target.checked)}
                className="mt-1 h-4 w-4 accent-navy-700"
              />
              <span className="text-xs text-slate-600">
                Optional: Allow external LLM API enhancement if configured on server (leave
                unchecked to keep 100% local rule-grounded processing).
              </span>
            </label>
          </div>

          <div className="flex flex-wrap gap-3">
            <button
              type="button"
              onClick={() => setStep('input')}
              className="rounded-xl border border-slate-300 px-5 py-3.5 text-sm font-bold text-slate-700 hover:bg-slate-50"
            >
              ← Back
            </button>
            <button
              type="button"
              onClick={submitWithConsent}
              disabled={!consentGiven}
              className="flex-1 rounded-xl bg-indiaGreen-600 py-3.5 text-base font-extrabold text-white shadow hover:bg-indiaGreen-700 disabled:opacity-50"
            >
              I Consent — Analyze My Notice Now
            </button>
          </div>
        </div>
      )}

      {/* STEP 3: AI PROCESSING STATUS PAGE */}
      {step === 'processing' && (
        <div className="rounded-3xl border border-slate-200 bg-white p-8 shadow-md space-y-6 text-center animate-fade-up">
          <Loader2 className="mx-auto h-12 w-12 animate-spin text-navy-800" />
          <div>
            <h2 className="text-2xl font-extrabold text-navy-900">
              SAMJHAO AI Pipeline Running...
            </h2>
            <p className="mt-1 text-sm text-slate-600">
              Running OCR, PII masking, official FAISS rule retrieval, and multilingual
              explanation.
            </p>
          </div>

          <div className="mx-auto max-w-md space-y-2.5 text-left">
            {PROCESSING_STAGES.map((label, idx) => {
              const done = idx < stageIndex;
              const current = idx === stageIndex;
              return (
                <div
                  key={label}
                  className={`flex items-center gap-3 rounded-xl px-4 py-2.5 text-sm font-semibold ${
                    done
                      ? 'bg-indiaGreen-50 text-indiaGreen-700'
                      : current
                      ? 'bg-navy-50 text-navy-900 border border-navy-200'
                      : 'text-slate-400'
                  }`}
                >
                  {done ? (
                    <CheckCircle2 className="h-4 w-4 shrink-0 text-indiaGreen-600" />
                  ) : current ? (
                    <Loader2 className="h-4 w-4 shrink-0 animate-spin text-navy-700" />
                  ) : (
                    <div className="h-4 w-4 shrink-0 rounded-full border border-slate-300" />
                  )}
                  <span>{label}</span>
                </div>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
};
