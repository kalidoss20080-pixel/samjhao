import React from 'react';
import { BrowserRouter, Routes, Route } from 'react-router-dom';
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
              <Route path="/upload" element={<UploadNoticePage />} />
              <Route path="/consent" element={<UploadNoticePage />} />
              <Route path="/processing" element={<UploadNoticePage />} />
              <Route path="/cases/:caseId" element={<NoticeAnalysisPage />} />
              <Route path="/cases/:caseId/action-plan" element={<ActionPlanPage />} />
              <Route path="/cases/:caseId/reply" element={<ReplyGenerationPage />} />
              <Route path="/track" element={<CaseTrackingPage />} />
              <Route path="/track/:caseId" element={<CaseTrackingPage />} />
              <Route path="/helper/login" element={<LoginPage />} />
              <Route path="/helper" element={<HelperDashboardPage />} />
              <Route path="/analytics" element={<AnalyticsPage />} />
              <Route path="/admin" element={<AdminPage />} />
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
