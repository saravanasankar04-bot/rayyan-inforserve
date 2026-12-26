# Rayyaan Infoserve — Deployment Guide

Everything is pre-configured for **GitHub auto-deploy** using **Vercel** (Frontend) + **Render** (Backend API & PostgreSQL). Every push to `main` deploys automatically.

> **Important:** Your local `Desktop\rayyan-inforserve` folder currently sits inside a git repo in your home directory. Step 1 initializes a clean, dedicated repo strictly for `rayyan-inforserve` — `.gitignore` automatically excludes `.env`, `db.sqlite3`, `.venv`, `node_modules`, and `.next`.

---

## Step 1: Push Project to GitHub

1. Create a new **empty** repository on https://github.com/new named `rayyaan-infoserve` (Private recommended). Do **not** initialize with README or `.gitignore`.
2. Open PowerShell inside `c:\Users\Saravana\Desktop\rayyan-inforserve` and run:
   ```powershell
   git init -b main
   git add .
   git status   # verify NO .env, .venv, node_modules, or db.sqlite3 appear
   git commit -m "Initial production-ready Rayyaan Infoserve CRM & AI BI"
   git remote add origin https://github.com/<YOUR-USERNAME>/rayyaan-infoserve.git
   git push -u origin main
   ```

---

## Step 2: Deploy Backend + PostgreSQL on Render

1. Sign in to https://render.com with GitHub.
2. Click **New → Blueprint**, select your `rayyaan-infoserve` repo, and Render will detect `render.yaml`.
3. When prompted for secrets:
   - `FIELD_ENCRYPTION_KEY`: generate a valid Fernet key locally:
     ```powershell
     .\backend\.venv\Scripts\python.exe -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
     ```
   - `OPENAI_API_KEY`: optional (leave blank to use the built-in deterministic AI audit engine).
4. Click **Apply**. Wait until `rayyaan-infoserve-api` shows **Live** and copy its URL (e.g. `https://rayyaan-infoserve-api.onrender.com`).
5. Create your initial production admin user from **Render → Service → Shell**:
   ```bash
   python manage.py createsuperuser
   ```
   *(Optional demo data: `python manage.py seed_demo` — change demo passwords immediately afterward!)*

---

## Step 3: Deploy Frontend on Vercel

1. Sign in to https://vercel.com with GitHub.
2. Click **Add New → Project** and import `rayyaan-infoserve`.
3. Set **Root Directory** to `frontend`.
4. Add **Environment Variables**:
   - `NEXT_PUBLIC_API_URL` = `https://<your-render-service>.onrender.com/api/v1`
   - `NEXT_PUBLIC_BRAND_NAME` = `Rayyaan Infoserve`
   - `NEXT_PUBLIC_DEMO_MODE` = `false` *(keeps login form clean with zero pre-filled passwords)*
5. Click **Deploy** and copy your Vercel URL (e.g. `https://rayyaan-infoserve.vercel.app`).

---

## Step 4: Connect CORS & CSRF

In **Render → `rayyaan-infoserve-api` → Environment**, replace `https://YOUR-VERCEL-APP.vercel.app` in:
- `CORS_ALLOWED_ORIGINS` = `https://rayyaan-infoserve.vercel.app`
- `CSRF_TRUSTED_ORIGINS` = `https://rayyaan-infoserve.vercel.app,https://*.onrender.com`

Click **Save & Redeploy**. Your live app is ready with HTTPS, PostgreSQL, RBAC, throttling, and auto-deploy on every GitHub push!

---

## Production Checklist (Recommended Next)
- **Persistent Document Storage:** Render's free disk is ephemeral. For production uploads, set `USE_S3_STORAGE=true` with Cloudflare R2, AWS S3, or Backblaze B2 credentials (`AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_STORAGE_BUCKET_NAME`, `AWS_S3_ENDPOINT_URL`).
- **Async Background Jobs (Celery + Redis):** On a paid tier or Docker VPS (`docker compose up -d --build`), set `CELERY_TASK_ALWAYS_EAGER=false` and `REDIS_URL` to enable scheduled nightly AI audits and hourly overdue task reminders.
- **Custom Domain:** Point your domain in Vercel (frontend) and Render (API subdomain like `api.yourdomain.com`).
