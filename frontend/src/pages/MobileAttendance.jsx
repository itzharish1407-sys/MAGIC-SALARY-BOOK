import { useEffect, useState, useCallback } from 'react';
import {
  Fingerprint, MapPin, Coffee, LogIn, LogOut, ShieldCheck,
  AlertTriangle, CheckCircle2, Smartphone, RefreshCw
} from 'lucide-react';
import { api } from '../services/api';
import { useAuth } from '../hooks/useAuth';
import {
  isPlatformBiometricSupported, registerPasskey, getBiometricAssertion,
  getCurrentGPS, haversineMeters
} from '../services/webauthn';
import StatusBadge from '../components/StatusBadge';

export default function MobileAttendance() {
  const { user, refreshUser } = useAuth();
  const [clock, setClock] = useState(new Date());
  const [todayData, setTodayData] = useState(null);
  const [gps, setGps] = useState(null);
  const [gpsError, setGpsError] = useState('');
  const [bioSupported, setBioSupported] = useState(false);
  const [useFallback, setUseFallback] = useState(false);
  const [fallbackPin, setFallbackPin] = useState('');
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState({ type: '', text: '' });

  const loadToday = useCallback(async () => {
    try {
      const data = await api.get('/api/attendance/today');
      setTodayData(data);
    } catch (err) {
      setMsg({ type: 'error', text: err.message });
    }
  }, []);

  const refreshGPS = useCallback(async () => {
    setGpsError('');
    try {
      const pos = await getCurrentGPS();
      setGps(pos);
    } catch (err) {
      setGpsError(err.message);
    }
  }, []);

  useEffect(() => {
    loadToday();
    refreshGPS();
    isPlatformBiometricSupported().then(setBioSupported);
    const timer = setInterval(() => setClock(new Date()), 1000);
    return () => clearInterval(timer);
  }, [loadToday, refreshGPS]);

  const office = todayData?.office;
  const distance = gps && office ? haversineMeters(gps.latitude, gps.longitude, office.latitude, office.longitude) : null;
  const insideGeofence = distance !== null && office ? distance <= office.radius_meters : false;

  const handleRegisterDevice = async () => {
    setBusy(true);
    setMsg({ type: '', text: '' });
    try {
      const options = await api.post('/api/auth/webauthn/challenge', { purpose: 'register' });
      const payload = await registerPasskey(options, `Smartphone (${navigator.platform || 'Device'})`);
      const res = await api.post('/api/auth/webauthn/register', payload);
      await refreshUser();
      setMsg({ type: 'success', text: res.message });
    } catch (err) {
      setMsg({ type: 'error', text: err.message || 'Biometric registration cancelled or requires HTTPS.' });
    } finally {
      setBusy(false);
    }
  };

  const handlePunch = async (action) => {
    setBusy(true);
    setMsg({ type: '', text: '' });
    try {
      let currentGps = gps;
      if (!currentGps) {
        currentGps = await getCurrentGPS();
        setGps(currentGps);
      }

      const body = {
        latitude: currentGps.latitude,
        longitude: currentGps.longitude,
        accuracy_meters: currentGps.accuracy_meters,
        verification_method: useFallback ? 'pin_gps' : 'webauthn_gps',
      };

      if (useFallback) {
        if (!fallbackPin) throw new Error('Enter your fallback attendance PIN.');
        body.fallback_pin = fallbackPin;
      } else {
        const purpose = action === 'in' ? 'check_in' : 'check_out';
        const opts = await api.post('/api/auth/webauthn/challenge', { purpose });
        if (!opts.allowCredentials?.length) {
          throw new Error('No biometric passkey registered yet. Register your device above or switch to Fallback PIN mode.');
        }
        const assertion = await getBiometricAssertion(opts);
        Object.assign(body, assertion);
      }

      const res = await api.post(action === 'in' ? '/api/attendance/check-in' : '/api/attendance/check-out', body);
      setMsg({ type: 'success', text: res.message });
      setFallbackPin('');
      await loadToday();
    } catch (err) {
      setMsg({ type: 'error', text: err.message });
    } finally {
      setBusy(false);
    }
  };

  const handleStartBreak = async (breakType, isPaid) => {
    try {
      const res = await api.post('/api/attendance/breaks/start', { break_type: breakType, is_paid: isPaid });
      setMsg({ type: 'success', text: res.message });
      await loadToday();
    } catch (err) {
      setMsg({ type: 'error', text: err.message });
    }
  };

  const handleEndBreak = async () => {
    try {
      const res = await api.post(`/api/attendance/breaks/${todayData.active_break_id}/end`, {});
      setMsg({ type: 'success', text: res.message });
      await loadToday();
    } catch (err) {
      setMsg({ type: 'error', text: err.message });
    }
  };

  const att = todayData?.attendance;

  return (
    <div className="max-w-xl mx-auto space-y-5">
      {/* Live IST Clock Header */}
      <div className="rounded-2xl bg-slate-900 p-6 text-white text-center shadow-md">
        <p className="text-xs uppercase tracking-widest text-blue-300">Mobile Biometric Attendance</p>
        <p className="mt-2 text-4xl font-bold tabular-nums">
          {clock.toLocaleTimeString('en-IN', { timeZone: 'Asia/Kolkata', hour: '2-digit', minute: '2-digit', second: '2-digit' })}
        </p>
        <p className="mt-1 text-sm text-slate-300">
          {clock.toLocaleDateString('en-IN', { timeZone: 'Asia/Kolkata', weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' })} (IST)
        </p>
        {office && (
          <p className="mt-3 text-xs text-slate-400">
            {office.office_name} • Shift {office.work_start_time}–{office.work_end_time} (Grace: {office.grace_period_minutes}m)
          </p>
        )}
      </div>

      {/* Feedback Message */}
      {msg.text && (
        <div className={`rounded-xl p-3.5 text-sm flex items-start gap-2.5 border ${
          msg.type === 'success' ? 'bg-emerald-50 border-emerald-200 text-emerald-800' : 'bg-rose-50 border-rose-200 text-rose-700'
        }`}>
          {msg.type === 'success' ? <CheckCircle2 className="h-5 w-5 shrink-0" /> : <AlertTriangle className="h-5 w-5 shrink-0" />}
          <span>{msg.text}</span>
        </div>
      )}

      {/* GPS Verification Card */}
      <div className="card p-4 space-y-2">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2 text-sm font-semibold text-slate-900">
            <MapPin className="h-4 w-4 text-blue-600" />
            GPS Geofence Verification
          </div>
          <button onClick={refreshGPS} className="text-xs font-medium text-blue-600 hover:underline flex items-center gap-1">
            <RefreshCw className="h-3.5 w-3.5" /> Refresh GPS
          </button>
        </div>
        {gpsError ? (
          <p className="text-xs text-rose-600">{gpsError}</p>
        ) : gps && office ? (
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
            <span className="text-slate-600">
              Distance: <b>{distance} m</b> (Allowed: {office.radius_meters} m) • Accuracy: ±{gps.accuracy_meters} m
            </span>
            <StatusBadge status={insideGeofence ? 'verified' : 'outside'} label={insideGeofence ? 'Inside Geofence' : 'Outside Radius'} />
          </div>
        ) : (
          <p className="text-xs text-slate-400">Requesting GPS location permission...</p>
        )}
        <p className="text-[11px] text-slate-400">
          Location is collected only when you tap Check-In / Check-Out (never continuous tracking).
        </p>
      </div>

      {/* Authentication Mode & Device Registration */}
      <div className="card p-4 space-y-3">
        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-2 text-sm font-semibold text-slate-900">
            <ShieldCheck className="h-4 w-4 text-emerald-600" />
            Verification Mode
          </div>
          <div className="flex rounded-lg border border-slate-200 p-0.5 text-xs">
            <button
              type="button"
              onClick={() => setUseFallback(false)}
              className={`px-2.5 py-1 rounded-md font-medium ${!useFallback ? 'bg-blue-600 text-white' : 'text-slate-600'}`}
            >
              WebAuthn Bio
            </button>
            <button
              type="button"
              onClick={() => setUseFallback(true)}
              className={`px-2.5 py-1 rounded-md font-medium ${useFallback ? 'bg-blue-600 text-white' : 'text-slate-600'}`}
            >
              Fallback PIN
            </button>
          </div>
        </div>

        {!useFallback ? (
          <div className="space-y-2 text-xs text-slate-600">
            <p>
              Platform Authenticator: <b>{bioSupported ? 'Supported (Fingerprint / Face)' : 'Not detected on this browser'}</b> • Registered Devices: <b>{user?.biometric_count || 0}</b>
            </p>
            <button type="button" onClick={handleRegisterDevice} disabled={busy} className="btn-secondary text-xs py-1.5 w-full">
              <Smartphone className="h-3.5 w-3.5" /> Register This Device (Passkey / Biometric)
            </button>
            <p className="text-[11px] text-slate-400">
              No fingerprint images or face templates are ever stored on the server — only public key credentials. Requires HTTPS in production.
            </p>
          </div>
        ) : (
          <div>
            <label className="label">Secure Fallback Attendance PIN</label>
            <input
              type="password"
              inputMode="numeric"
              maxLength={8}
              className="input"
              placeholder="Enter PIN (default demo: 1234)"
              value={fallbackPin}
              onChange={(e) => setFallbackPin(e.target.value)}
            />
          </div>
        )}
      </div>

      {/* Primary Biometric Check-In / Check-Out Buttons */}
      <div className="grid grid-cols-2 gap-3">
        <button
          disabled={busy || Boolean(att?.check_in_time)}
          onClick={() => handlePunch('in')}
          className="flex flex-col items-center justify-center gap-2 rounded-2xl bg-emerald-600 p-5 text-white font-semibold shadow-sm hover:bg-emerald-700 disabled:opacity-40 transition"
        >
          <LogIn className="h-7 w-7" />
          <span>Biometric Check-In</span>
        </button>
        <button
          disabled={busy || !att?.check_in_time || Boolean(att?.check_out_time)}
          onClick={() => handlePunch('out')}
          className="flex flex-col items-center justify-center gap-2 rounded-2xl bg-rose-600 p-5 text-white font-semibold shadow-sm hover:bg-rose-700 disabled:opacity-40 transition"
        >
          <LogOut className="h-7 w-7" />
          <span>Biometric Check-Out</span>
        </button>
      </div>

      {/* Today's Status & Break Management */}
      {att && (
        <div className="card p-4 space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-slate-900">Today&apos;s Attendance</h3>
            <StatusBadge status={att.is_late ? 'Late' : att.status} label={att.is_late ? `Late (${att.late_minutes}m)` : att.status} />
          </div>
          <div className="grid grid-cols-3 gap-2 text-center text-xs">
            <div className="rounded-lg bg-slate-50 p-2.5">
              <p className="text-slate-500">Check-In</p>
              <p className="font-bold text-slate-900 mt-0.5">{att.check_in_time || '—'}</p>
            </div>
            <div className="rounded-lg bg-slate-50 p-2.5">
              <p className="text-slate-500">Check-Out</p>
              <p className="font-bold text-slate-900 mt-0.5">{att.check_out_time || '—'}</p>
            </div>
            <div className="rounded-lg bg-slate-50 p-2.5">
              <p className="text-slate-500">Worked Hrs</p>
              <p className="font-bold text-blue-600 mt-0.5">{att.total_work_hours} h</p>
            </div>
          </div>

          {!att.check_out_time && (
            <div className="pt-2 border-t border-slate-100">
              <p className="text-xs font-semibold text-slate-600 mb-2 flex items-center gap-1.5">
                <Coffee className="h-3.5 w-3.5" /> Breaks (Unpaid breaks deducted from work hours)
              </p>
              {todayData.has_active_break ? (
                <button onClick={handleEndBreak} className="btn-danger w-full text-xs">
                  End Active {todayData.active_break_type} Break
                </button>
              ) : (
                <div className="grid grid-cols-3 gap-2">
                  <button onClick={() => handleStartBreak('Lunch', false)} className="btn-secondary text-xs py-1.5">Lunch (Unpaid)</button>
                  <button onClick={() => handleStartBreak('Tea', true)} className="btn-secondary text-xs py-1.5">Tea (Paid)</button>
                  <button onClick={() => handleStartBreak('Other', false)} className="btn-secondary text-xs py-1.5">Other Break</button>
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
