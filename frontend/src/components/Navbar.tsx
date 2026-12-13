import React, { useState } from 'react';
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
  Menu,
  X,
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
  const [mobileOpen, setMobileOpen] = useState(false);

  const navLinks = [
    { to: '/citizen', label: 'Citizen Portal', icon: ShieldCheck },
    { to: '/upload', label: 'Analyze Notice', icon: Upload },
    { to: '/track', label: 'Track Case', icon: FileSearch },
    { to: '/helper', label: 'Helper', icon: UserCheck },
    { to: '/analytics', label: 'Analytics', icon: BarChart3 },
    { to: '/admin', label: 'Admin', icon: Settings },
  ];

  const isActive = (to: string) =>
    location.pathname === to || (to !== '/' && location.pathname.startsWith(to + '/'));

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

      <div className="mx-auto flex max-w-7xl items-center justify-between gap-3 px-4 py-2.5">
        <Link to="/" className="flex shrink-0 items-center gap-2.5" onClick={() => setMobileOpen(false)}>
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-navy-800 text-base font-extrabold text-white shadow-sm">
            S
          </div>
          <div>
            <div className="text-base font-extrabold tracking-tight text-navy-900 leading-none">
              SAMJHAO
            </div>
            <div className="hidden sm:block text-[11px] font-medium text-slate-500">
              Understand the Notice. Know What to Do.
            </div>
          </div>
        </Link>

        <nav className="hidden lg:flex items-center gap-1" aria-label="Primary navigation">
          {navLinks.map(({ to, label, icon: Icon }) => (
            <Link
              key={to}
              to={to}
              className={`flex items-center gap-1.5 rounded-lg px-2.5 py-2 text-xs xl:text-sm font-semibold whitespace-nowrap transition ${
                isActive(to)
                  ? 'bg-navy-800 text-white shadow-sm'
                  : 'text-slate-700 hover:bg-slate-100'
              }`}
            >
              <Icon className="h-4 w-4 shrink-0" />
              <span>{label}</span>
            </Link>
          ))}
        </nav>

        <div className="flex shrink-0 items-center gap-2">
          <div
            className="flex items-center gap-1 rounded-lg border border-slate-200 bg-slate-50 px-2 py-1"
            title="Select preferred explanation & UI language"
          >
            <Languages className="h-4 w-4 text-navy-700" />
            <select
              aria-label="Preferred language"
              value={preferredLang}
              onChange={(e) => setPreferredLang(e.target.value as LanguageCode)}
              className="bg-transparent text-xs sm:text-sm font-semibold text-slate-800 focus:outline-none"
            >
              {LANG_OPTIONS.map((opt) => (
                <option key={opt.code} value={opt.code}>
                  {opt.label}
                </option>
              ))}
            </select>
          </div>

          {user ? (
            <div className="flex items-center gap-2 rounded-lg border border-slate-200 bg-white px-2.5 py-1">
              <div className="hidden sm:block text-right">
                <div className="text-xs font-bold text-slate-800 max-w-[110px] truncate">{user.full_name}</div>
                <div className="text-[10px] uppercase tracking-wide text-navy-700">
                  {user.role}
                </div>
              </div>
              <button
                type="button"
                onClick={logout}
                title="Sign out"
                aria-label="Sign out"
                className="rounded-md p-1.5 text-slate-500 hover:bg-red-50 hover:text-red-600"
              >
                <LogOut className="h-4 w-4" />
              </button>
            </div>
          ) : (
            <Link
              to="/helper/login"
              className="rounded-lg border border-navy-700 px-3 py-1.5 text-xs sm:text-sm font-semibold text-navy-800 hover:bg-navy-50 whitespace-nowrap"
            >
              Sign In
            </Link>
          )}

          <button
            type="button"
            onClick={() => setMobileOpen((v) => !v)}
            aria-label={mobileOpen ? 'Close navigation menu' : 'Open navigation menu'}
            aria-expanded={mobileOpen}
            className="lg:hidden rounded-lg border border-slate-200 p-2 text-slate-700 hover:bg-slate-100"
          >
            {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>
        </div>
      </div>

      {mobileOpen && (
        <nav
          className="lg:hidden border-t border-slate-200 bg-white px-4 py-3 grid grid-cols-2 gap-2"
          aria-label="Mobile navigation"
        >
          {navLinks.map(({ to, label, icon: Icon }) => (
            <Link
              key={to}
              to={to}
              onClick={() => setMobileOpen(false)}
              className={`flex items-center gap-2 rounded-xl px-3 py-2.5 text-sm font-semibold transition ${
                isActive(to)
                  ? 'bg-navy-800 text-white shadow-sm'
                  : 'bg-slate-50 text-slate-700 hover:bg-slate-100'
              }`}
            >
              <Icon className="h-4 w-4 shrink-0" />
              <span>{label}</span>
            </Link>
          ))}
        </nav>
      )}
    </header>
  );
};
