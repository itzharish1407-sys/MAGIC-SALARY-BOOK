import { useEffect, useState } from 'react';
import { api } from '../services/api';

export default function AuditLogsPage() {
  const [logs, setLogs] = useState([]);

  useEffect(() => {
    api.get('/api/admin/audit-logs').then(setLogs).catch(() => {});
  }, []);

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Security Audit Logs</h1>
        <p className="text-sm text-slate-500">Immutable record of administrative actions, logins, payroll runs, and GPS changes.</p>
      </div>
      <div className="card overflow-x-auto">
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-50 border-b border-slate-200 uppercase text-slate-600">
            <tr>
              <th className="px-4 py-3">Timestamp (UTC)</th>
              <th className="px-4 py-3">User</th>
              <th className="px-4 py-3">Action</th>
              <th className="px-4 py-3">Entity</th>
              <th className="px-4 py-3">Details</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {logs.map((l) => (
              <tr key={l.id}>
                <td className="px-4 py-2.5 whitespace-nowrap font-mono text-slate-500">{l.created_at?.replace('T', ' ').slice(0, 19)}</td>
                <td className="px-4 py-2.5 font-medium text-slate-900">{l.user_name}</td>
                <td className="px-4 py-2.5 font-mono text-blue-600 font-semibold">{l.action}</td>
                <td className="px-4 py-2.5 text-slate-600">{l.entity_type} #{l.entity_id}</td>
                <td className="px-4 py-2.5 text-slate-600">{l.details || '—'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
