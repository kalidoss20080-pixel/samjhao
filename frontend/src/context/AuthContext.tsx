import React, { createContext, useContext, useEffect, useState } from 'react';
import { apiRequest } from '../api/client';
import { LanguageCode, User } from '../types';

interface AuthContextValue {
  user: User | null;
  loading: boolean;
  preferredLang: LanguageCode;
  setPreferredLang: (lang: LanguageCode) => void;
  login: (username: string, password: string) => Promise<User>;
  register: (payload: {
    username: string;
    email: string;
    full_name: string;
    password: string;
    preferred_language: LanguageCode;
    phone?: string;
  }) => Promise<User>;
  logout: () => void;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  const [preferredLang, setPreferredLangState] = useState<LanguageCode>(() => {
    const saved = localStorage.getItem('samjhao_lang');
    if (saved === 'ta' || saved === 'hi' || saved === 'or' || saved === 'en') {
      return saved;
    }
    return 'ta';
  });

  const setPreferredLang = (lang: LanguageCode) => {
    setPreferredLangState(lang);
    localStorage.setItem('samjhao_lang', lang);
  };

  useEffect(() => {
    const onExpired = () => setUser(null);
    window.addEventListener('samjhao-auth-expired', onExpired);
    const token = localStorage.getItem('samjhao_token');
    if (!token) {
      setLoading(false);
      return () => window.removeEventListener('samjhao-auth-expired', onExpired);
    }
    apiRequest<User>('/api/auth/me')
      .then((u) => setUser(u))
      .catch(() => localStorage.removeItem('samjhao_token'))
      .finally(() => setLoading(false));
    return () => window.removeEventListener('samjhao-auth-expired', onExpired);
  }, []);

  const login = async (username: string, password: string) => {
    const res = await apiRequest<{ access_token: string; user: User }>('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify({ username, password }),
    });
    localStorage.setItem('samjhao_token', res.access_token);
    setUser(res.user);
    return res.user;
  };

  const register = async (payload: {
    username: string;
    email: string;
    full_name: string;
    password: string;
    preferred_language: LanguageCode;
    phone?: string;
  }) => {
    const res = await apiRequest<{ access_token: string; user: User }>('/api/auth/register', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
    localStorage.setItem('samjhao_token', res.access_token);
    setUser(res.user);
    return res.user;
  };

  const logout = () => {
    localStorage.removeItem('samjhao_token');
    setUser(null);
  };

  return (
    <AuthContext.Provider
      value={{ user, loading, preferredLang, setPreferredLang, login, register, logout }}
    >
      {children}
    </AuthContext.Provider>
  );
};

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider');
  return ctx;
}
