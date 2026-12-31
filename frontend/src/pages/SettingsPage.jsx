import { useEffect, useState, useCallback } from 'react';
import { MapPin, Save, Plus, Database } from 'lucide-react';
import { api } from '../services/api';
import Modal from '../components/Modal';

export default function SettingsPage() {
  const [branches, setBranches] = useState([]);
  const [editing, setEditing] = useState({});
  const [branchModal, setBranchModal] = useState(false);
  const [newBranch, setNewBranch] = useState({
    name: '', code: '', city: '', state: '', address: '', office_name: '',
    latitude: 13.6288, longitude: 79.4192, radius_meters: 100,
    work_start_time: '09:00', work_end_time: '18:00', grace_period_minutes: 10, weekly_off_days: 'Sunday'
  });
  const [msg, setMsg] = useState('');

  const load = useCallback(async () => {
    const data = await api.get('/api/admin/lookups');
    setBranches(data.branches || []);
    const map = {};
    (data.branches || []).forEach((b) => { if (b.office) map[b.office.id] = { ...b.office }; });
    setEditing(map);
  }, []);

  useEffect(() => { load().catch(() => {}); }, [load]);

  const saveOffice = async (officeId) => {
    const o = editing[officeId];
    await api.put(`/api/admin/office-locations/${officeId}`, {
      office_name: o.office_name,
      address: o.address,
      latitude: Number(o.latitude),
      longitude: Number(o.longitude),
      radius_meters: Number(o.radius_meters),
      work_start_time: o.work_start_time,
      work_end_time: o.work_end_time,
      grace_period_minutes: Number(o.grace_period_minutes),
      weekly_off_days: o.weekly_off_days,
    });
    setMsg(`Saved GPS & timing settings for ${o.office_name}.`);
    await load();
  };

  const createBranch = async (e) => {
    e.preventDefault();
    await api.post('/api/admin/branches', {
      ...newBranch,
      latitude: Number(newBranch.latitude),
      longitude: Number(newBranch.longitude),
      radius_meters: Number(newBranch.radius_meters),
      grace_period_minutes: Number(newBranch.grace_period_minutes),
    });
    setBranchModal(false);
    setMsg('New branch and GPS geofence added.');
    await load();
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Branches &amp; GPS Office Settings</h1>
          <p className="text-sm text-slate-500">Configure geofence coordinates, radius (default 100m), shifts, grace period, and backups.</p>
        </div>
        <div className="flex gap-2">
          <button onClick={() => api.download('/api/admin/backup', 'magic_salary_book_backup.db')} className="btn-secondary">
            <Database className="h-4 w-4" /> Backup DB
          </button>
          <button onClick={() => setBranchModal(true)} className="btn-primary">
            <Plus className="h-4 w-4" /> Add Branch
          </button>
        </div>
      </div>

      {msg && <div className="rounded-lg bg-emerald-50 border border-emerald-200 px-4 py-2 text-sm text-emerald-700">{msg}</div>}

      <div className="grid gap-5">
        {branches.map((b) => {
          const o = editing[b.office?.id];
          if (!o) return null;
          const upd = (k, v) => setEditing((prev) => ({ ...prev, [o.id]: { ...prev[o.id], [k]: v } }));
          return (
            <div key={b.id} className="card p-5 space-y-4">
              <div className="flex items-center justify-between border-b border-slate-100 pb-3">
                <div className="flex items-center gap-2">
                  <MapPin className="h-5 w-5 text-blue-600" />
                  <div>
                    <h3 className="font-semibold text-slate-900">{b.name} ({b.code})</h3>
                    <p className="text-xs text-slate-500">{b.city}, {b.state}</p>
                  </div>
                </div>
                <button onClick={() => saveOffice(o.id)} className="btn-primary text-xs">
                  <Save className="h-3.5 w-3.5" /> Save Settings
                </button>
              </div>
              <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-3">
                <div className="sm:col-span-2"><label className="label">Office Name</label><input className="input" value={o.office_name} onChange={(e) => upd('office_name', e.target.value)} /></div>
                <div className="sm:col-span-2"><label className="label">Office Address</label><input className="input" value={o.address || ''} onChange={(e) => upd('address', e.target.value)} /></div>
                <div><label className="label">Latitude</label><input type="number" step="any" className="input" value={o.latitude} onChange={(e) => upd('latitude', e.target.value)} /></div>
                <div><label className="label">Longitude</label><input type="number" step="any" className="input" value={o.longitude} onChange={(e) => upd('longitude', e.target.value)} /></div>
                <div><label className="label">Allowed Radius (m)</label><input type="number" className="input" value={o.radius_meters} onChange={(e) => upd('radius_meters', e.target.value)} /></div>
                <div><label className="label">Grace Period (min)</label><input type="number" className="input" value={o.grace_period_minutes} onChange={(e) => upd('grace_period_minutes', e.target.value)} /></div>
                <div><label className="label">Work Start Time</label><input type="time" className="input" value={o.work_start_time} onChange={(e) => upd('work_start_time', e.target.value)} /></div>
                <div><label className="label">Work End Time</label><input type="time" className="input" value={o.work_end_time} onChange={(e) => upd('work_end_time', e.target.value)} /></div>
                <div className="sm:col-span-2"><label className="label">Weekly Off Days</label><input className="input" value={o.weekly_off_days} onChange={(e) => upd('weekly_off_days', e.target.value)} /></div>
              </div>
            </div>
          );
        })}
      </div>

      <Modal open={branchModal} title="Add New Branch & GPS Location" onClose={() => setBranchModal(false)} maxWidth="max-w-xl">
        <form onSubmit={createBranch} className="grid sm:grid-cols-2 gap-3">
          <div><label className="label">Branch Name</label><input className="input" required value={newBranch.name} onChange={(e) => setNewBranch({ ...newBranch, name: e.target.value })} /></div>
          <div><label className="label">Branch Code</label><input className="input" required value={newBranch.code} onChange={(e) => setNewBranch({ ...newBranch, code: e.target.value })} /></div>
          <div className="sm:col-span-2"><label className="label">Office Name</label><input className="input" required value={newBranch.office_name} onChange={(e) => setNewBranch({ ...newBranch, office_name: e.target.value })} /></div>
          <div><label className="label">Latitude</label><input type="number" step="any" className="input" required value={newBranch.latitude} onChange={(e) => setNewBranch({ ...newBranch, latitude: e.target.value })} /></div>
          <div><label className="label">Longitude</label><input type="number" step="any" className="input" required value={newBranch.longitude} onChange={(e) => setNewBranch({ ...newBranch, longitude: e.target.value })} /></div>
          <div><label className="label">Radius (meters)</label><input type="number" className="input" required value={newBranch.radius_meters} onChange={(e) => setNewBranch({ ...newBranch, radius_meters: e.target.value })} /></div>
          <div><label className="label">Grace Period (min)</label><input type="number" className="input" required value={newBranch.grace_period_minutes} onChange={(e) => setNewBranch({ ...newBranch, grace_period_minutes: e.target.value })} /></div>
          <div className="sm:col-span-2 flex justify-end gap-2 pt-2"><button type="button" onClick={() => setBranchModal(false)} className="btn-secondary">Cancel</button><button type="submit" className="btn-primary">Create Branch</button></div>
        </form>
      </Modal>
    </div>
  );
}
