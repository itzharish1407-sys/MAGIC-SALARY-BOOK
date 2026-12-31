const STYLES = {
  Present: 'bg-emerald-50 text-emerald-700 ring-emerald-200',
  Active: 'bg-emerald-50 text-emerald-700 ring-emerald-200',
  Approved: 'bg-emerald-50 text-emerald-700 ring-emerald-200',
  verified: 'bg-emerald-50 text-emerald-700 ring-emerald-200',
  Paid: 'bg-emerald-50 text-emerald-700 ring-emerald-200',
  Absent: 'bg-rose-50 text-rose-700 ring-rose-200',
  Inactive: 'bg-slate-100 text-slate-600 ring-slate-200',
  Rejected: 'bg-rose-50 text-rose-700 ring-rose-200',
  outside: 'bg-rose-50 text-rose-700 ring-rose-200',
  Late: 'bg-amber-50 text-amber-700 ring-amber-200',
  Pending: 'bg-amber-50 text-amber-700 ring-amber-200',
  'Half-Day': 'bg-amber-50 text-amber-700 ring-amber-200',
  suspicious: 'bg-amber-50 text-amber-700 ring-amber-200',
  Leave: 'bg-purple-50 text-purple-700 ring-purple-200',
  Processed: 'bg-blue-50 text-blue-700 ring-blue-200',
  Revised: 'bg-slate-100 text-slate-600 ring-slate-200',
  National: 'bg-blue-50 text-blue-700 ring-blue-200',
  Festival: 'bg-purple-50 text-purple-700 ring-purple-200',
  Company: 'bg-emerald-50 text-emerald-700 ring-emerald-200'
};

export default function StatusBadge({ status, label }) {
  const cls = STYLES[status] || 'bg-slate-100 text-slate-700 ring-slate-200';
  return (
    <span className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset ${cls}`}>
      {label || status}
    </span>
  );
}
