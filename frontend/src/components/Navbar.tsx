import React from 'react';
import { Link, useLocation } from 'react-router-dom';
import {
  ShieldCheck,
  FileSearch,
  UserCheck,
  BarChart3,
  Settings,
  LogOut,
  Languages,
  Upload,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { LanguageCode } from '../types';

const LANG_OPTIONS: Array<{ code: LanguageCode; label: string }> = [
  { code: 'ta', label: 'தமிழ்' },
  { code: 'hi', label: 'हिन्दी' },
  { code: 'or', label: 'ଓଡ଼ିଆ' },
  { code: 'en', label: 'English' },
];

export const Navbar: React.FC = () => {
  const { user, preferredLang, setPreferredLang, logout } = useAuth();
  const location = useLocation();

  const navLinks = [
    { to: '/citizen', label: 'Citizen Portal', icon: ShieldCheck },
    { to: '/upload', label: 'Analyze Notice', icon: Upload },
    { to: '/track', label: 'Track Case', icon: FileSearch },
    { to: '/helper', label: 'Helper Dashboard', icon: UserCheck },
    { to: '/analytics', label: 'Analytics', icon: BarChart3 },
    { to: '/admin', label: 'Admin & Privacy', icon: Settings },
  ];

  return (
    <header className="sticky top-0 z-40 border-b border-slate-200 bg-white/95 backdrop-blur">
      <div className="bg-navy-900 px-4 py-1.5 text-xs text-slate-200">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-2">
          <span>
            <strong>SAMJHAO</strong> • Code Relay 5.0 (Governance & Public Services | Web2 – AI for Bharat)
          </span>
          <span className="text-saffron-100">
            Team <strong>CODE PIRATES</strong> • Chennai Institute of Technology
          </span>
        </div>
      </div>

      <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-4 py-3">
        <Link to="/" className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-navy-800 text-lg font-extrabold text-white shadow-sm">
            S
          </div>
          <div>
            <div className="text-lg font-extrabold tracking-tight text-navy-900 leading-none">
              SAMJHAO
            </div>
            <div className="text-xs font-medium text-slate-500">
              Understand the Notice. Know What to Do.
            </div>
          </div>
        </Link>

        <nav className="flex flex-wrap items-center gap-1.5">
          {navLinks.map(({ to, label, icon: Icon }) => {
            const active =
              location.pathname === to ||
              (to !== '/' && location.pathname.startsWith(to + '/'));
            return (
              <Link
                key={to}
                to={to}
                className={`flex items-center gap-1.5 rounded-lg px-3 py-2 text-sm font-semibold transition ${
                  active
                    ? 'bg-navy-800 text-white shadow-sm'
                    : 'text-slate-700 hover:bg-slate-100'
                }`}
              >
                <Icon className="h-4 w-4" />
                <span>{label}</span>
              </Link>
            );
          })}
        </nav>

        <div className="flex items-center gap-2">
          <div className="flex items-center gap-1 rounded-lg border border-slate-200 bg-slate-50 px-2 py-1">
            <Languages className="h-4 w-4 text-navy-700" />
            <select
              aria-label="Preferred language"
              value={preferredLang}
              onChange={(e) => setPreferredLang(e.target.value as LanguageCode)}
              className="bg-transparent text-sm font-semibold text-slate-800 focus:outline-none"
            >
              {LANG_OPTIONS.map((opt) => (
                <option key={opt.code} value={opt.code}>
                  {opt.label}
                </option>
              ))}
            </select>
          </div>

          {user ? (
            <div className="flex items-center gap-2 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5">
              <div className="text-right">
                <div className="text-xs font-bold text-slate-800">{user.full_name}</div>
                <div className="text-[11px] uppercase tracking-wide text-navy-700">
                  {user.role}
                </div>
              </div>
              <button
                onClick={logout}
                title="Sign out"
                className="rounded-md p-1.5 text-slate-500 hover:bg-red-50 hover:text-red-600"
              >
                <LogOut className="h-4 w-4" />
              </button>
            </div>
          ) : (
            <Link
              to="/helper/login"
              className="rounded-lg border border-navy-700 px-3 py-1.5 text-sm font-semibold text-navy-800 hover:bg-navy-50"
            >
              Sign In
            </Link>
          )}
        </div>
      </div>
    </header>
  );
};
