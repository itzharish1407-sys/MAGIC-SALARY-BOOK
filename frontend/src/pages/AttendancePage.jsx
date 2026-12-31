import { useEffect, useState, useCallback } from 'react';
import { Plus, Check, X } from 'lucide-react';
import { api } from '../services/api';
import { useAuth } from '../hooks/useAuth';
import StatusBadge from '../components/StatusBadge';
import Modal from '../components/Modal';

export default function AttendancePage() {
  const { user } = useAuth();
  const canReview = ['admin', 'manager'].includes(user?.role);
  const [records, setRecords] = useState([]);
  const [corrections, setCorrections] = useState([]);
  const [tab, setTab] = useState('logs');
  const [startDate, setStartDate] = useState('');
  const [endDate, setEndDate] = useState('');
  const [corrOpen, setCorrOpen] = useState(false);
  const [corrForm, setCorrForm] = useState({ attendance_date: new Date().toISOString().slice(0, 10), requested_check_in: '09:00', requested_check_out: '18:00', reason: '' });
  const [msg, setMsg] = useState('');

  const load = useCallback(async () => {
    const qs = new URLSearchParams();
    if (startDate) qs.set('start_date', startDate);
    if (endDate) qs.set('end_date', endDate);
    const [attData, corrData] = await Promise.all([
      api.get(`/api/attendance/history?${qs.toString()}`),
      api.get('/api/attendance/corrections'),
    ]);
    setRecords(attData);
    setCorrections(corrData);
  }, [startDate, endDate]);

  useEffect(() => { load().catch(() => {}); }, [load]);

  const submitCorr = async (e) => {
    e.preventDefault();
    await api.post('/api/attendance/corrections', corrForm);
    setCorrOpen(false);
    setMsg('Attendance correction request submitted.');
    setCorrForm({ ...corrForm, reason: '' });
    await load();
  };

  const reviewCorr = async (id, status) => {
    await api.put(`/api/attendance/corrections/${id}/review`, { status });
    setMsg(`Correction ${status.toLowerCase()}.`);
    await load();
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Attendance &amp; Corrections</h1>
          <p className="text-sm text-slate-500">Check-in/check-out logs, breaks, late arrival duration, overtime, and correction workflow.</p>
        </div>
        <button onClick={() => setCorrOpen(true)} className="btn-primary">
          <Plus className="h-4 w-4" /> Request Correction
        </button>
      </div>

      {msg && <div className="rounded-lg bg-emerald-50 border border-emerald-200 px-4 py-2 text-sm text-emerald-700">{msg}</div>}

      <div className="flex items-center justify-between flex-wrap gap-3">
        <div className="flex rounded-lg border border-slate-200 bg-white p-1 text-sm">
          <button onClick={() => setTab('logs')} className={`px-3 py-1.5 rounded-md font-medium ${tab === 'logs' ? 'bg-blue-600 text-white' : 'text-slate-600'}`}>Attendance History ({records.length})</button>
          <button onClick={() => setTab('corrections')} className={`px-3 py-1.5 rounded-md font-medium ${tab === 'corrections' ? 'bg-blue-600 text-white' : 'text-slate-600'}`}>Correction Requests ({corrections.length})</button>
        </div>

        {tab === 'logs' && (
          <div className="flex items-center gap-2">
            <input type="date" className="input w-auto" value={startDate} onChange={(e) => setStartDate(e.target.value)} />
            <span className="text-xs text-slate-400">to</span>
            <input type="date" className="input w-auto" value={endDate} onChange={(e) => setEndDate(e.target.value)} />
          </div>
        )}
      </div>

      {tab === 'logs' ? (
        <div className="card overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="bg-slate-50 border-b border-slate-200 text-xs uppercase text-slate-600">
              <tr>
                <th className="px-4 py-3">Date</th>
                <th className="px-4 py-3">Employee</th>
                <th className="px-4 py-3">Check-In</th>
                <th className="px-4 py-3">Check-Out</th>
                <th className="px-4 py-3 text-right">Work Hrs</th>
                <th className="px-4 py-3 text-right">Break (m)</th>
                <th className="px-4 py-3 text-right">Late (m)</th>
                <th className="px-4 py-3 text-right">OT (h)</th>
                <th className="px-4 py-3">GPS</th>
                <th className="px-4 py-3">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {records.map((r) => (
                <tr key={r.id} className="hover:bg-slate-50">
                  <td className="px-4 py-3 whitespace-nowrap">{r.attendance_date}</td>
                  <td className="px-4 py-3"><p className="font-medium text-slate-900">{r.employee_name}</p><p className="text-xs text-slate-500">{r.emp_code}</p></td>
                  <td className="px-4 py-3 whitespace-nowrap">{r.check_in_time || '—'}</td>
                  <td className="px-4 py-3 whitespace-nowrap">{r.check_out_time || '—'}</td>
                  <td className="px-4 py-3 text-right font-medium">{r.total_work_hours}</td>
                  <td className="px-4 py-3 text-right">{r.total_break_minutes}</td>
                  <td className="px-4 py-3 text-right text-amber-600 font-medium">{r.late_minutes > 0 ? r.late_minutes : '—'}</td>
                  <td className="px-4 py-3 text-right text-blue-600 font-medium">{r.overtime_hours > 0 ? r.overtime_hours : '—'}</td>
                  <td className="px-4 py-3"><StatusBadge status={r.check_in_gps_status || 'verified'} /></td>
                  <td className="px-4 py-3"><StatusBadge status={r.is_late ? 'Late' : r.status} label={r.is_late ? 'Late' : r.status} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <div className="card overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="bg-slate-50 border-b border-slate-200 text-xs uppercase text-slate-600">
              <tr>
                <th className="px-4 py-3">Date</th>
                <th className="px-4 py-3">Employee</th>
                <th className="px-4 py-3">Requested Time</th>
                <th className="px-4 py-3">Reason</th>
                <th className="px-4 py-3">Status</th>
                {canReview && <th className="px-4 py-3 text-right">Actions</th>}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {corrections.map((c) => (
                <tr key={c.id}>
                  <td className="px-4 py-3">{c.attendance_date}</td>
                  <td className="px-4 py-3 font-medium">{c.employee_name} ({c.emp_code})</td>
                  <td className="px-4 py-3">{c.requested_check_in || '—'} to {c.requested_check_out || '—'}</td>
                  <td className="px-4 py-3 text-slate-600">{c.reason}</td>
                  <td className="px-4 py-3"><StatusBadge status={c.status} /></td>
                  {canReview && (
                    <td className="px-4 py-3 text-right">
                      {c.status === 'Pending' && (
                        <div className="flex justify-end gap-1">
                          <button onClick={() => reviewCorr(c.id, 'Approved')} className="p-1.5 rounded bg-emerald-50 text-emerald-700 hover:bg-emerald-100"><Check className="h-4 w-4" /></button>
                          <button onClick={() => reviewCorr(c.id, 'Rejected')} className="p-1.5 rounded bg-rose-50 text-rose-700 hover:bg-rose-100"><X className="h-4 w-4" /></button>
                        </div>
                      )}
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <Modal open={corrOpen} title="Submit Attendance Correction Request" onClose={() => setCorrOpen(false)}>
        <form onSubmit={submitCorr} className="space-y-4">
          <div><label className="label">Date</label><input type="date" className="input" required value={corrForm.attendance_date} onChange={(e) => setCorrForm({ ...corrForm, attendance_date: e.target.value })} /></div>
          <div className="grid grid-cols-2 gap-3">
            <div><label className="label">Check-In (HH:MM)</label><input type="time" className="input" value={corrForm.requested_check_in} onChange={(e) => setCorrForm({ ...corrForm, requested_check_in: e.target.value })} /></div>
            <div><label className="label">Check-Out (HH:MM)</label><input type="time" className="input" value={corrForm.requested_check_out} onChange={(e) => setCorrForm({ ...corrForm, requested_check_out: e.target.value })} /></div>
          </div>
          <div><label className="label">Reason *</label><textarea className="input" rows={3} required value={corrForm.reason} onChange={(e) => setCorrForm({ ...corrForm, reason: e.target.value })} /></div>
          <div className="flex justify-end gap-2"><button type="button" onClick={() => setCorrOpen(false)} className="btn-secondary">Cancel</button><button type="submit" className="btn-primary">Submit Request</button></div>
        </form>
      </Modal>
    </div>
  );
}
