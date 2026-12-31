import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Fingerprint, Clock, CalendarDays, IndianRupee, Download, CalendarHeart } from 'lucide-react';
import { api } from '../services/api';
import { useAuth } from '../hooks/useAuth';
import StatCard from '../components/StatCard';
import StatusBadge from '../components/StatusBadge';

export default function EmployeeDashboard() {
  const { user } = useAuth();
  const [data, setData] = useState(null);

  useEffect(() => {
    api.get('/api/dashboard/employee').then(setData).catch(() => {});
  }, []);

  if (!data) return <div className="py-12 text-center text-sm text-slate-500">Loading your dashboard...</div>;

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Welcome, {user?.full_name}</h1>
          <p className="text-sm text-slate-500">
            {user?.employee?.emp_code} • {user?.employee?.department} • {user?.employee?.branch_name}
          </p>
        </div>
        <Link to="/mobile-attendance" className="btn-primary">
          <Fingerprint className="h-4 w-4" /> Open Biometric Check-In
        </Link>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard title="Present This Month" value={data.this_month.days_present} icon={CalendarDays} tone="green" />
        <StatCard title="Total Hours Worked" value={`${data.this_month.total_hours} h`} icon={Clock} tone="blue" />
        <StatCard title="Late Logins" value={data.this_month.late_count} icon={Clock} tone="orange" />
        <StatCard title="Overtime Hours" value={`${data.this_month.overtime_hours} h`} icon={IndianRupee} tone="purple" />
      </div>

      <div className="grid lg:grid-cols-3 gap-6">
        <div className="card p-5 lg:col-span-2">
          <h3 className="text-sm font-semibold text-slate-900 mb-4">Your Leave Balance</h3>
          <div className="grid sm:grid-cols-2 gap-3">
            {data.leave_balances.map((lb) => (
              <div key={lb.code} className="rounded-xl border border-slate-200 p-4 flex items-center justify-between">
                <div>
                  <p className="text-xs font-semibold uppercase text-slate-500">{lb.code}</p>
                  <p className="text-sm font-medium text-slate-900">{lb.name}</p>
                </div>
                <div className="text-right">
                  <p className="text-xl font-bold text-blue-600">{lb.remaining}</p>
                  <p className="text-xs text-slate-400">of {lb.allocated} days</p>
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="card p-5 flex flex-col justify-between">
          <div>
            <h3 className="text-sm font-semibold text-slate-900 mb-3">Latest Salary Slip</h3>
            {data.latest_payroll ? (
              <div className="space-y-2">
                <p className="text-xs text-slate-500">{data.latest_payroll.period}</p>
                <p className="text-2xl font-bold text-slate-900">₹{Number(data.latest_payroll.net_salary).toLocaleString('en-IN')}</p>
                <StatusBadge status={data.latest_payroll.status} />
                <button
                  onClick={() => api.download(`/api/payroll/${data.latest_payroll.id}/slip-pdf`, `Salary_Slip.pdf`)}
                  className="btn-secondary w-full mt-4"
                >
                  <Download className="h-4 w-4" /> Download PDF Slip
                </button>
              </div>
            ) : (
              <p className="text-sm text-slate-400">No salary slip generated yet.</p>
            )}
          </div>
        </div>
      </div>

      <div className="card p-5">
        <div className="flex items-center gap-2 mb-3">
          <CalendarHeart className="h-5 w-5 text-purple-600" />
          <h3 className="text-sm font-semibold text-slate-900">Upcoming Holidays</h3>
        </div>
        <div className="grid sm:grid-cols-3 gap-3">
          {data.upcoming_holidays.map((h, i) => (
            <div key={i} className="rounded-lg border border-slate-200 p-3 flex items-center justify-between">
              <div>
                <p className="text-sm font-semibold text-slate-900">{h.name}</p>
                <p className="text-xs text-slate-500">{h.date}</p>
              </div>
              <StatusBadge status={h.category} />
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
