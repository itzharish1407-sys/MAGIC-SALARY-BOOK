import { useEffect, useState, useCallback } from 'react';
import { Plus, Search, Eye, Pencil, UserX } from 'lucide-react';
import { api } from '../services/api';
import { useAuth } from '../hooks/useAuth';
import Modal from '../components/Modal';
import StatusBadge from '../components/StatusBadge';

const EMPTY_FORM = {
  full_name: '', phone: '', email: '', department_id: '', designation_id: '',
  branch_id: '', joining_date: new Date().toISOString().slice(0, 10),
  monthly_salary: '', status: 'Active', role: 'employee', address: '', emergency_contact: ''
};

export default function EmployeesPage() {
  const { user } = useAuth();
  const isAdmin = user?.role === 'admin';
  const [employees, setEmployees] = useState([]);
  const [lookups, setLookups] = useState({ branches: [], departments: [], designations: [] });
  const [search, setSearch] = useState('');
  const [deptFilter, setDeptFilter] = useState('');
  const [desigFilter, setDesigFilter] = useState('');
  const [modalOpen, setModalOpen] = useState(false);
  const [editId, setEditId] = useState(null);
  const [form, setForm] = useState(EMPTY_FORM);
  const [profile, setProfile] = useState(null);
  const [msg, setMsg] = useState('');
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    const qs = new URLSearchParams();
    if (search) qs.set('search', search);
    if (deptFilter) qs.set('department_id', deptFilter);
    if (desigFilter) qs.set('designation_id', desigFilter);
    const data = await api.get(`/api/employees?${qs.toString()}`);
    setEmployees(data);
  }, [search, deptFilter, desigFilter]);

  useEffect(() => {
    api.get('/api/admin/lookups').then(setLookups).catch(() => {});
  }, []);

  useEffect(() => {
    load().catch((e) => setError(e.message));
  }, [load]);

  const handleSave = async (e) => {
    e.preventDefault();
    setError('');
    try {
      const payload = {
        ...form,
        department_id: form.department_id ? Number(form.department_id) : null,
        designation_id: form.designation_id ? Number(form.designation_id) : null,
        branch_id: form.branch_id ? Number(form.branch_id) : null,
        monthly_salary: Number(form.monthly_salary || 0)
      };
      if (editId) {
        await api.put(`/api/employees/${editId}`, payload);
        setMsg('Employee updated successfully.');
      } else {
        await api.post('/api/employees', payload);
        setMsg('Employee added with auto-generated ID and login account.');
      }
      setModalOpen(false);
      setEditId(null);
      setForm(EMPTY_FORM);
      await load();
    } catch (err) {
      setError(err.message);
    }
  };

  const openEdit = (emp) => {
    setEditId(emp.id);
    setForm({
      full_name: emp.full_name, phone: emp.phone, email: emp.email,
      department_id: emp.department_id || '', designation_id: emp.designation_id || '',
      branch_id: emp.branch_id || '', joining_date: emp.joining_date,
      monthly_salary: emp.monthly_salary, status: emp.status, role: emp.role || 'employee',
      address: emp.address || '', emergency_contact: emp.emergency_contact || ''
    });
    setModalOpen(true);
  };

  const handleDeactivate = async (emp) => {
    if (!window.confirm(`Deactivate ${emp.full_name} (${emp.emp_code})?`)) return;
    await api.del(`/api/employees/${emp.id}`);
    setMsg(`Deactivated ${emp.emp_code}.`);
    await load();
  };

  const openProfile = async (empId) => {
    const data = await api.get(`/api/employees/${empId}`);
    setProfile(data);
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Employee Master</h1>
          <p className="text-sm text-slate-500">Manage staff profiles, branches, salaries, and employment status.</p>
        </div>
        {isAdmin && (
          <button onClick={() => { setEditId(null); setForm(EMPTY_FORM); setModalOpen(true); }} className="btn-primary">
            <Plus className="h-4 w-4" /> Add Employee
          </button>
        )}
      </div>

      {msg && <div className="rounded-lg bg-emerald-50 border border-emerald-200 px-4 py-2 text-sm text-emerald-700">{msg}</div>}
      {error && <div className="rounded-lg bg-rose-50 border border-rose-200 px-4 py-2 text-sm text-rose-700">{error}</div>}

      {/* Filters */}
      <div className="card p-4 grid sm:grid-cols-4 gap-3">
        <div className="sm:col-span-2 relative">
          <Search className="h-4 w-4 text-slate-400 absolute left-3 top-2.5" />
          <input className="input pl-9" placeholder="Search name, EMP ID, email, or phone..." value={search} onChange={(e) => setSearch(e.target.value)} />
        </div>
        <select className="input" value={deptFilter} onChange={(e) => setDeptFilter(e.target.value)}>
          <option value="">All Departments</option>
          {lookups.departments.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
        </select>
        <select className="input" value={desigFilter} onChange={(e) => setDesigFilter(e.target.value)}>
          <option value="">All Designations</option>
          {lookups.designations.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
        </select>
      </div>

      {/* Table */}
      <div className="card overflow-x-auto">
        <table className="w-full text-sm text-left">
          <thead className="bg-slate-50 border-b border-slate-200 text-xs uppercase text-slate-600">
            <tr>
              <th className="px-4 py-3">Emp ID</th>
              <th className="px-4 py-3">Employee</th>
              <th className="px-4 py-3">Department</th>
              <th className="px-4 py-3">Branch</th>
              <th className="px-4 py-3 text-right">Monthly Salary</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {employees.map((emp) => (
              <tr key={emp.id} className="hover:bg-slate-50">
                <td className="px-4 py-3 font-mono text-xs font-semibold text-blue-600">{emp.emp_code}</td>
                <td className="px-4 py-3">
                  <p className="font-medium text-slate-900">{emp.full_name}</p>
                  <p className="text-xs text-slate-500">{emp.designation_name} • {emp.email}</p>
                </td>
                <td className="px-4 py-3 text-slate-700">{emp.department_name}</td>
                <td className="px-4 py-3 text-slate-700">{emp.branch_name}</td>
                <td className="px-4 py-3 text-right font-medium tabular-nums">₹{Number(emp.monthly_salary).toLocaleString('en-IN')}</td>
                <td className="px-4 py-3"><StatusBadge status={emp.status} /></td>
                <td className="px-4 py-3">
                  <div className="flex items-center justify-end gap-1.5">
                    <button onClick={() => openProfile(emp.id)} className="p-1.5 rounded-lg hover:bg-slate-100 text-slate-600" title="View Profile">
                      <Eye className="h-4 w-4" />
                    </button>
                    {isAdmin && (
                      <>
                        <button onClick={() => openEdit(emp)} className="p-1.5 rounded-lg hover:bg-blue-50 text-blue-600" title="Edit">
                          <Pencil className="h-4 w-4" />
                        </button>
                        {emp.status === 'Active' && (
                          <button onClick={() => handleDeactivate(emp)} className="p-1.5 rounded-lg hover:bg-rose-50 text-rose-600" title="Deactivate">
                            <UserX className="h-4 w-4" />
                          </button>
                        )}
                      </>
                    )}
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Add/Edit Modal */}
      <Modal open={modalOpen} title={editId ? 'Edit Employee' : 'Add New Employee'} onClose={() => setModalOpen(false)} maxWidth="max-w-2xl">
        <form onSubmit={handleSave} className="grid sm:grid-cols-2 gap-4">
          <div><label className="label">Full Name *</label><input className="input" required value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} /></div>
          <div><label className="label">Phone Number *</label><input className="input" required value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} /></div>
          <div><label className="label">Work Email *</label><input type="email" className="input" required value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} /></div>
          <div><label className="label">Joining Date *</label><input type="date" className="input" required value={form.joining_date} onChange={(e) => setForm({ ...form, joining_date: e.target.value })} /></div>
          <div>
            <label className="label">Department</label>
            <select className="input" value={form.department_id} onChange={(e) => setForm({ ...form, department_id: e.target.value })}>
              <option value="">Select...</option>
              {lookups.departments.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
            </select>
          </div>
          <div>
            <label className="label">Designation</label>
            <select className="input" value={form.designation_id} onChange={(e) => setForm({ ...form, designation_id: e.target.value })}>
              <option value="">Select...</option>
              {lookups.designations.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
            </select>
          </div>
          <div>
            <label className="label">Assigned Branch</label>
            <select className="input" value={form.branch_id} onChange={(e) => setForm({ ...form, branch_id: e.target.value })}>
              <option value="">Select...</option>
              {lookups.branches.map((b) => <option key={b.id} value={b.id}>{b.name}</option>)}
            </select>
          </div>
          <div><label className="label">Monthly Salary (INR) *</label><input type="number" className="input" required value={form.monthly_salary} onChange={(e) => setForm({ ...form, monthly_salary: e.target.value })} /></div>
          <div>
            <label className="label">Status</label>
            <select className="input" value={form.status} onChange={(e) => setForm({ ...form, status: e.target.value })}>
              <option value="Active">Active</option>
              <option value="Inactive">Inactive</option>
            </select>
          </div>
          {!editId && (
            <div>
              <label className="label">System Role</label>
              <select className="input" value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value })}>
                <option value="employee">Employee</option>
                <option value="manager">Manager</option>
                <option value="admin">Admin</option>
              </select>
            </div>
          )}
          <div className="sm:col-span-2 flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setModalOpen(false)} className="btn-secondary">Cancel</button>
            <button type="submit" className="btn-primary">{editId ? 'Save Changes' : 'Create Employee'}</button>
          </div>
        </form>
      </Modal>

      {/* Complete Profile Modal */}
      <Modal open={Boolean(profile)} title={profile ? `${profile.full_name} (${profile.emp_code})` : ''} onClose={() => setProfile(null)} maxWidth="max-w-3xl">
        {profile && (
          <div className="space-y-5 text-sm">
            <div className="grid sm:grid-cols-3 gap-3 bg-slate-50 rounded-xl p-4">
              <div><p className="text-xs text-slate-500">Department</p><p className="font-semibold">{profile.department_name}</p></div>
              <div><p className="text-xs text-slate-500">Designation</p><p className="font-semibold">{profile.designation_name}</p></div>
              <div><p className="text-xs text-slate-500">Branch</p><p className="font-semibold">{profile.branch_name}</p></div>
              <div><p className="text-xs text-slate-500">Phone</p><p className="font-semibold">{profile.phone}</p></div>
              <div><p className="text-xs text-slate-500">Joining Date</p><p className="font-semibold">{profile.joining_date}</p></div>
              <div><p className="text-xs text-slate-500">Monthly Salary</p><p className="font-semibold text-blue-600">₹{Number(profile.monthly_salary).toLocaleString('en-IN')}</p></div>
            </div>

            <div>
              <h4 className="font-semibold text-slate-900 mb-2">Recent Attendance History</h4>
              <div className="max-h-48 overflow-y-auto border border-slate-200 rounded-lg">
                <table className="w-full text-xs">
                  <thead className="bg-slate-50"><tr><th className="p-2 text-left">Date</th><th className="p-2 text-left">Status</th><th className="p-2 text-right">Work Hrs</th><th className="p-2 text-right">Late (m)</th></tr></thead>
                  <tbody className="divide-y divide-slate-100">
                    {profile.attendance_history.map((a) => (
                      <tr key={a.id}><td className="p-2">{a.date}</td><td className="p-2"><StatusBadge status={a.is_late ? 'Late' : a.status} /></td><td className="p-2 text-right">{a.work_hours}</td><td className="p-2 text-right">{a.late_minutes}</td></tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            <div>
              <h4 className="font-semibold text-slate-900 mb-2">Salary History</h4>
              <div className="border border-slate-200 rounded-lg overflow-hidden">
                <table className="w-full text-xs">
                  <thead className="bg-slate-50"><tr><th className="p-2 text-left">Period</th><th className="p-2 text-right">Gross</th><th className="p-2 text-right">Deductions</th><th className="p-2 text-right">Net Salary</th><th className="p-2">Status</th></tr></thead>
                  <tbody className="divide-y divide-slate-100">
                    {profile.salary_history.map((s) => (
                      <tr key={s.id}><td className="p-2">{s.month}/{s.year}</td><td className="p-2 text-right">₹{s.gross_salary.toLocaleString('en-IN')}</td><td className="p-2 text-right">₹{s.total_deductions.toLocaleString('en-IN')}</td><td className="p-2 text-right font-semibold">₹{s.net_salary.toLocaleString('en-IN')}</td><td className="p-2 text-center"><StatusBadge status={s.status} /></td></tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
