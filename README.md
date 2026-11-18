# CVTS Service Desk

A simple multi-tenant service desk (ITSM) with three separate areas, built on
**React (Vite + Tailwind) - FastAPI (Python) - Supabase (Postgres + Auth)**.

| Area | Who (roles) | Route | Can do |
|---|---|---|---|
| **Admin** | `tenant_admin` | `/admin` | Users and roles, customers and contacts, resolver groups, service catalogue (forms, approval rule, fulfilment tasks), SLA policies, audit log, plus all agent work |
| **Agent** | `agent`, `group_lead` | `/agent` | Dashboard, ticket queue (filters, assign, triage, SLA clocks, internal notes), service requests (fulfilment checklist). Group leads can also **approve** requests |
| **Customer** | `requester`, `customer_manager` | `/portal` | Report a problem, request services from the catalogue, follow progress, confirm or reopen a resolution. Requesters see their own items; customer managers see their whole organisation |

---

## Project status (read this first)

**Last updated:** November 2026

| Item | State |
|---|---|
| Existing baseline (API, workflows, SLA, approvals, admin) | Previously reported as 33 passing API tests; not rerun in this merge environment |
| Existing web app | Previously reported as 8 screen tests; not rerun in this merge environment |
| Feature integration | Knowledge base, change management, attachments, configurable priority matrix and password-reset screens ported into source |
| Production database (hosted Supabase) | Migrations 0001-0007 previously applied; new migration 0008 is **not yet applied** |
| First tenant, SLA defaults, first admin | Previously created in production; not rechecked in this task |
| Code on GitHub | Not pushed as part of this task |
| **Deployed to a public host** | **Not verified.** No deployment performed |
| Email notifications | Not built |
| Expanded reporting dashboard | Not ported; existing dashboard retained |
| Real-client pilot | Not started |

See [What is left to do](#what-is-left-to-do) for the prioritised backlog.

---


## Elias feature-branch merge (November 2026)

The feature archive was ported into the current application without replacing
its database-backed authentication, `/admin` / `/agent` / `/portal` route
structure, ticket workflows, service-request workflows, or migrations `0001`
through `0007`.

**Integrated into source code:**

- Knowledge base: tenant-scoped articles, versioned content, draft/review/
  publish/retire workflow, audience filtering, portal browsing and feedback.
- Change management: change details attached to the existing `ticket` record,
  with the agreed simplified workflow `new -> in_progress -> received -> closed`
  and cancellation as a side branch.
- Attachments: private Supabase Storage bucket, 10 MB allow-list, signed download
  URLs, tenant/ticket access checks, API routes, and upload/list UI on ticket detail.
- Priority matrix: tenant-specific impact x urgency mapping, admin screen, and
  integration into ticket create/triage while retaining the original score-based
  fallback for tenants without a saved matrix.
- Password self-service: forgot-password and reset-password screens using the
  existing Supabase Auth client.

**Not integrated:** Elias's replacement authentication, replacement router,
conflicting `0006` / `0007` migrations, its separate `service` table assumption,
and its expanded reporting dashboard. The current dashboard remains intact.

**Verification status:** Python source compilation passed. Full API tests could
not run because `asyncpg` is not installed in the available environment; the web
build was not run because dependencies are not installed. Migration `0008` has
not been applied to the production database. Do not treat the features as
production-verified until the migration, API tests, frontend build, and manual
flows have been checked. See `ELIAS_FEATURE_REVIEW.md`.

---

## How this project came to be (history)

This repository is a merge of three separate pieces of earlier work:

1. **A full-stack baseline**: FastAPI + Supabase + React with incidents, customers and SLA. Its service requests existed only as front-end mock data.
2. **The same baseline plus a mock service-requests UI.** This was the newest, so it became the base.
3. **A front-end-only UI prototype** (demo role picker, mock tickets in `localStorage`). Its ideas were carried over (impact/urgency priority matrix, dashboard, age bands) but its code was not.

What was changed in the merge:

* **Service requests are now real**: catalogue, approval, fulfilment checklist, activity timeline, all in the database and API (migration `0007`).
* **Roles are enforced on the server.** The API reads tenant and roles from the database (`tenant_membership`) on every request instead of trusting claims in the token. Role changes and deactivation take effect immediately.
* **Admin / agent / customer separation** added to both API (`require_admin`, `require_staff`, customer scoping) and UI (route guards, per-area navigation, lazy-loaded screens).
* **Admin tooling that did not exist**: user management, groups, catalogue editor, SLA policies, audit log (migration `0006` for users and groups).
* **Bugs fixed**: the resolve-ticket button failed on first click (stale state); status dropdown offered invalid transitions; SLA was not re-timed when priority changed; cancelled tickets were not excluded from SLA; a Windows-only dependency broke installs on other systems; `.env` files had been included in the source zips.

A fourth set of patches was reviewed and **deliberately not merged**: a "Batch 1/2 cutover" for the UI prototype written against a *different* backend (permission matrix, `X-Active-Role` header, `/me` returning permissions). Ideas taken from it: sign out on a 401, re-check access when the tab regains focus, load only the code for the user's own area. If someone later wants the "Manager workspace" or `X-Active-Role` role-switching, it would have to be ported onto this backend.

---

## How access is enforced

* The browser signs in with Supabase Auth and sends the JWT to the API.
* The API verifies the JWT (ES256 via the project's JWKS endpoint, or HS256 with the JWT secret), then loads the user's tenant and roles from `tenant_membership`.
* Every endpoint checks the user's area, and every query is filtered by `tenant_id`. Hiding menu items is cosmetic: a hand-typed URL or API call gets 403/404.
* Postgres RLS is enabled with tenant-scoped read policies as a backstop. The API connects with a privileged role, so the **API checks are the primary control**.
* Internal notes never leave the service desk.
* Approvals: only `tenant_admin` or `group_lead` can approve, and **never their own request**.
* An administrator cannot remove their own admin access or deactivate themselves, and the last active admin cannot be removed.
* The audit log is append-only.
* A user belongs to **one tenant** (their earliest active membership).

---

## Repository layout

```
apps/api/            FastAPI
  app/routers/       tickets, service_requests, customers, users, groups,
                     catalogue, sla, dashboard, audit_log, auth (/me),
                     knowledge, changes, priority_matrix, attachments
  app/services/      workflow.py (ticket states), sr_workflow.py (request states),
                     sla_engine.py, supabase_admin.py, people.py, contacts.py
  app/models/        SQLAlchemy models
  app/schemas/       Pydantic request/response models
  scripts/           seed_users.py (demo users OR first admin)
  tests/             pytest suite + fake_supabase.py (local stand-in for Supabase Auth)
apps/web/src/
  pages/{admin,agent,customer,shared}/
  components/{layout,ui}/   state/useAuth.jsx   lib/api.js
  test/              vitest screen tests (run against a live API)
supabase/
  migrations/        0001-0007 (see below)
  seed.sql           DEMO DATA, local development only
```

### Migrations

| File | Adds |
|---|---|
| 0001-0005 | Tenancy, customers, tickets, requester portal fields, SLA |
| 0006 | `user_profile`, `resolver_group`, `group_member` |
| 0007 | `catalogue_item`, `service_request` (+ tasks, activities), `tenant_sr_seq`, `next_sr_ref()` |
| 0008 | Knowledge articles/versions/feedback, change details, tenant priority matrix, `received` ticket status, private attachment storage bucket |

Migrations 0006 and 0007 use `gen_random_uuid()`, **not** `uuid_generate_v4()`. On hosted Supabase the `uuid-ossp` functions live in the `extensions` schema and the CLI session cannot see them; the first push failed on this. Keep using `gen_random_uuid()` in new migrations.

---

## Local development

Prerequisites: Node 20+, Python 3.11+ (3.14 works), **Docker Desktop running** (the Supabase CLI needs it).

```powershell
npm install
npx supabase start            # prints API URL, anon key, service key, JWT secret
npx supabase db reset         # applies migrations + seed.sql (DEMO tenant "cvts")

cd apps\api
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
copy .env.example .env        # paste the values printed by `supabase start`
.\.venv\Scripts\python.exe -m scripts.seed_users          # demo logins (local only)
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000

# new terminal, repo root
copy apps\web\.env.example apps\web\.env
npm run web:dev               # http://localhost:5173
```

Tip: call the virtualenv's Python directly (`.\.venv\Scripts\python.exe ...`) instead of relying on `activate`; it avoids picking up another project's environment.

### Demo logins: LOCAL DEVELOPMENT ONLY

`seed_users.py` (without `--admin-only`) creates these accounts, all with the **published** password `ChangeMe123!`:

`admin@cvts.demo`, `lead@cvts.demo`, `agent@cvts.demo`, `agent2@cvts.demo`, `customer@cvts.demo`, `manager@cvts.demo`.

> **Never run `seed_users.py` without `--admin-only`, and never load `seed.sql`, against production.** They exist only on a local database. The production system has only the accounts created in the Users screen.

### Tests

```powershell
# API: needs a Postgres with migrations applied. Use a scratch DB, not production:
# tests create throw-away tenants and the append-only audit table means cleanup is best effort.
cd apps\api
$env:APP_ENV="test"; .\.venv\Scripts\python.exe -m pytest

# Screens: drive the real pages against a running API with demo users seeded (local only)
npm run web:test
```

The API tests cover role separation, tenant isolation, customer-to-customer isolation, ticket and request workflows (reasons, SLA re-timing, approval rules, self-approval), user management and admin lock-out protection. The test harness replaces Supabase Auth with `tests/fake_supabase.py`; they have **not** been wired into CI yet.

---

## Production setup: what was actually done

Record of the first production setup, so it can be repeated or audited.

1. **Separate Supabase project** for this system (the organisation has another Supabase project for an unrelated system; do not share a database).
2. **Schema check:** queried `information_schema.columns` on the empty-ish project. Tables from migrations 0001-0005 already existed and matched the code exactly; 0006/0007 were missing.
3. **Applied migrations:** `npx supabase link --project-ref <ref>` then `npx supabase db push`. The first attempt failed on `uuid_generate_v4()` (see Migrations); fixed and re-pushed.
4. **Created the tenant and default SLA policies** in the Supabase SQL Editor:
   ```sql
   with t as (
     insert into public.tenant (slug, name, status, time_zone)
     values ('cvts', 'CVTS', 'active', 'Africa/Johannesburg')
     returning tenant_id
   )
   insert into public.sla_policy (tenant_id, name, priority, response_minutes, resolution_minutes)
   select t.tenant_id, v.name, v.priority, v.resp, v.reso
   from t, (values
     ('Default',          null,     480, 4320),
     ('Urgent incidents', 'urgent',  30,  240),
     ('High priority',    'high',   120,  480),
     ('Normal priority',  'normal', 480, 2880),
     ('Low priority',     'low',   1440, 7200)
   ) as v(name, priority, resp, reso);
   ```
   These targets are placeholders (minutes, 24/7 clock).
5. **Created the first administrator:**
   `python -m scripts.seed_users --admin-only --email <email> --password <password> --name <name>`
6. **Configured `apps/api/.env`** (never commit; see variables below) and `apps/web/.env`.
7. **Signed in as admin and configured the system in the UI:** groups, two catalogue services (Software install - needs approval; Password reset - no approval), a customer and contact, a group lead, an agent and a customer login. A request was run end to end (customer submits, agent sends for approval, group lead approves, agent fulfils and closes) and a ticket was raised and worked. All worked.

### Environment variables

**API (`apps/api/.env`, or host environment variables):**

| Variable | Notes |
|---|---|
| `DATABASE_URL` | `postgresql+asyncpg://postgres.<ref>:<password>@<pooler-host>:5432/postgres`. Use the **Session pooler** (port 5432) from *Connect*, not the Transaction pooler (6543), which the async driver does not work with. Use a password without `@ # / :` characters or percent-encode them. |
| `SUPABASE_URL` | `https://<ref>.supabase.co` |
| `SUPABASE_SERVICE_KEY` | Secret / service-role key. **API host only.** |
| `SUPABASE_JWT_SECRET` | Legacy JWT secret if the project shows one; otherwise any non-empty value (tokens are then verified via JWKS). |
| `APP_CORS_ORIGINS` | Comma-separated web origins, e.g. `https://desk.example.com` |
| `APP_ENV` | `local` / `production` (`test` makes the DB pool single-use for pytest) |

**Web (`apps/web/.env`):** `VITE_SUPABASE_URL`, `VITE_SUPABASE_ANON_KEY` (publishable key only, never the secret key), `VITE_API_URL`.

### Gotchas met along the way

* `supabase start` fails with "failed to connect to the docker API" if Docker Desktop is not running.
* If `pip install -e .` says there is no `pyproject.toml`, you are in the repo root: the API is in `apps/api`.
* `getaddrinfo failed` from the seed script means `DATABASE_URL` still contained the `<pooler-host>` placeholder (or the IPv6-only direct host, or a password with special characters).
* `db push` runs each migration in one transaction; a failed migration leaves nothing behind.
* In `seed_users.py`, "auth user ... exists (password reset)" is normal on a second run.
* Passwords were pasted into chat during setup. **Treat any password that appeared in a chat or command history as compromised and change it** (Admin -> Users -> key icon).

---

## Before real clients use it (checklist)

- [ ] Change the admin password to a long unique one (any password shared in chat is burned)
- [ ] Supabase: **Authentication -> Sign In / Providers -> turn off "Allow new users to sign up"**
- [ ] Review SLA targets (Admin -> SLA policies) against what is actually promised to clients
- [ ] Remove test customers, users and tickets, or accept they appear in dashboards
- [ ] Deploy API and web over HTTPS (below), set `APP_CORS_ORIGINS` to the web origin
- [ ] Enable Supabase backups and **test one restore**
- [ ] Check git history for committed secrets: `git log --all --oneline -- "*.env"`; rotate anything real
- [ ] Keep the GitHub repo private

### Deployment plan (not done yet)

* **API:** a container/Python host (Render, Railway or Fly.io). Start command `uvicorn app.main:app --host 0.0.0.0 --port $PORT`, install with `pip install .`. Set the API environment variables above.
* **Web:** Vercel, Netlify or Cloudflare Pages. Build `npm run web:build`, output `apps/web/dist`, SPA fallback to `index.html`. Set the three `VITE_` variables, with `VITE_API_URL` pointing at the hosted API.
* **Domains:** e.g. `desk.<domain>` (web) and `api.<domain>` (API), both HTTPS.
* Keep the service key and JWT secret on the API host only.
* Sessions use Supabase's default storage (localStorage). For session-only storage, pass `auth: { storage: window.sessionStorage }` in `apps/web/src/lib/supabase.js`.

---

## What is left to do

Ordered by importance for real use.

### 1. Needed for a safe launch
1. **Deploy** API and web (above) and add basic uptime monitoring and error alerts.
2. **Email notifications** (new ticket, agent reply, resolved, approval requested, request decided). Currently nobody is told anything; people must check the portal. Suggested: a background worker or API task plus a transactional email provider (Resend/Postmark), with a per-user opt-out.
3. **Verify password self-service:** forgot/reset screens are now integrated with Supabase Auth; configure and test the Supabase recovery redirect URL and email template.
4. **CI:** run the API tests (Postgres service container) and the web build on every push.
5. **Production seed script:** a safe alternative to `seed.sql` (default SLA policies, no fake data).

### 2. Important soon after
6. **Verify attachments:** API, private Storage bucket and ticket-detail upload/list/download UI are integrated. Apply migration 0008, create/check the private bucket, and test tenant and ticket ownership plus allowed file types and size limits.
7. **Business-hours and holiday SLA calendars.** SLA currently runs on 24/7 clock time, so a Friday-night ticket looks overdue by Monday. Needs per-tenant working hours, holidays and pause rules (waiting on requester).
8. **SLA for service requests.** Only tickets have SLA clocks; requests have none.
9. **Deactivation also at the Auth level.** Deactivating a user removes API access (403) but the Supabase Auth account still exists and can sign in. Consider banning the auth user too.
10. **Inactive customers are not enforced.** Setting a customer to `inactive` does not stop their users raising tickets.
11. **Dashboard performance.** `routers/dashboard.py` computes in Python over all tickets; move to SQL views if volume grows beyond a few thousand rows.

### 3. Product features not built
12. Knowledge base enhancements: article-to-ticket linking, review-date reminders, images/attachments in articles, and separate author/approver roles.
13. Change management enhancements: assessment/approval, scheduling conflict checks, change classes, and post-implementation review.
14. Per-customer catalogue visibility and per-customer approvers.
15. Customer-facing branding and multi-tenant provisioning UI; a tenant switcher (a user currently belongs to one tenant).
16. Break-glass access for a platform administrator (role `platform_admin` exists but has no UI).
17. Kanban board view of tickets, and CSV export/report pages beyond the dashboard.
18. Email-to-ticket intake.
19. Service-scoped SLA policies (`sla_policy.service_id` is reserved but unused).
20. Notification and UI polish: pagination on long lists, bulk actions, saved filters.

### Known limitations to keep in mind
* Ticket list endpoints cap results (500 by default) and have no paging.
* The ticket "customer" type restrictions: customers can only raise incidents; requests go through the catalogue.
* Editing a catalogue service saves a new version; requests already submitted keep the answers they were given.
* `tests/fake_supabase.py` stores passwords in plain text and is for local testing only.

---

## Quick reference: who can do what

| Action | Customer (requester) | Customer manager | Agent | Group lead | Admin |
|---|---|---|---|---|---|
| Raise ticket / request | yes | yes | yes (for a contact) | yes | yes |
| See own tickets and requests | yes | yes (whole organisation) | all | all | all |
| See internal notes | no | no | yes | yes | yes |
| Assign, triage, change priority | no | no | yes | yes | yes |
| Confirm or reopen a resolved ticket | yes | yes | n/a | n/a | n/a |
| Approve / reject a request | no | no | **no** | yes (not own) | yes (not own) |
| Fulfil requests (tasks) | no | no | yes | yes | yes |
| Manage users, customers, groups, catalogue, SLA | no | no | read only | read only | yes |
| Audit log | no | no | no | no | yes |


## Elias feature integration — November 2026

The Elias feature branch has been selectively integrated while preserving the
existing CVTS application architecture and database-backed tenant membership
checks.

Integrated feature areas:
- Knowledge base: versioned articles, draft/review/publish/retire workflow,
  audience controls, customer portal browsing and feedback.
- Change management: change records use the existing ticket table and the
  simplified `new -> in_progress -> received -> closed` workflow.
- Ticket attachments: private Supabase Storage, tenant/ticket access checks,
  signed downloads and a 10 MB MIME allow-list.
- Tenant-configurable impact/urgency priority matrix, with the existing score
  mapping retained as the fallback.
- Manager reports: period, customer, resolver group and service filters,
  operational/SLA/knowledge metrics, and filtered CSV export.
- Tenant-owned services: administrators can create, edit and deactivate
  services; tickets can be classified against an active service.
- Password recovery pages use Supabase Auth's recovery flow.

New forward-only migrations:
- `0008_knowledge_changes_priority.sql`
- `0009_services_dashboard.sql`

Do not replace the existing migrations `0001-0007` with Elias's conflicting
migration files. Apply migrations `0008` and `0009` only after backup and
testing against a development Supabase database. The new migration files have
not been applied to production as part of this work.

Audit events cover ticket and service-request state changes, assignments,
triage/classification, service administration, catalogue/customer/user/group/
SLA changes, knowledge article lifecycle and feedback, change lifecycle,
priority-matrix changes, and attachment operations. Ticket replies/notes and
service-request comments also remain in their respective activity timelines;
the audit event stores the activity kind and parent reference rather than
copying the comment body.

Verification status for this integration:
- Python syntax compilation: passed.
- Backend test suite: not run; test collection stops because `asyncpg` is not
  installed in the current environment.
- Frontend production build: not run; dependencies could not be installed in
  the available offline/time-limited environment. The installed Node version
  is below some package engine requirements.
- Database migrations and workflows: not run against a live or disposable
  Supabase database.
- GitHub push and deployment: not performed.
