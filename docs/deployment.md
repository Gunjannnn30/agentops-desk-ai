# Deployment Guide (No Docker Required)

## Option A: Render Blueprint (`render.yaml`)
1. Push repository to GitHub (`https://github.com/Gunjannnn30/agentops-desk-ai`).
2. In Render Dashboard → **New** → **Blueprint** → select `agentops-desk-ai`.
3. Render provisions the native Python web service (`agentops-desk-api`) and managed PostgreSQL database (`agentops-desk-db`).
4. Verify `/health` and `/ready`.

> **Render Free Tier Notes:** Free web services spin down after 15 min idle (cold start ~30–50s) and free PostgreSQL expires after 90 days unless upgraded.

## Option B: Railway Native Service (`railway.json`)
1. Connect Railway project with managed PostgreSQL plugin.
2. Deploy `backend/` using native Railpack/Nixpacks Python runtime (`alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT`).
3. Set env vars: `DATABASE_URL`, `APP_ENV=production`, `SESSION_SECRET`, `AI_PROVIDER=demo`, `ALLOWED_ORIGINS`.

## Frontend: Vercel (Next.js)
1. Set Root Directory to `frontend`.
2. Configure server-side environment variable: `BACKEND_API_URL=https://<deployed-backend-url>`.
3. Deploy to production. The `/api/proxy/[...path]` route handler forwards cookies and CSRF tokens securely over same-origin HTTPS.
