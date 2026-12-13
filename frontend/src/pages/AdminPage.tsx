import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Settings, Trash2, Shield, BookOpen, ExternalLink } from 'lucide-react';
import { apiRequest } from '../api/client';
import { useAuth } from '../context/AuthContext';

export const AdminPage: React.FC = () => {
  const { user } = useAuth();
  const [publicConfig, setPublicConfig] = useState<any>(null);
  const [settingsList, setSettingsList] = useState<any[]>([]);
  const [auditLogs, setAuditLogs] = useState<any[]>([]);
  const [ragSources, setRagSources] = useState<any[]>([]);
  const [retentionInput, setRetentionInput] = useState('7');
  const [loading, setLoading] = useState(true);
  const [msg, setMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadData = async () => {
    setLoading(true);
    setError(null);
    const errors: string[] = [];
    await Promise.all([
      apiRequest('/api/admin/public-config')
        .then(setPublicConfig)
        .catch((e) => errors.push(e.message)),
      apiRequest<{ sources: any[] }>('/api/admin/rag-sources')
        .then((res) => setRagSources(res.sources || []))
        .catch((e) => errors.push(e.message)),
      ...(user && (user.role === 'admin' || user.role === 'helper')
        ? [
            apiRequest<any[]>('/api/admin/settings')
              .then((rows) => {
                setSettingsList(rows);
                const ret = rows.find((r) => r.key === 'file_retention_days');
                if (ret) setRetentionInput(ret.value);
              })
              .catch((e) => errors.push(e.message)),
            apiRequest<any[]>('/api/admin/audit-logs')
              .then(setAuditLogs)
              .catch((e) => errors.push(e.message)),
          ]
        : []),
    ]);
    if (errors.length > 0) {
      setError(errors[0]);
    }
    setLoading(false);
  };

  useEffect(() => {
    loadData();
  }, [user]);

  const updateRetention = async () => {
    setMsg(null);
    setError(null);
    const parsedDays = Number(retentionInput);
    if (!Number.isInteger(parsedDays) || parsedDays < 1 || parsedDays > 90) {
      setError('Retention days must be a whole number between 1 and 90.');
      return;
    }
    try {
      await apiRequest('/api/admin/settings/file_retention_days', {
        method: 'PUT',
        body: JSON.stringify({ value: String(parsedDays) }),
      });
      setMsg(`Updated file retention policy to ${parsedDays} days.`);
      loadData();
    } catch (e: any) {
      setError(e.message);
    }
  };

  const triggerPurge = async () => {
    setMsg(null);
    setError(null);
    try {
      const res = await apiRequest<{ purged_files: number }>('/api/admin/purge-expired', {
        method: 'POST',
      });
      setMsg(`Retention purge complete: ${res.purged_files} expired file(s) deleted.`);
      loadData();
    } catch (e: any) {
      setError(e.message);
    }
  };

  return (
    <div className="mx-auto max-w-7xl px-4 py-8 space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-extrabold text-navy-900">
            Admin Settings, Privacy Governance & Audit Logs
          </h1>
          <p className="text-xs text-slate-500">
            Configurable 7-day file retention, RAG knowledge base governance, and masked audit logs.
          </p>
        </div>
        {!user && (
          <Link
            to="/helper/login"
            className="rounded-xl bg-navy-800 px-4 py-2 text-xs font-bold text-white"
          >
            Sign In as Admin for Controls
          </Link>
        )}
      </div>

      {loading && (
        <div className="rounded-xl bg-white border border-slate-200 p-4 text-sm text-slate-500">
          Loading governance configuration and RAG knowledge base...
        </div>
      )}
      {msg && <div className="rounded-xl bg-emerald-50 border border-emerald-200 p-3 text-sm font-bold text-emerald-800">{msg}</div>}
      {error && <div className="rounded-xl bg-red-50 border border-red-200 p-3 text-sm font-bold text-red-700">{error}</div>}
      {user && user.role === 'citizen' && (
        <div className="rounded-xl bg-amber-50 border border-amber-200 p-3 text-xs font-semibold text-amber-900">
          You are signed in as a Citizen. Retention controls and masked audit logs require an Admin or Helper account.
        </div>
      )}

      {/* System Runtime Info */}
      {publicConfig && (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <div className="rounded-2xl border border-slate-200 bg-white p-4">
            <div className="text-[11px] font-bold uppercase text-slate-500">Default Retention</div>
            <div className="mt-1 text-xl font-extrabold text-navy-900">
              {publicConfig.file_retention_days} Days
            </div>
          </div>
          <div className="rounded-2xl border border-slate-200 bg-white p-4">
            <div className="text-[11px] font-bold uppercase text-slate-500">RAG Vector Backend</div>
            <div className="mt-1 text-sm font-extrabold text-navy-900">
              {publicConfig.rag_embedding_backend}
            </div>
          </div>
          <div className="rounded-2xl border border-slate-200 bg-white p-4">
            <div className="text-[11px] font-bold uppercase text-slate-500">SMS Provider Mode</div>
            <div className="mt-1 text-sm font-extrabold text-amber-700">
              {publicConfig.sms_provider_mode}
            </div>
          </div>
          <div className="rounded-2xl border border-slate-200 bg-white p-4">
            <div className="text-[11px] font-bold uppercase text-slate-500">External LLM API</div>
            <div className="mt-1 text-sm font-extrabold text-slate-800">
              {publicConfig.external_llm_configured ? 'Configured' : 'Local Rule-Grounded Engine'}
            </div>
          </div>
        </div>
      )}

      {/* Admin Controls */}
      {user?.role === 'admin' && (
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm space-y-4">
          <div className="flex items-center gap-2">
            <Settings className="h-5 w-5 text-navy-800" />
            <h2 className="text-lg font-extrabold text-navy-900">
              Privacy & Retention Policy Controls
            </h2>
          </div>
          <div className="flex flex-wrap items-end gap-3">
            <div>
              <label className="block text-xs font-bold text-slate-600 mb-1">
                Uploaded File Retention (Days)
              </label>
              <input
                type="number"
                min={1}
                max={90}
                value={retentionInput}
                onChange={(e) => setRetentionInput(e.target.value)}
                className="w-36 rounded-xl border border-slate-300 px-3 py-2 text-sm font-bold"
              />
            </div>
            <button
              type="button"
              onClick={updateRetention}
              className="rounded-xl bg-navy-800 px-5 py-2.5 text-sm font-bold text-white"
            >
              Save Retention Policy
            </button>
            <button
              type="button"
              onClick={triggerPurge}
              className="inline-flex items-center gap-1.5 rounded-xl border border-red-300 bg-red-50 px-4 py-2.5 text-sm font-bold text-red-700"
            >
              <Trash2 className="h-4 w-4" />
              <span>Run Expired File Purge Now</span>
            </button>
          </div>
        </div>
      )}

      {/* Curated Official RAG Knowledge Base */}
      <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm space-y-4">
        <div className="flex items-center gap-2">
          <BookOpen className="h-5 w-5 text-navy-800" />
          <h2 className="text-lg font-extrabold text-navy-900">
            Verified Official Government Rule Knowledge Base ({ragSources.length})
          </h2>
        </div>
        <div className="grid gap-3 md:grid-cols-2">
          {ragSources.map((src) => (
            <div
              key={src.rule_id}
              className={`rounded-xl border p-4 ${
                src.is_outdated ? 'border-amber-300 bg-amber-50' : 'border-slate-200 bg-slate-50'
              }`}
            >
              <div className="flex items-center justify-between gap-2">
                <span className="font-mono text-xs font-bold text-navy-800">{src.rule_id}</span>
                <span className="text-xs font-semibold text-slate-600">
                  Updated: {src.published_date} {src.is_outdated ? '(Outdated)' : '(Current)'}
                </span>
              </div>
              <div className="mt-1 text-sm font-extrabold text-slate-900">{src.scheme_name}</div>
              <div className="text-xs text-slate-600">{src.source_name}</div>
              <a
                href={src.official_url}
                target="_blank"
                rel="noreferrer"
                className="mt-2 inline-flex items-center gap-1 text-xs font-bold text-navy-700 underline"
              >
                <span>{src.official_url}</span>
                <ExternalLink className="h-3 w-3" />
              </a>
            </div>
          ))}
        </div>
      </div>

      {/* Masked Audit Trail */}
      {(user?.role === 'admin' || user?.role === 'helper') && (
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm space-y-4">
          <div className="flex items-center gap-2">
            <Shield className="h-5 w-5 text-indiaGreen-600" />
            <h2 className="text-lg font-extrabold text-navy-900">Security & Privacy Audit Trail</h2>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-200 text-slate-500 uppercase">
                  <th className="py-2 pr-3">Timestamp</th>
                  <th className="py-2 pr-3">Actor</th>
                  <th className="py-2 pr-3">Action</th>
                  <th className="py-2 pr-3">Resource</th>
                  <th className="py-2">Masked Details</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {auditLogs.map((l) => (
                  <tr key={l.id}>
                    <td className="py-2 pr-3 whitespace-nowrap text-slate-500">
                      {l.created_at ? new Date(l.created_at).toLocaleString() : ''}
                    </td>
                    <td className="py-2 pr-3 font-bold text-slate-800">
                      {l.actor_username} ({l.actor_role})
                    </td>
                    <td className="py-2 pr-3 font-mono font-bold text-navy-800">{l.action}</td>
                    <td className="py-2 pr-3 font-mono">{l.resource_id}</td>
                    <td className="py-2 text-slate-600">{l.details_masked}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
};
