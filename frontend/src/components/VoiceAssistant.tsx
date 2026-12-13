import React, { useState } from 'react';
import { Mic, MicOff, Volume2, VolumeX, Send, MessageCircleQuestion, ExternalLink } from 'lucide-react';
import { apiRequest } from '../api/client';
import { LanguageCode } from '../types';

interface Props {
  caseId?: string;
  language: LanguageCode;
}

const QUICK_QUESTIONS: Array<{ label: string; query: string }> = [
  { label: 'Why did I receive this notice?', query: 'Why was my notice or benefit stopped?' },
  { label: 'What documents should I carry?', query: 'What documents should I carry?' },
  { label: 'What is my last date?', query: 'What is my last date?' },
  { label: 'What should I do next?', query: 'What should I do next?' },
];

const BCP47_MAP: Record<LanguageCode, string> = {
  ta: 'ta-IN',
  hi: 'hi-IN',
  or: 'or-IN',
  en: 'en-IN',
};

export function speakText(text: string, lang: LanguageCode) {
  if (!('speechSynthesis' in window)) return;
  window.speechSynthesis.cancel();
  const utter = new SpeechSynthesisUtterance(text);
  utter.lang = BCP47_MAP[lang] || 'en-IN';
  utter.rate = 0.92;
  window.speechSynthesis.speak(utter);
}

export function stopSpeaking() {
  if ('speechSynthesis' in window) {
    window.speechSynthesis.cancel();
  }
}

export const VoiceAssistant: React.FC<Props> = ({ caseId, language }) => {
  const [question, setQuestion] = useState('');
  const [answer, setAnswer] = useState<string | null>(null);
  const [citations, setCitations] = useState<
    Array<{ source_name: string; official_url: string; published_date: string }>
  >([]);
  const [listening, setListening] = useState(false);
  const [loading, setLoading] = useState(false);
  const [speechNotice, setSpeechNotice] = useState<string | null>(null);

  const askQuestion = async (qText: string) => {
    const trimmed = qText.trim();
    if (!trimmed) return;
    setLoading(true);
    setSpeechNotice(null);
    try {
      const res = await apiRequest<{
        answer: string;
        citations: Array<{ source_name: string; official_url: string; published_date: string }>;
      }>('/api/voice/ask', {
        method: 'POST',
        body: JSON.stringify({ case_id: caseId, question: trimmed, language }),
      });
      setAnswer(res.answer);
      setCitations(res.citations || []);
      speakText(res.answer, language);
    } catch (err: any) {
      setAnswer(err.message || 'Could not answer right now.');
    } finally {
      setLoading(false);
    }
  };

  const startVoiceInput = () => {
    const SpeechRecognition =
      (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (!SpeechRecognition) {
      setSpeechNotice(
        'Browser speech recognition is unavailable here. Please type your question or tap a quick question below.'
      );
      return;
    }
    try {
      const recognition = new SpeechRecognition();
      recognition.lang = BCP47_MAP[language] || 'en-IN';
      recognition.interimResults = false;
      recognition.maxAlternatives = 1;

      setListening(true);
      setSpeechNotice(null);
      recognition.onresult = (event: any) => {
        const transcript = event.results[0][0].transcript;
        setQuestion(transcript);
        setListening(false);
        askQuestion(transcript);
      };
      recognition.onerror = () => {
        setListening(false);
        setSpeechNotice(
          'Microphone input could not be captured. You can type or tap a quick question.'
        );
      };
      recognition.onend = () => setListening(false);
      recognition.start();
    } catch {
      setListening(false);
      setSpeechNotice('Could not start voice recognition here. Please type your question below.');
    }
  };

  return (
    <div className="rounded-2xl border-2 border-navy-100 bg-white p-5 shadow-sm">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2.5">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-saffron-100 text-saffron-600">
            <MessageCircleQuestion className="h-5 w-5" />
          </div>
          <div>
            <h3 className="text-lg font-bold text-navy-900">
              Multilingual Voice & Question Assistant
            </h3>
            <p className="text-xs text-slate-500">
              Speak or tap a question — answers are grounded strictly in verified official rules
            </p>
          </div>
        </div>
        <button
          type="button"
          onClick={startVoiceInput}
          className={`flex items-center gap-2 rounded-xl px-4 py-2.5 text-sm font-bold text-white shadow-sm transition ${
            listening ? 'bg-red-600 animate-pulse' : 'bg-navy-800 hover:bg-navy-700'
          }`}
        >
          {listening ? <MicOff className="h-4 w-4" /> : <Mic className="h-4 w-4" />}
          <span>{listening ? 'Listening...' : 'Speak Question'}</span>
        </button>
      </div>

      {speechNotice && (
        <div className="mt-3 rounded-lg bg-amber-50 px-3 py-2 text-xs text-amber-800">
          {speechNotice}
        </div>
      )}

      <div className="mt-4 flex flex-wrap gap-2">
        {QUICK_QUESTIONS.map((item) => (
          <button
            key={item.query}
            type="button"
            onClick={() => {
              setQuestion(item.query);
              askQuestion(item.query);
            }}
            className="rounded-full border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:border-navy-600 hover:bg-navy-50"
          >
            {item.label}
          </button>
        ))}
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          askQuestion(question);
        }}
        className="mt-3 flex gap-2"
      >
        <input
          type="text"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="Ask in simple words (e.g., What documents should I carry?)"
          className="flex-1 rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm focus:border-navy-700 focus:outline-none"
        />
        <button
          type="submit"
          disabled={loading}
          className="flex items-center gap-1.5 rounded-xl bg-saffron-600 px-4 py-2.5 text-sm font-bold text-white hover:bg-saffron-500 disabled:opacity-50"
        >
          <Send className="h-4 w-4" />
          <span>{loading ? '...' : 'Ask'}</span>
        </button>
      </form>

      {answer && (
        <div className="mt-4 rounded-xl border border-indiaGreen-600/20 bg-indiaGreen-50 p-4 animate-fade-up">
          <div className="flex items-start justify-between gap-3">
            <p className="text-base font-medium leading-relaxed text-slate-900">{answer}</p>
            <div className="flex shrink-0 items-center gap-1.5">
              <button
                type="button"
                onClick={() => speakText(answer, language)}
                title="Listen again"
                aria-label="Listen again"
                className="rounded-lg bg-white p-2 text-indiaGreen-700 shadow-sm hover:bg-slate-50"
              >
                <Volume2 className="h-5 w-5" />
              </button>
              <button
                type="button"
                onClick={stopSpeaking}
                title="Stop audio"
                aria-label="Stop audio"
                className="rounded-lg bg-white p-2 text-slate-600 shadow-sm hover:bg-slate-50"
              >
                <VolumeX className="h-5 w-5" />
              </button>
            </div>
          </div>
          {citations.length > 0 && (
            <div className="mt-2 flex flex-wrap gap-2 border-t border-green-200 pt-2">
              {citations.map((c, idx) => (
                <a
                  key={idx}
                  href={c.official_url}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1 text-xs font-semibold text-navy-800 underline"
                >
                  <span>
                    {c.source_name} ({c.published_date})
                  </span>
                  <ExternalLink className="h-3 w-3" />
                </a>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
};
