import { useEffect, useState, useCallback } from 'react';
import { Play, Download, CheckCircle, FileSpreadsheet } from 'lucide-react';
import { api } from '../services/api';
import { useAuth } from '../hooks/useAuth';
import StatusBadge from '../components/StatusBadge';
import Modal from '../components/Modal';

export default function PayrollPage() {
  const { user } = useAuth();
  const isAdmin = user?.role === 'admin';
  const now = new Date();
  const [rows, setRows] = useState([]);
  const [month, setMonth] = useState('');
  const [year, setYear] = useState('');
  const [runOpen, setRunOpen] = useState(false);
  const [runForm, setRunForm] = useState({ month: now.getMonth() + 1, year: now.getFullYear(), allow_revision: false, revision_reason: '' });
  const [msg, setMsg] = useState('');
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    const qs = new URLSearchParams();
    if (month) qs.set('month', month);
    if (year) qs.set('year', year);
    setRows(await api.get(`/api/payroll?${qs.toString()}`));
  }, [month, year]);

  useEffect(() => { load().catch(() => {}); }, [load]);

  const handleRun = async (e) => {
    e.preventDefault();
    setError('');
    try {
      const res = await api.post('/api/payroll/process', {
        month: Number(runForm.month),
        year: Number(runForm.year),
        allow_revision: runForm.allow_revision,
        revision_reason: runForm.revision_reason || undefined,
      });
      setMsg(res.message);
      setRunOpen(false);
      await load();
    } catch (err) {
      setError(err.message);
    }
  };

  const approve = async (id) => {
    await api.put(`/api/payroll/${id}/approve`, {});
    setMsg('Payroll record approved.');
    await load();
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Payroll &amp; Salary Slips</h1>
          <p className="text-sm text-slate-500">Net Salary = Basic + Allowances + Overtime − Deductions − Unpaid Leave Deduction.</p>
        </div>
        <div className="flex items-center gap-2">
          {isAdmin && rows.length > 0 && (
            <button
              onClick={() => api.download(`/api/payroll/export/excel?month=${rows[0].month}&year=${rows[0].year}`, `Payroll_${rows[0].year}_${rows[0].month}.xlsx`)}
              className="btn-secondary"
            >
              <FileSpreadsheet className="h-4 w-4" /> Export Excel
            </button>
          )}
          {isAdmin && (
            <button onClick={() => setRunOpen(true)} className="btn-primary">
              <Play className="h-4 w-4" /> Process Payroll
            </button>
          )}
        </div>
      </div>

      {msg && <div className="rounded-lg bg-emerald-50 border border-emerald-200 px-4 py-2 text-sm text-emerald-700">{msg}</div>}
      {error && <div className="rounded-lg bg-rose-50 border border-rose-200 px-4 py-2 text-sm text-rose-700">{error}</div>}

      <div className="card p-4 flex flex-wrap gap-3">
        <select className="input w-auto" value={month} onChange={(e) => setMonth(e.target.value)}>
          <option value="">All Months</option>
          {Array.from({ length: 12 }, (_, i) => i + 1).map((m) => (
            <option key={m} value={m}>{new Date(2025, m - 1, 1).toLocaleString('en-IN', { month: 'long' })}</option>
          ))}
        </select>
        <input type="number" className="input w-28" placeholder="Year" value={year} onChange={(e) => setYear(e.target.value)} />
      </div>

      <div className="card overflow-x-auto">
        <table className="w-full text-sm text-left">
          <thead className="bg-slate-50 border-b border-slate-200 text-xs uppercase text-slate-600">
            <tr>
              <th className="px-4 py-3">Period</th>
              <th className="px-4 py-3">Employee</th>
              <th className="px-4 py-3 text-right">Present / Work</th>
              <th className="px-4 py-3 text-right">Gross (₹)</th>
              <th className="px-4 py-3 text-right">Deductions (₹)</th>
              <th className="px-4 py-3 text-right">Net Salary (₹)</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {rows.map((p) => (
              <tr key={p.id} className="hover:bg-slate-50">
                <td className="px-4 py-3 whitespace-nowrap">{p.month_name} {p.year} <span className="text-[11px] text-slate-400">R{p.revision}</span></td>
                <td className="px-4 py-3"><p className="font-medium text-slate-900">{p.employee_name}</p><p className="text-xs text-slate-500">{p.emp_code} • {p.department_name}</p></td>
                <td className="px-4 py-3 text-right tabular-nums">{p.present_days} / {p.total_working_days}</td>
                <td className="px-4 py-3 text-right tabular-nums">{Number(p.gross_salary).toLocaleString('en-IN')}</td>
                <td className="px-4 py-3 text-right tabular-nums text-rose-600">{Number(p.total_deductions).toLocaleString('en-IN')}</td>
                <td className="px-4 py-3 text-right font-bold text-slate-900 tabular-nums">₹{Number(p.net_salary).toLocaleString('en-IN')}</td>
                <td className="px-4 py-3"><StatusBadge status={p.status} /></td>
                <td className="px-4 py-3">
                  <div className="flex justify-end gap-1.5">
                    <button
                      onClick={() => api.download(`/api/payroll/${p.id}/slip-pdf`, `Salary_Slip_${p.emp_code}_${p.year}_${p.month}.pdf`)}
                      className="btn-secondary text-xs py-1 px-2"
                    >
                      <Download className="h-3.5 w-3.5" /> PDF
                    </button>
                    {isAdmin && p.status !== 'Approved' && (
                      <button onClick={() => approve(p.id)} className="p-1.5 rounded-lg bg-emerald-50 text-emerald-700 hover:bg-emerald-100" title="Approve Payroll">
                        <CheckCircle className="h-4 w-4" />
                      </button>
                    )}
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <Modal open={runOpen} title="Process Monthly Payroll" onClose={() => setRunOpen(false)}>
        <form onSubmit={handleRun} className="space-y-4">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="label">Month</label>
              <select className="input" value={runForm.month} onChange={(e) => setRunForm({ ...runForm, month: e.target.value })}>
                {Array.from({ length: 12 }, (_, i) => i + 1).map((m) => (
                  <option key={m} value={m}>{new Date(2025, m - 1, 1).toLocaleString('en-IN', { month: 'long' })}</option>
                ))}
              </select>
            </div>
            <div><label className="label">Year</label><input type="number" className="input" value={runForm.year} onChange={(e) => setRunForm({ ...runForm, year: e.target.value })} /></div>
          </div>
          <label className="flex items-center gap-2 text-sm text-slate-700">
            <input type="checkbox" checked={runForm.allow_revision} onChange={(e) => setRunForm({ ...runForm, allow_revision: e.target.checked })} />
            Create explicit revision if this period was already processed
          </label>
          {runForm.allow_revision && (
            <div><label className="label">Revision Reason *</label><input className="input" required placeholder="e.g., Overtime correction after review" value={runForm.revision_reason} onChange={(e) => setRunForm({ ...runForm, revision_reason: e.target.value })} /></div>
          )}
          <div className="flex justify-end gap-2"><button type="button" onClick={() => setRunOpen(false)} className="btn-secondary">Cancel</button><button type="submit" className="btn-primary">Run Payroll</button></div>
        </form>
      </Modal>
    </div>
  );
}
