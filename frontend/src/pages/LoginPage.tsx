import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Lock, UserPlus } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { LanguageCode } from '../types';

const DEMO_LOGIN_ENABLED = import.meta.env.VITE_ENABLE_DEMO_LOGIN === 'true';

export const LoginPage: React.FC<{ defaultTab?: 'login' | 'register' }> = ({
  defaultTab = 'login',
}) => {
  const { login, register, preferredLang } = useAuth();
  const navigate = useNavigate();
  const [tab, setTab] = useState<'login' | 'register'>(defaultTab);

  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [email, setEmail] = useState('');
  const [fullName, setFullName] = useState('');
  const [phone, setPhone] = useState('');
  const [regLang, setRegLang] = useState<LanguageCode>(preferredLang);

  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      if (tab === 'login') {
        const u = await login(username, password);
        if (u.role === 'helper') navigate('/helper');
        else if (u.role === 'admin') navigate('/admin');
        else navigate('/citizen');
      } else {
        await register({
          username,
          email,
          full_name: fullName,
          password,
          preferred_language: regLang,
          phone: phone.trim() || undefined,
        });
        navigate('/citizen');
      }
    } catch (err: any) {
      setError(err.message || 'Authentication failed');
    } finally {
      setLoading(false);
    }
  };

  const fillCreds = (u: string, p: string) => {
    setTab('login');
    setUsername(u);
    setPassword(p);
    setError(null);
  };

  return (
    <div className="mx-auto max-w-md px-4 py-12">
      <div className="rounded-3xl border border-slate-200 bg-white p-8 shadow-md space-y-6">
        <div className="text-center space-y-2">
          <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-navy-800 text-white">
            {tab === 'login' ? <Lock className="h-6 w-6" /> : <UserPlus className="h-6 w-6" />}
          </div>
          <h1 className="text-2xl font-extrabold text-navy-900">
            {tab === 'login' ? 'SAMJHAO Sign-In' : 'Create Citizen Account'}
          </h1>
          <p className="text-xs text-slate-600">
            Role-based access separates Citizen, Verified Helper, and Admin operations.
          </p>
        </div>

        <div className="grid grid-cols-2 rounded-xl bg-slate-100 p-1">
          <button
            type="button"
            onClick={() => {
              setTab('login');
              setError(null);
            }}
            className={`rounded-lg py-2 text-xs font-bold transition ${
              tab === 'login' ? 'bg-white text-navy-900 shadow-sm' : 'text-slate-600'
            }`}
          >
            Sign In
          </button>
          <button
            type="button"
            onClick={() => {
              setTab('register');
              setError(null);
            }}
            className={`rounded-lg py-2 text-xs font-bold transition ${
              tab === 'register' ? 'bg-white text-navy-900 shadow-sm' : 'text-slate-600'
            }`}
          >
            Citizen Register
          </button>
        </div>

        {DEMO_LOGIN_ENABLED && tab === 'login' && (
          <div className="rounded-2xl border border-slate-200 bg-slate-50 p-3 space-y-2">
            <div className="text-[11px] font-extrabold uppercase tracking-wide text-slate-500">
              Local Demo Accounts (1-Click Fill)
            </div>
            <div className="grid grid-cols-3 gap-2">
              <button
                type="button"
                onClick={() => fillCreds('citizen', 'Citizen@123')}
                className="rounded-lg border border-slate-300 bg-white py-1.5 text-xs font-bold text-slate-800 hover:bg-navy-50"
              >
                Citizen
              </button>
              <button
                type="button"
                onClick={() => fillCreds('helper', 'Helper@123')}
                className="rounded-lg border border-navy-600 bg-navy-50 py-1.5 text-xs font-bold text-navy-900 hover:bg-navy-100"
              >
                Helper
              </button>
              <button
                type="button"
                onClick={() => fillCreds('admin', 'Admin@123')}
                className="rounded-lg border border-slate-300 bg-white py-1.5 text-xs font-bold text-slate-800 hover:bg-navy-50"
              >
                Admin
              </button>
            </div>
          </div>
        )}

        {error && <div className="rounded-xl bg-red-50 p-3 text-xs font-bold text-red-700">{error}</div>}

        <form onSubmit={handleSubmit} className="space-y-4">
          {tab === 'register' && (
            <>
              <div>
                <label className="block text-xs font-bold text-slate-700 mb-1">Full Name</label>
                <input
                  type="text"
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm font-semibold"
                  required
                />
              </div>
              <div>
                <label className="block text-xs font-bold text-slate-700 mb-1">Email</label>
                <input
                  type="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm font-semibold"
                  required
                />
              </div>
            </>
          )}

          <div>
            <label className="block text-xs font-bold text-slate-700 mb-1">Username</label>
            <input
              type="text"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm font-semibold"
              minLength={3}
              required
            />
          </div>

          <div>
            <label className="block text-xs font-bold text-slate-700 mb-1">Password</label>
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm font-semibold"
              minLength={6}
              required
            />
          </div>

          {tab === 'register' && (
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-bold text-slate-700 mb-1">Language</label>
                <select
                  value={regLang}
                  onChange={(e) => setRegLang(e.target.value as LanguageCode)}
                  className="w-full rounded-xl border border-slate-300 px-3 py-2.5 text-sm font-semibold"
                >
                  <option value="ta">Tamil</option>
                  <option value="hi">Hindi</option>
                  <option value="or">Odia</option>
                  <option value="en">English</option>
                </select>
              </div>
              <div>
                <label className="block text-xs font-bold text-slate-700 mb-1">Phone (Optional)</label>
                <input
                  type="tel"
                  value={phone}
                  onChange={(e) => setPhone(e.target.value)}
                  placeholder="9876543210"
                  className="w-full rounded-xl border border-slate-300 px-3 py-2.5 text-sm font-semibold"
                />
              </div>
            </div>
          )}

          <button
            type="submit"
            disabled={loading}
            className="w-full rounded-xl bg-navy-800 py-3 text-sm font-extrabold text-white hover:bg-navy-700 disabled:opacity-50"
          >
            {loading ? 'Please wait...' : tab === 'login' ? 'Sign In' : 'Create Citizen Account'}
          </button>
        </form>
      </div>
    </div>
  );
};
