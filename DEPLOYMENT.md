# CVTS Service Desk - Free hosting checklist

Web: Vercel (static build). API: Render (free web service, Docker).
Database/Auth/Storage: existing Supabase project (migrations 0001-0009 already applied).

Never paste real keys into chat, commits or `render.yaml`. Enter them only in the host dashboards.

## 0. Add these files to the repo and push to `main`
- `render.yaml` (repo root)
- `vercel.json` (repo root)
- `apps/api/Dockerfile`, `apps/api/.dockerignore`

## 1. Gather values from Supabase (dashboard)
- Project URL -> `SUPABASE_URL`
- Publishable (anon) key -> `VITE_SUPABASE_ANON_KEY` (web only)
- Service-role key -> `SUPABASE_SERVICE_KEY` (API only, never `VITE_`)
- JWT secret -> `SUPABASE_JWT_SECRET` (API only)
- Connect -> **Session pooler** connection string (port 5432, user `postgres.<project-ref>`).
  Convert the scheme to `postgresql+asyncpg://` and URL-encode special characters in the password.
  Use the session pooler, not the transaction pooler (6543): the code does not disable asyncpg's
  prepared-statement cache, which the transaction pooler needs. Render's free tier also has no
  IPv6, so the direct connection string may not work.

## 2. Deploy the API on Render
1. Render -> New -> Blueprint -> pick the GitHub repo. It reads `render.yaml`.
2. Fill the prompted variables:
   - `APP_CORS_ORIGINS` and `APP_WEB_URL`: put a placeholder now (e.g. `https://example.com`), fix in step 4.
   - `DATABASE_URL`, `SUPABASE_URL`, `SUPABASE_SERVICE_KEY`, `SUPABASE_JWT_SECRET`
   - `EMAIL_FROM` (a sender on a domain verified in Resend), `EMAIL_API_KEY` (Resend key)
3. After the deploy, open `https://<service>.onrender.com/health` -> expect `{"status":"ok","env":"production"}`.
   Interactive docs are at `/docs`.

## 3. Deploy the web app on Vercel
1. Vercel -> Add New -> Project -> import the repo. Leave Root Directory as the repo root
   (`vercel.json` sets build command and output folder).
2. Environment variables (Production):
   - `VITE_SUPABASE_URL` = Supabase project URL
   - `VITE_SUPABASE_ANON_KEY` = publishable key
   - `VITE_API_URL` = `https://<service>.onrender.com` (no trailing slash)
3. Deploy. Note: `VITE_*` values are baked in at build time - after changing one, redeploy.

## 4. Wire the two together
1. Render -> set `APP_CORS_ORIGINS` and `APP_WEB_URL` to the exact Vercel URL (no trailing slash). Redeploy.
2. Supabase -> Authentication -> URL Configuration: set Site URL to the Vercel URL and add
   `https://<vercel-url>/**` to Redirect URLs (needed for password reset links).

## 5. Keep the free API awake (cron)
Render's free service sleeps after 15 minutes idle. Use a free scheduler such as cron-job.org
or UptimeRobot to `GET https://<service>.onrender.com/health` **every 10 minutes**
(not exactly 15 - that can race the idle timer).
- One free service running 24/7 is about 720 of the 750 free hours/month. Don't add a second
  free service in the same Render workspace or the hours run out.
- `/health` does not touch the database. Supabase free projects pause after about a week of
  inactivity; real usage normally prevents this, otherwise add a tiny DB-checking endpoint (optional,
  see below) and ping that instead.

## 6. Smoke test (record the results honestly)
- Sign in at `/admin`, `/agent`, `/portal` with seeded users.
- Create a ticket as a requester -> confirm the email arrives (Resend dashboard shows delivery).
- Open a deep link (e.g. `/portal/knowledge/<id>`) and refresh - must not 404.
- Request password reset -> link must open the Vercel URL, not localhost.
- Upload and download an attachment.

## Notes / things to verify
- If the repo is private and owned by the `TeamCVTS` GitHub organisation, check that Vercel's
  free (Hobby) plan can import it; if not, deploy from a personal repo or with the Vercel CLI.
- Not yet run in this sandbox: backend tests, frontend tests, production build. Run
  `npm run api:test` and `npm run web:build` locally before relying on a deploy.
- Optional `/health/db` endpoint (needs your approval; add to `app/main.py`):

```python
from sqlalchemy import text
from app.db import SessionLocal

@app.get("/health/db", tags=["meta"])
async def health_db() -> dict:
    async with SessionLocal() as session:
        await session.execute(text("select 1"))
    return {"status": "ok"}
```
