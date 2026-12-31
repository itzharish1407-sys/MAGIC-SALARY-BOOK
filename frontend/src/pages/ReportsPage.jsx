import { useEffect, useState, useCallback } from 'react';
import { FileDown, FileSpreadsheet, FileText } from 'lucide-react';
import { api } from '../services/api';

const REPORT_TYPES = [
  { key: 'daily_attendance', label: 'Daily Attendance Report' },
  { key: 'monthly_attendance', label: 'Monthly Attendance Report' },
  { key: 'employee_history', label: 'Employee Attendance History' },
  { key: 'late_login', label: 'Late Login Report' },
  { key: 'leave', label: 'Leave Report' },
  { key: 'holiday_calendar', label: 'Holiday Calendar' },
  { key: 'monthly_payroll', label: 'Monthly Payroll Report' },
  { key: 'employee_salary', label: 'Employee-wise Salary Report' },
  { key: 'overtime', label: 'Overtime Report' },
];

export default function ReportsPage() {
  const [reportType, setReportType] = useState('daily_attendance');
  const [startDate, setStartDate] = useState('');
  const [endDate, setEndDate] = useState('');
  const [branchId, setBranchId] = useState('');
  const [deptId, setDeptId] = useState('');
  const [lookups, setLookups] = useState({ branches: [], departments: [] });
  const [report, setReport] = useState({ title: '', headers: [], rows: [] });
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    api.get('/api/admin/lookups').then(setLookups).catch(() => {});
  }, []);

  const buildQs = () => {
    const qs = new URLSearchParams();
    if (startDate) qs.set('start_date', startDate);
    if (endDate) qs.set('end_date', endDate);
    if (branchId) qs.set('branch_id', branchId);
    if (deptId) qs.set('department_id', deptId);
    return qs.toString();
  };

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const data = await api.get(`/api/reports/${reportType}?${buildQs()}`);
      setReport(data);
    } finally {
      setLoading(false);
    }
  }, [reportType, startDate, endDate, branchId, deptId]);

  useEffect(() => { load().catch(() => {}); }, [load]);

  const exportFile = (fmt, ext) => {
    api.download(`/api/reports/${reportType}/export?fmt=${fmt}&${buildQs()}`, `${reportType}.${ext}`);
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Reports &amp; Exports</h1>
          <p className="text-sm text-slate-500">9 live database reports with PDF, Excel, and CSV downloads.</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button onClick={() => exportFile('pdf', 'pdf')} className="btn-secondary text-xs"><FileText className="h-4 w-4 text-rose-600" /> PDF</button>
          <button onClick={() => exportFile('excel', 'xlsx')} className="btn-secondary text-xs"><FileSpreadsheet className="h-4 w-4 text-emerald-600" /> Excel</button>
          <button onClick={() => exportFile('csv', 'csv')} className="btn-secondary text-xs"><FileDown className="h-4 w-4 text-blue-600" /> CSV</button>
        </div>
      </div>

      <div className="card p-4 grid sm:grid-cols-2 lg:grid-cols-5 gap-3">
        <select className="input lg:col-span-2" value={reportType} onChange={(e) => setReportType(e.target.value)}>
          {REPORT_TYPES.map((r) => <option key={r.key} value={r.key}>{r.label}</option>)}
        </select>
        <input type="date" className="input" value={startDate} onChange={(e) => setStartDate(e.target.value)} />
        <input type="date" className="input" value={endDate} onChange={(e) => setEndDate(e.target.value)} />
        <select className="input" value={deptId} onChange={(e) => setDeptId(e.target.value)}>
          <option value="">All Departments</option>
          {lookups.departments.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
        </select>
      </div>

      <div className="card overflow-x-auto">
        <div className="px-4 py-3 border-b border-slate-200 flex items-center justify-between">
          <h3 className="text-sm font-semibold text-slate-900">{report.title}</h3>
          <span className="text-xs text-slate-500">{loading ? 'Loading...' : `${report.rows.length} rows`}</span>
        </div>
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-50 border-b border-slate-200 uppercase text-slate-600">
            <tr>{report.headers.map((h, i) => <th key={i} className="px-3 py-2.5 whitespace-nowrap">{h}</th>)}</tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {report.rows.length === 0 ? (
              <tr><td colSpan={report.headers.length || 1} className="px-4 py-8 text-center text-slate-400">No records found for selected filters.</td></tr>
            ) : report.rows.map((row, ri) => (
              <tr key={ri} className="hover:bg-slate-50">
                {row.map((cell, ci) => <td key={ci} className="px-3 py-2 whitespace-nowrap text-slate-700">{cell ?? '—'}</td>)}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
