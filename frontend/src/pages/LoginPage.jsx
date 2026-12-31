import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { ShieldCheck, MapPin, Fingerprint, Lock } from 'lucide-react';
import { useAuth } from '../hooks/useAuth';

export default function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState('admin@magicsalarybook.in');
  const [password, setPassword] = useState('Admin@123');
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setSubmitting(true);
    try {
      await login(email, password);
      navigate('/');
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  };

  const quickFill = (em, pw) => {
    setEmail(em);
    setPassword(pw);
    setError('');
  };

  return (
    <div className="min-h-screen grid lg:grid-cols-2 bg-slate-50">
      {/* Left Hero Panel */}
      <div className="hidden lg:flex flex-col justify-between bg-slate-900 p-12 text-white">
        <div className="flex items-center gap-3">
          <img src="/icon.svg" alt="Magic Salary Book" className="w-10 h-10 rounded-xl" />
          <div>
            <p className="text-lg font-bold tracking-tight">Magic Salary Book</p>
            <p className="text-xs text-slate-400 uppercase tracking-wider">Smart HR, Attendance &amp; Payroll</p>
          </div>
        </div>

        <div className="space-y-6 max-w-md">
          <h1 className="text-3xl font-bold leading-tight">
            GPS-verified biometric attendance &amp; effortless payroll in one place.
          </h1>
          <p className="text-slate-300 text-sm leading-relaxed">
            Built for desktop managers and mobile teams on Android &amp; iPhone. Powered by WebAuthn passkeys so raw biometric data never leaves the employee&apos;s device.
          </p>
          <div className="grid gap-3 pt-2">
            {[
              { icon: Fingerprint, text: 'On-device WebAuthn fingerprint / face authentication' },
              { icon: MapPin, text: 'Branch-level GPS geofencing (default 100m radius)' },
              { icon: ShieldCheck, text: 'Role-based security, audit logs & encrypted JWT' },
            ].map((item, idx) => (
              <div key={idx} className="flex items-center gap-3 text-sm text-slate-200">
                <span className="rounded-lg bg-blue-600/20 p-2 text-blue-400">
                  <item.icon className="h-4 w-4" />
                </span>
                {item.text}
              </div>
            ))}
          </div>
        </div>

        <p className="text-xs text-slate-500">
          Location is collected strictly at check-in / check-out — never continuous tracking.
        </p>
      </div>

      {/* Right Login Card */}
      <div className="flex items-center justify-center p-6">
        <div className="w-full max-w-md card p-8">
          <div className="lg:hidden flex items-center gap-2.5 mb-6">
            <img src="/icon.svg" alt="Magic Salary Book" className="w-8 h-8 rounded-lg" />
            <span className="text-lg font-bold text-slate-900">Magic Salary Book</span>
          </div>

          <h2 className="text-2xl font-bold text-slate-900">Sign in to your account</h2>
          <p className="mt-1 text-sm text-slate-500">Access attendance, leaves, and payroll dashboards.</p>

          {error && (
            <div className="mt-4 rounded-lg bg-rose-50 border border-rose-200 px-3 py-2 text-sm text-rose-700">
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} className="mt-6 space-y-4">
            <div>
              <label className="label">Work Email</label>
              <input
                type="email"
                className="input"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
              />
            </div>
            <div>
              <label className="label">Password</label>
              <input
                type="password"
                className="input"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
              />
            </div>
            <button type="submit" disabled={submitting} className="btn-primary w-full py-2.5">
              <Lock className="h-4 w-4" />
              {submitting ? 'Signing in...' : 'Sign In'}
            </button>
          </form>

          <div className="mt-6 pt-5 border-t border-slate-200">
            <p className="text-xs font-semibold uppercase tracking-wide text-slate-500 mb-2">Demo Accounts (Seeded)</p>
            <div className="grid grid-cols-3 gap-2">
              <button type="button" onClick={() => quickFill('admin@magicsalarybook.in', 'Admin@123')} className="btn-secondary text-xs py-1.5 px-2">Admin</button>
              <button type="button" onClick={() => quickFill('manager@magicsalarybook.in', 'Manager@123')} className="btn-secondary text-xs py-1.5 px-2">Manager</button>
              <button type="button" onClick={() => quickFill('employee@magicsalarybook.in', 'Employee@123')} className="btn-secondary text-xs py-1.5 px-2">Employee</button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
