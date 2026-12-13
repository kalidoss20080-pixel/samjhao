import React from 'react';
import { BrowserRouter, Routes, Route, Link } from 'react-router-dom';
import { AuthProvider } from './context/AuthContext';
import { Navbar } from './components/Navbar';
import { LandingPage } from './pages/LandingPage';
import { CitizenDashboardPage } from './pages/CitizenDashboardPage';
import { UploadNoticePage } from './pages/UploadNoticePage';
import { NoticeAnalysisPage } from './pages/NoticeAnalysisPage';
import { ActionPlanPage } from './pages/ActionPlanPage';
import { ReplyGenerationPage } from './pages/ReplyGenerationPage';
import { CaseTrackingPage } from './pages/CaseTrackingPage';
import { LoginPage } from './pages/LoginPage';
import { HelperDashboardPage } from './pages/HelperDashboardPage';
import { AnalyticsPage } from './pages/AnalyticsPage';
import { AdminPage } from './pages/AdminPage';

const NotFoundPage: React.FC = () => (
  <div className="mx-auto max-w-xl px-4 py-16 text-center space-y-4">
    <div className="inline-flex h-14 w-14 items-center justify-center rounded-2xl bg-navy-100 text-2xl font-extrabold text-navy-900">
      404
    </div>
    <h1 className="text-2xl font-extrabold text-navy-900">Page Not Found</h1>
    <p className="text-sm text-slate-600">
      The SAMJHAO page you requested does not exist or has moved.
    </p>
    <div className="flex flex-wrap justify-center gap-3 pt-2">
      <Link
        to="/"
        className="rounded-xl bg-navy-800 px-5 py-2.5 text-sm font-bold text-white hover:bg-navy-700"
      >
        Back to Home
      </Link>
      <Link
        to="/citizen"
        className="rounded-xl border border-slate-300 bg-white px-5 py-2.5 text-sm font-bold text-slate-800 hover:bg-slate-50"
      >
        Open Citizen Portal
      </Link>
    </div>
  </div>
);

export function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <div className="min-h-screen flex flex-col bg-slate-50">
          <Navbar />
          <main className="flex-1">
            <Routes>
              <Route path="/" element={<LandingPage />} />
              <Route path="/citizen" element={<CitizenDashboardPage />} />
              <Route path="/dashboard" element={<CitizenDashboardPage />} />
              <Route path="/upload" element={<UploadNoticePage />} />
              <Route path="/consent" element={<UploadNoticePage />} />
              <Route path="/processing" element={<UploadNoticePage />} />
              <Route path="/cases/:caseId" element={<NoticeAnalysisPage />} />
              <Route path="/cases/:caseId/action-plan" element={<ActionPlanPage />} />
              <Route path="/cases/:caseId/reply" element={<ReplyGenerationPage />} />
              <Route path="/track" element={<CaseTrackingPage />} />
              <Route path="/track/:caseId" element={<CaseTrackingPage />} />
              <Route path="/history" element={<CaseTrackingPage />} />
              <Route path="/helper/login" element={<LoginPage />} />
              <Route path="/login" element={<LoginPage />} />
              <Route path="/register" element={<LoginPage defaultTab="register" />} />
              <Route path="/helper" element={<HelperDashboardPage />} />
              <Route path="/analytics" element={<AnalyticsPage />} />
              <Route path="/admin" element={<AdminPage />} />
              <Route path="*" element={<NotFoundPage />} />
            </Routes>
          </main>
          <footer className="border-t border-slate-200 bg-white py-6 text-center text-xs text-slate-500">
            <div className="mx-auto max-w-7xl px-4 flex flex-wrap items-center justify-between gap-2">
              <span>
                <strong>SAMJHAO</strong> – Understand the Notice. Know What to Do.
              </span>
              <span>
                Built by <strong>CODE PIRATES</strong> (Chennai Institute of Technology) • Code
                Relay 5.0
              </span>
            </div>
          </footer>
        </div>
      </BrowserRouter>
    </AuthProvider>
  );
}

export default App;
