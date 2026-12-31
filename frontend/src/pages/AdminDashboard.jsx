import { useEffect, useState } from 'react';
import {
  Users, UserCheck, UserX, Clock, CalendarDays, Activity,
  TrendingUp, IndianRupee, CalendarHeart
} from 'lucide-react';
import {
  ResponsiveContainer, BarChart, Bar, XAxis, YAxis, Tooltip, CartesianGrid,
  LineChart, Line, PieChart, Pie, Cell, Legend
} from 'recharts';
import { api } from '../services/api';
import StatCard from '../components/StatCard';
import StatusBadge from '../components/StatusBadge';

const PIE_COLORS = ['#2563EB', '#10B981', '#8B5CF6', '#F59E0B', '#EF4444'];

export default function AdminDashboard() {
  const [data, setData] = useState(null);
  const [error, setError] = useState('');

  useEffect(() => {
    api.get('/api/dashboard/admin')
      .then(setData)
      .catch((err) => setError(err.message));
  }, []);

  if (error) return <div className="card p-6 text-rose-600">{error}</div>;
  if (!data) return <div className="py-12 text-center text-sm text-slate-500">Loading real-time dashboard...</div>;

  const { kpis, payroll_summary, upcoming_holidays, charts } = data;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Dashboard Overview</h1>
        <p className="text-sm text-slate-500">Live workforce attendance, leaves, and payroll expenditure from database.</p>
      </div>

      {/* KPI Row 1 */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard title="Active Employees" value={kpis.active_employees} subtitle={`${kpis.total_employees} total registered`} icon={Users} tone="navy" />
        <StatCard title="Present Today" value={kpis.present_today} subtitle={`${kpis.currently_working} currently working`} icon={UserCheck} tone="green" />
        <StatCard title="Absent Today" value={kpis.absent_today} subtitle={`${kpis.on_leave_today} on approved leave`} icon={UserX} tone="red" />
        <StatCard title="Late Arrivals" value={kpis.late_today} subtitle={`${kpis.pending_leaves} pending leave requests`} icon={Clock} tone="orange" />
      </div>

      {/* KPI Row 2 */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <StatCard title="Monthly Attendance %" value={`${kpis.monthly_attendance_pct}%`} subtitle="Month-to-date rate" icon={TrendingUp} tone="blue" />
        <StatCard title="Currently Working" value={kpis.currently_working} subtitle="Checked in, not checked out" icon={Activity} tone="green" />
        <StatCard
          title="Latest Payroll Summary"
          value={`₹${Number(payroll_summary.total_net || 0).toLocaleString('en-IN')}`}
          subtitle={`${payroll_summary.period} (${payroll_summary.employee_count} staff)`}
          icon={IndianRupee}
          tone="purple"
        />
      </div>

      {/* Charts Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="card p-5">
          <h3 className="text-sm font-semibold text-slate-900 mb-4">Weekly Attendance (Last 7 Days)</h3>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={charts.weekly_attendance}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend />
                <Bar dataKey="present" name="Present" fill="#10B981" radius={[4, 4, 0, 0]} />
                <Bar dataKey="late" name="Late" fill="#F59E0B" radius={[4, 4, 0, 0]} />
                <Bar dataKey="absent" name="Absent" fill="#EF4444" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card p-5">
          <h3 className="text-sm font-semibold text-slate-900 mb-4">Monthly Attendance Trend</h3>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={charts.monthly_attendance}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="week" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend />
                <Line type="monotone" dataKey="present" name="Present Punches" stroke="#2563EB" strokeWidth={2.5} />
                <Line type="monotone" dataKey="late" name="Late Punches" stroke="#F59E0B" strokeWidth={2} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card p-5">
          <h3 className="text-sm font-semibold text-slate-900 mb-4">Department-wise Employees</h3>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie data={charts.department_employees} dataKey="count" nameKey="department" cx="50%" cy="50%" outerRadius={85} label>
                  {charts.department_employees.map((_, i) => (
                    <Cell key={i} fill={PIE_COLORS[i % PIE_COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip />
                <Legend />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card p-5">
          <h3 className="text-sm font-semibold text-slate-900 mb-4">Monthly Salary Expenditure (INR)</h3>
          <div className="h-64">
            {charts.salary_expenditure.length === 0 ? (
              <div className="h-full flex items-center justify-center text-xs text-slate-400">No payroll processed yet</div>
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={charts.salary_expenditure}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                  <XAxis dataKey="period" tick={{ fontSize: 11 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip formatter={(val) => `₹${Number(val).toLocaleString('en-IN')}`} />
                  <Bar dataKey="amount" name="Net Payout" fill="#2563EB" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            )}
          </div>
        </div>
      </div>

      {/* Upcoming Holidays */}
      <div className="card p-5">
        <div className="flex items-center gap-2 mb-4">
          <CalendarHeart className="h-5 w-5 text-purple-600" />
          <h3 className="text-sm font-semibold text-slate-900">Upcoming Holidays</h3>
        </div>
        {upcoming_holidays.length === 0 ? (
          <p className="text-sm text-slate-500">No upcoming holidays scheduled.</p>
        ) : (
          <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-3">
            {upcoming_holidays.map((h) => (
              <div key={h.id} className="rounded-lg border border-slate-200 p-3 flex flex-col gap-1">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold text-slate-500">{h.date}</span>
                  <StatusBadge status={h.category} />
                </div>
                <p className="text-sm font-semibold text-slate-900">{h.name}</p>
                <p className="text-xs text-slate-500">{h.day}</p>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
