# CVTS Service Desk

A simple multi-tenant service desk (ITSM) with three separate areas:

| Area | Who | Route | Can do |
|---|---|---|---|
| **Admin** | `tenant_admin` | `/admin` | Users and roles, customers and contacts, resolver groups, service catalogue (forms, approval, tasks), SLA policies, audit log, plus all agent work |
| **Agent** | `agent`, `group_lead` | `/agent` | Dashboard, ticket queue (filters, assign, triage, SLA clocks, internal notes), service requests (approval, fulfilment checklist). Group leads can also approve requests |
| **Customer** | `requester`, `customer_manager` | `/portal` | Report a problem, ask for things from the catalogue, follow progress, confirm or reopen a resolution. Requesters see their own items; customer managers see their whole organisation |

**Stack:** React (Vite, Tailwind) - FastAPI (Python) - Supabase (Postgres + Auth).

## How access is enforced

* The browser signs in with Supabase Auth and sends the JWT to the API.
* The API verifies the JWT, then reads the user's tenant and roles **from the database** (`tenant_membership`) on every request. Changing a role or deactivating a user takes effect immediately.
* Every endpoint checks the area (`require_admin`, `require_staff`, or customer scoping), and every query is filtered by `tenant_id`. Hiding menu items in the UI is cosmetic; a hand-typed URL or API call gets 403/404.
* Postgres RLS is enabled as a backstop (tenant-scoped read policies); the API connects with a privileged role, so the API checks are the primary control.
* Internal notes never leave the service desk; customers can't see them in any response.
* Approvals: only an administrator or group lead can approve, and never their own request.
* The audit log is append-only.

## Run it locally

Prerequisites: Node 20+, Python 3.11+, Docker (for the Supabase CLI).

```bash
npm install
npx supabase start            # prints API URL, anon key, service key, JWT secret
npx supabase db reset         # applies supabase/migrations + supabase/seed.sql (demo tenant "cvts")

# API
cd apps/api
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
cp .env.example .env          # paste the service key and JWT secret from `supabase start`
python -m scripts.seed_users  # creates the demo logins (below)
uvicorn app.main:app --reload --port 8000

# Web (new terminal, repo root)
cp apps/web/.env.example apps/web/.env     # paste the anon/publishable key
npm run web:dev               # http://localhost:5173
```

Demo logins (password `ChangeMe123!` - delete or change before any real use):

| Email | Area |
|---|---|
| admin@cvts.demo | Admin |
| lead@cvts.demo, agent@cvts.demo, agent2@cvts.demo | Agent (lead can approve) |
| customer@cvts.demo | Customer (Olivia, sees her own items) |
| manager@cvts.demo | Customer manager (sees all of Northstar Health) |

A good first walk-through: sign in as `customer@`, request "Software install"; as `agent@`, send it for approval (note the agent can't approve); as `admin@`, approve; back as `agent@`, start fulfilment, tick the tasks, fulfil and close.

## Tests

```bash
# API: real Postgres with migrations applied (use a scratch DB: tests create throw-away tenants)
cd apps/api && APP_ENV=test pytest

# Screens: drives the real pages against a running API + Supabase Auth with demo users seeded
npm run web:test
```

The API suite covers role separation, tenant isolation, customer-to-customer isolation, the ticket and request workflows (including SLA re-timing, reasons, approval rules and self-approval), user management and lock-out protection. The screen suite signs in as each role and runs a request from submission to closure.

## Deploying

* **Database/Auth:** a hosted Supabase project. Apply `supabase/migrations/*.sql` (`npx supabase db push`). Do **not** run `seed.sql` in production; create your tenant and first administrator instead (insert a `tenant` row, then `python -m scripts.seed_users --admin-only --email you@company.com --password '...'`).
* **API:** any container host (Render, Railway, Fly.io). Env: `DATABASE_URL` (Supabase pooler string, `postgresql+asyncpg://...`), `SUPABASE_URL`, `SUPABASE_SERVICE_KEY`, `SUPABASE_JWT_SECRET`, `APP_CORS_ORIGINS` (your web origin). Start: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`.
* **Web:** Vercel/Netlify/Cloudflare Pages, build `npm run web:build`, output `apps/web/dist`, SPA fallback to `index.html`. Env: `VITE_SUPABASE_URL`, `VITE_SUPABASE_ANON_KEY`, `VITE_API_URL`.
* Keep the service key and JWT secret on the API host only. Never put them in the web app.
* Sessions use Supabase's default storage (localStorage). For session-only storage, pass `auth: { storage: window.sessionStorage }` in `apps/web/src/lib/supabase.js`.

## What is deliberately not built yet

Email notifications, attachments, knowledge base, business-hours/holiday SLA calendars (SLA is 24/7 clock time), SLA tracking for service requests, change management, tenant switching UI (a user belongs to one tenant), per-customer catalogue visibility, break-glass platform admin, and a kanban board view. The data model leaves room for these.

## Layout

```
apps/api/        FastAPI: app/routers, app/services (workflow, SLA), app/models, tests, scripts
apps/web/src/    pages/{admin,agent,customer,shared}, components, state/useAuth, lib/api
supabase/        migrations 0001-0007 and seed.sql
```
