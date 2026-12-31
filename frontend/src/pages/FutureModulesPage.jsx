import { QrCode, Cpu, MessageSquare, WifiOff, BellRing, ShieldAlert } from 'lucide-react';

const ITEMS = [
  { icon: QrCode, title: 'Dynamic QR Code Attendance', status: 'Planned Adapter', req: 'Requires rotating server-signed QR display tablet at branch entrance.' },
  { icon: Cpu, title: 'Biometric Hardware Integration', status: 'External Hardware', req: 'Connect ZKTeco / eSSL devices via webhook push or ADMS sync service.' },
  { icon: MessageSquare, title: 'WhatsApp Leave Notifications', status: 'External API', req: 'Requires WhatsApp Business Cloud API / Twilio credentials.' },
  { icon: BellRing, title: 'Push Mobile Notifications', status: 'External Service', req: 'Requires Web Push VAPID keys or Firebase Cloud Messaging (FCM).' },
  { icon: WifiOff, title: 'Offline Attendance Queue', status: 'PWA Ready Shell', req: 'Service worker caches app shell; queued punches require server-side signed replay validation.' },
  { icon: ShieldAlert, title: 'Advanced Anti-Spoofing GPS', status: 'Platform Limitation', req: 'Browser geolocation cannot fully stop OS-level GPS spoofing; native mobile Play Integrity / DeviceCheck recommended for high-security deployments.' },
];

export default function FutureModulesPage() {
  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Future-Ready Integrations &amp; Limitations</h1>
        <p className="text-sm text-slate-500">Transparent status of optional modules that require external APIs, hardware, or native apps.</p>
      </div>
      <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
        {ITEMS.map((item, i) => (
          <div key={i} className="card p-5 space-y-2">
            <div className="flex items-center justify-between">
              <span className="rounded-lg bg-slate-100 p-2 text-slate-700"><item.icon className="h-5 w-5" /></span>
              <span className="text-[11px] font-semibold px-2 py-0.5 rounded-full bg-amber-50 text-amber-700 ring-1 ring-amber-200">{item.status}</span>
            </div>
            <h3 className="font-semibold text-slate-900">{item.title}</h3>
            <p className="text-xs text-slate-500 leading-relaxed">{item.req}</p>
          </div>
        ))}
      </div>
    </div>
  );
}
