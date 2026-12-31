import { useState, useEffect } from 'react';
import { NavLink, Outlet, useNavigate } from 'react-router-dom';
import {
  LayoutDashboard, Users, Fingerprint, Clock, CalendarDays,
  CalendarHeart, IndianRupee, FileSpreadsheet, Settings, ShieldCheck,
  Bell, LogOut, Menu, X, Cpu
} from 'lucide-react';
import { useAuth } from '../hooks/useAuth';
import { api } from '../services/api';

const NAV_ITEMS = [
  { to: '/', label: 'Dashboard', icon: LayoutDashboard, roles: ['admin', 'manager', 'employee'] },
  { to: '/mobile-attendance', label: 'Biometric Punch', icon: Fingerprint, roles: ['admin', 'manager', 'employee'] },
  { to: '/employees', label: 'Employees', icon: Users, roles: ['admin', 'manager'] },
  { to: '/attendance', label: 'Attendance', icon: Clock, roles: ['admin', 'manager', 'employee'] },
  { to: '/leaves', label: 'Leaves', icon: CalendarDays, roles: ['admin', 'manager', 'employee'] },
  { to: '/holidays', label: 'Holidays', icon: CalendarHeart, roles: ['admin', 'manager', 'employee'] },
  { to: '/payroll', label: 'Payroll & Slips', icon: IndianRupee, roles: ['admin', 'manager', 'employee'] },
  { to: '/reports', label: 'Reports & Export', icon: FileSpreadsheet, roles: ['admin', 'manager'] },
  { to: '/settings', label: 'Branches & GPS', icon: Settings, roles: ['admin'] },
  { to: '/audit-logs', label: 'Audit Logs', icon: ShieldCheck, roles: ['admin'] },
  { to: '/roadmap', label: 'Integrations', icon: Cpu, roles: ['admin', 'manager'] },
];

export default function DashboardLayout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);
  const [notifs, setNotifs] = useState([]);

  useEffect(() => {
    api.get('/api/admin/notifications').then(setNotifs).catch(() => {});
  }, []);

  const unread = notifs.filter((n) => !n.is_read).length;
  const items = NAV_ITEMS.filter((i) => i.roles.includes(user?.role || 'employee'));

  const handleMarkRead = async (id) => {
    await api.put(`/api/admin/notifications/${id}/read`, {});
    setNotifs((prev) => prev.map((n) => (n.id === id ? { ...n, is_read: true } : n)));
  };

  return (
    <div className="min-h-screen flex bg-slate-50">
      {/* Mobile Overlay */}
      {sidebarOpen && (
        <div
          className="fixed inset-0 z-30 bg-slate-900/50 lg:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      {/* Dark Navy Sidebar */}
      <aside
        className={`fixed inset-y-0 left-0 z-40 w-64 bg-slate-900 text-slate-200 flex flex-col transition-transform lg:static lg:translate-x-0 ${
          sidebarOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        <div className="flex items-center justify-between h-16 px-5 border-b border-slate-800">
          <div className="flex items-center gap-2.5">
            <img src="/icon.svg" alt="Magic Salary Book" className="w-8 h-8 rounded-lg" />
            <div>
              <p className="text-sm font-bold text-white leading-tight">Magic Salary Book</p>
              <p className="text-[10px] uppercase tracking-wider text-slate-400">HR &amp; Payroll Suite</p>
            </div>
          </div>
          <button className="lg:hidden text-slate-400" onClick={() => setSidebarOpen(false)}>
            <X className="h-5 w-5" />
          </button>
        </div>

        <nav className="flex-1 overflow-y-auto px-3 py-4 space-y-1">
          {items.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.to === '/'}
                onClick={() => setSidebarOpen(false)}
                className={({ isActive }) =>
                  `flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition ${
                    isActive
                      ? 'bg-blue-600 text-white shadow-sm'
                      : 'text-slate-300 hover:bg-slate-800 hover:text-white'
                  }`
                }
              >
                <Icon className="h-4 w-4 shrink-0" />
                <span>{item.label}</span>
              </NavLink>
            );
          })}
        </nav>

        <div className="p-4 border-t border-slate-800">
          <div className="flex items-center gap-3 mb-3">
            <div className="h-9 w-9 rounded-full bg-blue-600/20 text-blue-400 flex items-center justify-center font-semibold text-sm">
              {user?.full_name?.[0] || 'U'}
            </div>
            <div className="min-w-0">
              <p className="text-sm font-medium text-white truncate">{user?.full_name}</p>
              <p className="text-xs uppercase text-slate-400">{user?.role}</p>
            </div>
          </div>
          <button
            onClick={() => { logout(); navigate('/login'); }}
            className="w-full flex items-center justify-center gap-2 rounded-lg bg-slate-800 px-3 py-2 text-xs font-medium text-slate-200 hover:bg-slate-700 transition"
          >
            <LogOut className="h-3.5 w-3.5" /> Sign Out
          </button>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="h-16 bg-white border-b border-slate-200 px-4 lg:px-6 flex items-center justify-between sticky top-0 z-20">
          <div className="flex items-center gap-3">
            <button className="lg:hidden rounded-lg p-2 text-slate-600 hover:bg-slate-100" onClick={() => setSidebarOpen(true)}>
              <Menu className="h-5 w-5" />
            </button>
            <div className="hidden sm:block text-xs text-slate-500">
              Business Timezone: <span className="font-semibold text-slate-700">Asia/Kolkata (IST)</span>
            </div>
          </div>

          <div className="flex items-center gap-3 relative">
            <button
              onClick={() => setNotifOpen(!notifOpen)}
              className="relative rounded-lg p-2 text-slate-600 hover:bg-slate-100"
            >
              <Bell className="h-5 w-5" />
              {unread > 0 && (
                <span className="absolute top-1.5 right-1.5 h-2 w-2 rounded-full bg-rose-500" />
              )}
            </button>

            {notifOpen && (
              <div className="absolute right-0 top-12 w-80 rounded-xl bg-white border border-slate-200 shadow-lg p-3 z-50">
                <p className="text-xs font-semibold text-slate-700 mb-2">Notifications</p>
                <div className="max-h-72 overflow-y-auto space-y-2">
                  {notifs.length === 0 ? (
                    <p className="text-xs text-slate-400 py-4 text-center">No notifications</p>
                  ) : notifs.map((n) => (
                    <div
                      key={n.id}
                      onClick={() => !n.is_read && handleMarkRead(n.id)}
                      className={`p-2.5 rounded-lg text-xs cursor-pointer border ${
                        n.is_read ? 'bg-slate-50 border-slate-100 text-slate-500' : 'bg-blue-50/50 border-blue-100 text-slate-800'
                      }`}
                    >
                      <p className="font-semibold">{n.title}</p>
                      <p className="mt-0.5">{n.message}</p>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        </header>

        <main className="flex-1 p-4 lg:p-6 max-w-7xl w-full mx-auto">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
