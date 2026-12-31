import { useEffect, useState, useCallback } from 'react';
import { Plus, Check, X } from 'lucide-react';
import { api } from '../services/api';
import { useAuth } from '../hooks/useAuth';
import StatusBadge from '../components/StatusBadge';
import Modal from '../components/Modal';

export default function LeavesPage() {
  const { user } = useAuth();
  const canReview = ['admin', 'manager'].includes(user?.role);
  const [types, setTypes] = useState([]);
  const [balances, setBalances] = useState([]);
  const [requests, setRequests] = useState([]);
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({ leave_type_id: '', start_date: '', end_date: '', reason: '' });
  const [msg, setMsg] = useState('');
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    const [t, b, r] = await Promise.all([
      api.get('/api/leaves/types'),
      api.get('/api/leaves/balances'),
      api.get('/api/leaves/requests'),
    ]);
    setTypes(t);
    setBalances(b);
    setRequests(r);
    if (t.length && !form.leave_type_id) setForm((f) => ({ ...f, leave_type_id: t[0].id }));
  }, []);

  useEffect(() => { load().catch(() => {}); }, [load]);

  const submit = async (e) => {
    e.preventDefault();
    setError('');
    try {
      const res = await api.post('/api/leaves/requests', { ...form, leave_type_id: Number(form.leave_type_id) });
      setMsg(res.message);
      setOpen(false);
      setForm({ ...form, start_date: '', end_date: '', reason: '' });
      await load();
    } catch (err) {
      setError(err.message);
    }
  };

  const review = async (id, status) => {
    try {
      await api.put(`/api/leaves/requests/${id}/review`, { status });
      setMsg(`Leave request ${status.toLowerCase()}.`);
      await load();
    } catch (err) {
      setError(err.message);
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Leave Management</h1>
          <p className="text-sm text-slate-500">Casual, Sick, Earned, and Unpaid leave balances with manager approval workflow.</p>
        </div>
        <button onClick={() => setOpen(true)} className="btn-primary">
          <Plus className="h-4 w-4" /> Apply for Leave
        </button>
      </div>

      {msg && <div className="rounded-lg bg-emerald-50 border border-emerald-200 px-4 py-2 text-sm text-emerald-700">{msg}</div>}
      {error && <div className="rounded-lg bg-rose-50 border border-rose-200 px-4 py-2 text-sm text-rose-700">{error}</div>}

      {/* Leave Balances */}
      <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {balances.map((b) => (
          <div key={b.code} className="card p-4">
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold uppercase text-purple-700 bg-purple-50 px-2 py-0.5 rounded">{b.code}</span>
              <span className="text-xs text-slate-400">{b.is_paid ? 'Paid' : 'Unpaid'}</span>
            </div>
            <p className="mt-2 text-sm font-semibold text-slate-900">{b.name}</p>
            <p className="mt-1 text-2xl font-bold text-slate-900">{b.remaining_days} <span className="text-xs font-normal text-slate-500">/ {b.allocated_days} left</span></p>
          </div>
        ))}
      </div>

      {/* Requests Table */}
      <div className="card overflow-x-auto">
        <table className="w-full text-sm text-left">
          <thead className="bg-slate-50 border-b border-slate-200 text-xs uppercase text-slate-600">
            <tr>
              <th className="px-4 py-3">Employee</th>
              <th className="px-4 py-3">Type</th>
              <th className="px-4 py-3">Dates</th>
              <th className="px-4 py-3 text-right">Days</th>
              <th className="px-4 py-3">Reason</th>
              <th className="px-4 py-3">Status</th>
              {canReview && <th className="px-4 py-3 text-right">Actions</th>}
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {requests.map((r) => (
              <tr key={r.id} className="hover:bg-slate-50">
                <td className="px-4 py-3"><p className="font-medium text-slate-900">{r.employee_name}</p><p className="text-xs text-slate-500">{r.department_name}</p></td>
                <td className="px-4 py-3"><StatusBadge status="Leave" label={r.leave_type_code} /></td>
                <td className="px-4 py-3 whitespace-nowrap">{r.start_date} → {r.end_date}</td>
                <td className="px-4 py-3 text-right font-medium">{r.num_days}</td>
                <td className="px-4 py-3 text-slate-600 max-w-xs truncate">{r.reason}</td>
                <td className="px-4 py-3"><StatusBadge status={r.status} /></td>
                {canReview && (
                  <td className="px-4 py-3 text-right">
                    {r.status === 'Pending' && (
                      <div className="flex justify-end gap-1.5">
                        <button onClick={() => review(r.id, 'Approved')} className="p-1.5 rounded-lg bg-emerald-50 text-emerald-700 hover:bg-emerald-100" title="Approve"><Check className="h-4 w-4" /></button>
                        <button onClick={() => review(r.id, 'Rejected')} className="p-1.5 rounded-lg bg-rose-50 text-rose-700 hover:bg-rose-100" title="Reject"><X className="h-4 w-4" /></button>
                      </div>
                    )}
                  </td>
                )}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <Modal open={open} title="Apply for Leave" onClose={() => setOpen(false)}>
        <form onSubmit={submit} className="space-y-4">
          <div>
            <label className="label">Leave Category</label>
            <select className="input" value={form.leave_type_id} onChange={(e) => setForm({ ...form, leave_type_id: e.target.value })}>
              {types.map((t) => <option key={t.id} value={t.id}>{t.name} ({t.code})</option>)}
            </select>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div><label className="label">Start Date</label><input type="date" className="input" required value={form.start_date} onChange={(e) => setForm({ ...form, start_date: e.target.value })} /></div>
            <div><label className="label">End Date</label><input type="date" className="input" required value={form.end_date} onChange={(e) => setForm({ ...form, end_date: e.target.value })} /></div>
          </div>
          <div><label className="label">Reason</label><textarea className="input" rows={3} required value={form.reason} onChange={(e) => setForm({ ...form, reason: e.target.value })} /></div>
          <div className="flex justify-end gap-2"><button type="button" onClick={() => setOpen(false)} className="btn-secondary">Cancel</button><button type="submit" className="btn-primary">Submit Leave</button></div>
        </form>
      </Modal>
    </div>
  );
}
