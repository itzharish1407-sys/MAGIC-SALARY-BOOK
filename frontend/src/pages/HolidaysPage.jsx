import { useEffect, useState, useCallback } from 'react';
import { Plus, Trash2 } from 'lucide-react';
import { api } from '../services/api';
import { useAuth } from '../hooks/useAuth';
import StatusBadge from '../components/StatusBadge';
import Modal from '../components/Modal';

export default function HolidaysPage() {
  const { user } = useAuth();
  const isAdmin = user?.role === 'admin';
  const [holidays, setHolidays] = useState([]);
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({ name: '', holiday_date: '', category: 'Festival', description: '' });

  const load = useCallback(async () => {
    setHolidays(await api.get('/api/holidays'));
  }, []);

  useEffect(() => { load().catch(() => {}); }, [load]);

  const handleCreate = async (e) => {
    e.preventDefault();
    await api.post('/api/holidays', form);
    setOpen(false);
    setForm({ name: '', holiday_date: '', category: 'Festival', description: '' });
    await load();
  };

  const handleDelete = async (id) => {
    if (!window.confirm('Delete this holiday?')) return;
    await api.del(`/api/holidays/${id}`);
    await load();
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Holiday Calendar</h1>
          <p className="text-sm text-slate-500">National, Festival, Company holidays &amp; weekly offs (excluded from absences).</p>
        </div>
        {isAdmin && (
          <button onClick={() => setOpen(true)} className="btn-primary">
            <Plus className="h-4 w-4" /> Add Holiday
          </button>
        )}
      </div>

      <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
        {holidays.map((h) => (
          <div key={h.id} className="card p-4 flex flex-col justify-between gap-2">
            <div className="flex items-start justify-between gap-2">
              <div>
                <p className="text-xs font-semibold text-blue-600">{h.holiday_date} • {h.day_name}</p>
                <h3 className="text-base font-semibold text-slate-900 mt-0.5">{h.name}</h3>
              </div>
              <StatusBadge status={h.category} />
            </div>
            {h.description && <p className="text-xs text-slate-500">{h.description}</p>}
            {isAdmin && (
              <button onClick={() => handleDelete(h.id)} className="self-end text-xs text-rose-600 hover:underline flex items-center gap-1 mt-1">
                <Trash2 className="h-3.5 w-3.5" /> Remove
              </button>
            )}
          </div>
        ))}
      </div>

      <Modal open={open} title="Add Holiday" onClose={() => setOpen(false)}>
        <form onSubmit={handleCreate} className="space-y-4">
          <div><label className="label">Holiday Name</label><input className="input" required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} /></div>
          <div><label className="label">Date</label><input type="date" className="input" required value={form.holiday_date} onChange={(e) => setForm({ ...form, holiday_date: e.target.value })} /></div>
          <div>
            <label className="label">Category</label>
            <select className="input" value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })}>
              <option value="National">National</option>
              <option value="Festival">Festival</option>
              <option value="Company">Company</option>
              <option value="Weekly Off">Weekly Off</option>
            </select>
          </div>
          <div><label className="label">Description</label><input className="input" value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} /></div>
          <div className="flex justify-end gap-2"><button type="button" onClick={() => setOpen(false)} className="btn-secondary">Cancel</button><button type="submit" className="btn-primary">Save Holiday</button></div>
        </form>
      </Modal>
    </div>
  );
}
