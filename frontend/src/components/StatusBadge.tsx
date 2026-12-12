import React from 'react';

export const StatusBadge: React.FC<{ status: string }> = ({ status }) => {
  const styles: Record<string, string> = {
    Uploaded: 'bg-slate-100 text-slate-800 border-slate-300',
    Processing: 'bg-blue-100 text-blue-800 border-blue-300',
    'AI Analysis Completed': 'bg-indigo-100 text-indigo-800 border-indigo-300',
    'Awaiting Human Verification': 'bg-amber-100 text-amber-900 border-amber-300',
    'Verification Completed': 'bg-emerald-100 text-emerald-800 border-emerald-300',
    'Action Required': 'bg-orange-100 text-orange-900 border-orange-300',
    Resolved: 'bg-green-100 text-green-900 border-green-300',
  };
  const cls = styles[status] || 'bg-slate-100 text-slate-800 border-slate-300';
  return (
    <span className={`inline-flex items-center rounded-full border px-3 py-1 text-xs font-bold ${cls}`}>
      {status}
    </span>
  );
};

export const PriorityBadge: React.FC<{ priority: string }> = ({ priority }) => {
  const styles: Record<string, string> = {
    URGENT: 'bg-red-600 text-white',
    HIGH: 'bg-orange-600 text-white',
    MEDIUM: 'bg-amber-500 text-white',
    LOW: 'bg-slate-600 text-white',
  };
  return (
    <span className={`inline-flex items-center rounded-md px-2.5 py-0.5 text-xs font-bold ${styles[priority] || styles.LOW}`}>
      {priority}
    </span>
  );
};
