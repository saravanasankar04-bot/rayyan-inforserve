# Rayyan Inforserve — Enterprise Customer Management & AI Business Intelligence System

> **Note:** Platform branding is centralized in `BRAND_NAME` (`.env` / `backend/config/settings.py` / `NEXT_PUBLIC_BRAND_NAME`). You can rename **Rayyan Inforserve** anytime from a single setting.

## Architecture

| Layer | Technology |
| --- | --- |
| Frontend | Next.js (App Router), React, TypeScript, Tailwind CSS, Recharts, Lucide |
| Backend | Python 3.13, Django 5, Django REST Framework, SimpleJWT, drf-spectacular |
| Database | PostgreSQL 16 (production / Docker) · SQLite (zero-Docker local dev mode) |
| Object Storage | S3-compatible / MinIO (production / Docker) · local protected media (dev) |
| Async Jobs | Redis 7 + Celery Worker & Beat (eager mode in local dev) |
| AI Intelligence | Built-in Deterministic Audit Engine + OpenAI API structured analysis |
| Analytics / BI | Native SQL/Python Dashboards, PDF/Excel exports, Metabase SQL views |
| Security | JWT + TOTP MFA, RBAC + record-level permissions, Fernet field encryption, SHA-256 hash-chained tamper-resistant Audit Logs, active session revocation |

## Modules Included
1. **Customer Management** — Unique `CUS-XXXX` IDs, individual/company profiles, GSTIN/PAN (encrypted at rest), contacts, interactions, complaints, advanced search & filtering, 360° timeline.
2. **Document Management** — Secure uploads (PDF, images, invoices, receipts, agreements, etc.), category/customer/date organization, SHA-256 checksums, full version history, audited authenticated downloads.
3. **Billing & Financial Management** — Quotations, GST-compliant Invoices (automatic CGST/SGST intra-state vs IGST inter-state), Receipts, Quote→Invoice conversion, Payments & outstanding balances, Expenses, PDF invoice generation.
4. **Employee Management** — Accounts, departments, 6-role RBAC permission matrix (`admin`, `manager`, `sales`, `finance`, `support`, `auditor`), assignments, workload & performance metrics.
5. **Task & Date Management** — Appointments, follow-ups, deadlines, renewals, reminders, overdue tracking, unified customer chronological timeline.
6. **Analytics & Reporting** — Interactive dashboards, Daily/Weekly/Monthly/Quarterly/Yearly period comparisons, customer growth, payment aging, employee KPIs, PDF & Excel exports, Metabase BI views.
7. **AI Business Intelligence & Auditing** — Detects duplicate records, unusual transactions, missing info/docs, suspicious billing patterns, employee bottlenecks, customer trends; outputs evidence, explanation, severity & recommended actions; **human approval workflow** (`approve`/`dismiss`/`resolve`) logged in the audit chain; periodic AI business reports.
8. **Security & Administration** — JWT auth, TOTP MFA (QR + verify), active session tracking & revocation, login/security events, tamper-resistant hash-chained audit logs with live integrity verification, backup & system health overview.

## Quick Start (Local Development — No Docker Required)

### 1. Backend
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo
python manage.py runserver 8000
```
API docs (Swagger UI): `http://localhost:8000/api/docs/`

### 2. Frontend
```powershell
cd frontend
npm install
npm run dev
```
Open `http://localhost:3000`

### Demo Accounts (created by `seed_demo`)
| Role | Email | Password |
| --- | --- | --- |
| Admin | `admin@rayyaninforserve.com` | `Admin@12345` |
| Manager | `priya@rayyaninforserve.com` | `Manager@12345` |
| Finance | `arjun@rayyaninforserve.com` | `Finance@12345` |
| Sales | `kavya@rayyaninforserve.com` | `Sales@12345` |
| Support | `rohan@rayyaninforserve.com` | `Support@12345` |
| Auditor | `meera@rayyaninforserve.com` | `Auditor@12345` |

## Production Start (Docker Compose)
```bash
cp .env.example .env
# Edit .env with strong secrets, optional OPENAI_API_KEY, and S3 credentials
docker compose up --build -d
docker compose exec backend python manage.py seed_demo
```
- Frontend: `http://localhost:3000`
- Backend API & Swagger: `http://localhost:8000/api/docs/`
- Metabase BI: `http://localhost:3001`
- MinIO Console: `http://localhost:9001`

## Automated Tests
```powershell
cd backend
.\.venv\Scripts\python.exe manage.py test
```
