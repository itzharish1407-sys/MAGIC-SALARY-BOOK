# Magic Salary Book — Smart Employee Attendance & Payroll Management System

A full-stack, mobile-ready Employee Attendance & Payroll web application built with **React + Vite + Tailwind CSS + Lucide React + Recharts** on the frontend and **FastAPI + SQLAlchemy + SQLite/PostgreSQL** on the backend.

## Key Features
- **Employee Master**: Auto-generated employee IDs (`EMP-0001`), search, department/designation filters, photo upload, full profile with attendance & salary history, soft deactivation.
- **Mobile Biometric & GPS Attendance**: WebAuthn platform authenticators (fingerprint/Face ID on supported Android & iPhone devices), single-use cryptographic challenges, zero raw biometric storage, fallback PIN mode for unsupported devices, branch-level Haversine GPS geofencing (default 100m), accuracy & anomaly checks, duplicate check-in prevention.
- **Breaks, Late Tracking & Overtime**: Lunch/Tea/Other break timer deducting unpaid breaks from working hours; configurable shift start time & grace period (default 09:00 AM, 10 min grace); automatic overtime calculation.
- **Leaves & Holidays**: CL, SL, EL, and Unpaid Leave balances, application & manager/admin approval workflow; National/Festival/Company holidays excluded from absences.
- **Payroll Engine & Salary Slips**: Configurable salary structures, duplicate-run protection with explicit revision workflow, Net Salary calculation (`Basic + Allowances + Overtime - Deductions - Unpaid Leave Deduction`), ReportLab PDF salary slips, Excel payroll sheet export.
- **9 Reports & Exports**: Daily attendance, monthly attendance, employee history, late login, leave, holiday calendar, monthly payroll, employee salary, and overtime — exportable to **PDF, Excel (.xlsx), and CSV**.
- **Security & RBAC**: Bcrypt password hashing, JWT auth, backend-enforced `admin` / `manager` / `employee` permissions, branch scoping for managers, immutable audit logs, location consent notice, and SQLite backup download.

## Demo Login Accounts (Auto-Seeded)
| Role | Email | Password | Fallback PIN |
|------|-------|----------|--------------|
| Admin | `admin@magicsalarybook.in` | `Admin@123` | `1234` |
| Manager | `manager@magicsalarybook.in` | `Manager@123` | `1234` |
| Employee | `employee@magicsalarybook.in` | `Employee@123` | `1234` |

## Quick Start

### 1. Run Backend (FastAPI)
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```
API docs: `http://localhost:8000/docs`

### 2. Run Frontend (React + Vite)
```bash
cd frontend
npm install
npm run dev
```
Open: `http://localhost:5173`

## Production Notes (HTTPS, WebAuthn & GPS)
- **HTTPS Required**: Mobile browsers require HTTPS for both **GPS Geolocation** and **WebAuthn Passkeys** (outside `localhost`).
- **PostgreSQL**: Set `DATABASE_URL=postgresql://user:pass@host:5432/magic_salary_book` and install `psycopg2-binary`.
- **WebAuthn COSE Attestation**: For strict production cryptographic signature verification over `(authenticatorData || SHA-256(clientDataJSON))`, install `webauthn` and set `WEBAUTHN_RP_ID` / `WEBAUTHN_ORIGIN` to your live HTTPS domain.
- **GPS Limitations**: Browser GPS cannot completely prevent OS-level location spoofing; the app logs accuracy and flags impossible jumps / 0m accuracy anomalies. For high-security enforcement, pair with native mobile attestation (Play Integrity / DeviceCheck).
- **Future Integrations**: QR attendance, ZKTeco/eSSL hardware webhooks, WhatsApp Business API notifications, and FCM push alerts require external hardware or third-party credentials.
