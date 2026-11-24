# CVTS Service Desk

A multi-tenant IT Service Management (ITSM) application for managing incidents, service requests, change records, knowledge articles, attachments, service-level targets and operational reporting.

**Repository:** `TeamCVTS/cvts-service-desk`  
**Primary branch:** `main`  
**Stack:** React + Vite, FastAPI, PostgreSQL, Supabase Auth and Supabase Storage  
**Documentation:** [System specification](docs/SYSTEM_SPECIFICATION.md) · [AI developer context](AI_CONTEXT.md)

> **Project status — 18 November 2026:** The integrated source code has been pushed to GitHub. Migrations `0001`–`0009` have been applied to the designated hosted Supabase project. The application has been run locally, but a fresh full test run, production frontend build, complete regression pass, public deployment and real-client pilot have not yet been confirmed. Do not interpret a successful Git push or applied migration as proof of production readiness.

---

## 1. What the system provides

The application has three role-based work areas:

| Area | Route | Main users | Main responsibilities |
|---|---|---|---|
| Administration | `/admin` | `tenant_admin` | Manage users, customers, contacts, resolver groups, catalogue, SLA policies, priority matrix and audit records; access staff workflows |
| Agent workspace | `/agent` | `agent`, `group_lead` | Work ticket queues, triage and assign tickets, communicate with customers, manage service requests, fulfil tasks, manage change records and work with knowledge content |
| Customer portal | `/portal` | `requester`, `customer_manager` | Submit incidents and service requests, view permitted records, follow progress, reply, and confirm or reopen resolved tickets |

The API, not the frontend, is the authority for authentication, tenant isolation and permissions.

## 2. Implemented functionality

The following capabilities are present in the integrated source code. Their presence does not mean every end-to-end scenario has been freshly regression-tested.

### Identity, access and tenancy
- Supabase Authentication sign-in and JWT verification by the API.
- Database-backed tenant membership and role resolution.
- Separate admin, agent and customer route areas.
- Server-side permission checks and tenant-scoped data access.
- User activation/deactivation checks at API access time.
- Password recovery/reset screens and change-password entry point are integrated; Supabase redirect and email-provider configuration must be verified per environment.

### Ticket and incident management
- Create tickets from permitted staff and customer workflows.
- Ticket queues, filtering, assignment, triage and priority handling.
- Impact/urgency-to-priority mapping, including tenant-configurable priority matrix.
- Resolver group routing and transfer history with required reasons.
- Status transitions and required reasons for applicable waiting/cancellation states.
- Public customer replies separated from internal notes.
- Resolution summary, customer confirmation and reopening.
- Ticket activity/history and SLA information.
- Transactional email notifications for ticket creation, public replies, assignment, group routing and resolution (excluding internal notes), configurable via `EMAIL_PROVIDER` (`disabled`, `log`, `smtp` or `resend`).


### Service catalogue and service requests
- Catalogue items with configurable form fields and fulfilment tasks.
- Draft, published and retired catalogue states.
- Versioned catalogue content; submitted requests retain their submitted answers/version context.
- Customer portal service-request submission.
- Approval/rejection with comments and decision history.
- Fulfilment checklist, task completion and request activity history.
- Cancellation/rejection reasons and server-side prevention of fulfilment after rejection.
- Transactional email notifications for request submission, approval prompts and approval/rejection decisions.


### Knowledge management
- Knowledge article authoring and revision/version handling.
- Draft, review, publish and retire lifecycle.
- Audience visibility and customer portal browsing/reading.
- Article feedback.
- Server-side checks are required for publication and article visibility; do not rely on frontend filtering.

### Change management
- Change records associated with tickets.
- Change detail data and the implemented simplified workflow.
- Current workflow is intentionally limited; full change assessment, approval, scheduling-conflict management and post-implementation review remain future work.

### Attachments
- Ticket attachment API and UI integration.
- Private Supabase Storage bucket design (`ticket-attachments`).
- Restricted file types and size handling, visibility controls, authorization checks and short-lived signed downloads.
- Verify the bucket and its settings in each Supabase environment. Malware/virus scanning is not implemented.

### Dashboard and reporting
- Dashboard summary endpoint and agent/admin dashboard integration.
- Ticket volume, SLA, age-band and workload summaries.
- Dashboard filtering and additional operational metrics, including change and knowledge summaries where supported by the current API response.
- CSV export capability where exposed by the current reporting UI/API.
- The dashboard should be treated as operational reporting, not a fully reconciled management information system until metrics are tested against known ticket samples.

### Audit and workflows
- Audit trail for important administrative and workflow actions.
- Server-owned ticket and service-request state transitions.
- Workflow state and allowed-next-action information should come from the API.

## 3. Technology and prerequisites

Install the following before development:

| Requirement | Recommended baseline | Purpose |
|---|---|---|
| Git | Current stable version | Clone, branch and version control |
| Node.js | 20 LTS or newer compatible LTS | Vite frontend and root npm scripts |
| npm | Version bundled with Node.js | Install frontend dependencies |
| Python | 3.11 or newer; use the version supported by `apps/api/pyproject.toml` | FastAPI backend |
| Docker Desktop | Required for local Supabase stack | Local Postgres, Auth and Storage services |
| Supabase CLI | Use through `npx supabase` or the project-pinned version | Local Supabase and migrations |
| Code editor | VS Code recommended | Development |
| Browser | Current Chrome, Edge or Firefox | Frontend testing |

You also need access to a Supabase project for hosted development. Obtain its URL, publishable/anon key, database connection string and API-only service key from the project administrator. Never commit credentials.

**Use the repository's lockfiles and manifests as the source of truth.** Do not globally install arbitrary versions of React, Vite, FastAPI, SQLAlchemy or other libraries. `npm install` and `pip install -e ".[dev]"` install the declared dependencies.

## 4. Repository structure

The repository is a monorepo. The important locations are:

```text
CVTS-Service-Desk/
├── apps/
│   ├── api/
│   │   ├── app/
│   │   │   ├── routers/       # HTTP endpoints
│   │   │   ├── services/      # Business rules and workflows
│   │   │   ├── models/        # Database models
│   │   │   ├── schemas/       # Request/response validation
│   │   │   └── ...
│   │   ├── scripts/           # Controlled setup/admin scripts
│   │   ├── tests/             # Backend tests
│   │   └── pyproject.toml     # Python dependencies and tooling
│   └── web/
│       ├── src/
│       │   ├── pages/         # Admin, agent, customer/portal screens
│       │   ├── components/    # Shared layout and UI
│       │   ├── state/         # Authentication/application state
│       │   └── lib/           # API client and shared helpers
│       └── ...
├── supabase/
│   ├── migrations/            # Ordered database migrations
│   └── seed.sql               # Local/demo data only, if present
├── package.json               # Root scripts and frontend workspace setup
├── package-lock.json          # Locked npm dependency tree
├── README.md
├── AI_CONTEXT.md
└── docs/
    └── SYSTEM_SPECIFICATION.md
```

Some filenames and subfolders may evolve. Inspect the current repository rather than creating duplicate modules based on this overview.

## 5. Get the project running locally

### 5.1 Clone and install root dependencies

```powershell
git clone https://github.com/TeamCVTS/cvts-service-desk.git
cd cvts-service-desk

node --version
npm --version
python --version
git status

npm install
```

Use the `main` branch unless the project owner specifies another branch.

### 5.2 Start local Supabase

Make sure Docker Desktop is running, then from the repository root:

```powershell
npx supabase start
```

The CLI prints local Supabase credentials and service URLs. Keep these local values private.

For a **new disposable local database only**, apply the migrations and local seed data:

```powershell
npx supabase db reset
```

This command resets the local Supabase database and reapplies the repository migrations and seed script. It deletes local database contents. **Never run `supabase db reset` against a hosted/production project.**

If you do not want to run Docker/local Supabase, use an approved development Supabase project and configure the API and web environment files for that project. Do not use production data for development or tests.

### 5.3 Configure the API

Open a new PowerShell terminal:

```powershell
cd cvts-service-desk\apps\api

py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
```

If the repository's `pyproject.toml` requires a different supported Python version, use that version instead of `3.11`.

Create the API environment file from the checked-in example:

```powershell
Copy-Item .env.example .env
```

If `.env.example` is not present in the current branch, inspect the API settings/configuration code and ask the maintainer for the required variable names. Do not invent values or copy production secrets into a developer machine.

The API configuration normally requires:

| Variable                                                                  | Purpose                                                                                                    |
| ------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------- |
| `DATABASE_URL`                                                            | PostgreSQL connection string using the async SQLAlchemy/asyncpg driver                                     |
| `SUPABASE_URL`                                                            | Supabase project URL                                                                                       |
| `SUPABASE_SERVICE_KEY`                                                    | Supabase service-role/secret key; API server only                                                          |
| `SUPABASE_JWT_SECRET`                                                     | JWT verification fallback/configuration where required by the application                                  |
| `APP_CORS_ORIGINS`                                                        | Comma-separated allowed frontend origins                                                                   |
| `APP_ENV`                                                                 | Environment selector such as `local`, `test` or `production`                                               |
| `APP_WEB_URL`                                                             | Frontend base URL used for portal/agent links inside notification emails (default `http://localhost:5173`) |
| `EMAIL_PROVIDER`                                                          | Email transport: `disabled` (default), `log`, `smtp` or `resend`                                           |
| `EMAIL_FROM`                                                              | Sender display name and email address                                                                      |
| `EMAIL_API_KEY`                                                           | API key when `EMAIL_PROVIDER=resend`                                                                       |
| `SMTP_HOST`,`SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_USE_TLS` | SMTP server settings when `EMAIL_PROVIDER=smtp`                                                            |

For hosted Supabase, use the database connection option compatible with the async driver. Follow the repository's current configuration and Supabase connection guidance; do not assume a pooler mode or host value.

Start the API from `apps/api`:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

API base URL: `http://127.0.0.1:8000`  
Interactive API documentation, if enabled: `http://127.0.0.1:8000/docs`

### 5.4 Configure and start the web app

Open another terminal at the repository root:

```powershell
Copy-Item apps\web\.env.example apps\web\.env
```

Set the values required by the web application:

| Variable | Purpose |
|---|---|
| `VITE_SUPABASE_URL` | Same development Supabase project URL |
| `VITE_SUPABASE_ANON_KEY` | Supabase publishable/anon key only |
| `VITE_API_URL` | API base URL, for local development normally `http://127.0.0.1:8000` |

Start the frontend:

```powershell
npm run web:dev
```

Open the local URL printed by Vite (normally `http://localhost:5173`).

**Never put `SUPABASE_SERVICE_KEY`, a database password or JWT signing secret in a `VITE_` variable.** Vite variables are included in the browser bundle.

### 5.5 Local users

Use the repository's current local-only user seeding instructions, if provided under `apps/api/scripts/` or the README history. Demo accounts and passwords must be treated as local-only credentials.

Do not assume that demo accounts exist in a hosted Supabase project. Create test users in a disposable development environment. Never run demo seeding against production.

## 6. Tests and build checks

Run checks from the repository root or the relevant app directory as shown.

### Backend tests

```powershell
cd apps\api
$env:APP_ENV = "test"
.\.venv\Scripts\python.exe -m pytest
```

Use a disposable test database with the required migrations. Do not run destructive test setup against production.

### Frontend tests

From the repository root:

```powershell
npm run web:test
```

Check the current `package.json` scripts if a script name differs. The screen tests may require the API and a test identity/data setup.

### Frontend production build

```powershell
npm run web:build
```

### Completion evidence

For a release candidate, record:
- Exact commit hash tested.
- Python and Node versions.
- Migration status.
- Backend test result.
- Frontend test result.
- Frontend build result.
- Manual test scenarios completed.
- Known failures and deferred items.

A successful dev-server startup is not a substitute for these checks.

## 7. Database migrations

The current repository's integrated migration sequence is `0001` through `0009`. The two latest integrated migrations are:

- `0008_knowledge_changes_priority.sql`
- `0009_services_dashboard.sql`

The designated hosted Service Desk Supabase project was linked and migrations `0001`–`0009` were successfully applied on 18 November 2026. The project is separate from other CVTS Supabase projects. Confirm the selected project before any database operation.

For a hosted environment, inspect migration status and database schema first. Use:

```powershell
npx supabase migration list --linked
npx supabase db push --linked
```

Only run these after confirming the CLI is linked to the intended project and reviewing the pending migration files. Never use `db reset` on a hosted database. Never edit a migration that has already been applied; add a new numbered migration instead.

New SQL should use `gen_random_uuid()` rather than relying on `uuid_generate_v4()` unless the database environment explicitly guarantees the extension/schema.

## 8. Current completion and outstanding work

### Implemented in source

- [x] Multi-area React application (admin, agent and customer portal).
- [x] FastAPI backend and Supabase/PostgreSQL persistence.
- [x] Supabase sign-in and API JWT verification.
- [x] Database-backed membership/role resolution.
- [x] Tenant-scoped access checks in the API.
- [x] Ticket/incident workflow and activity history.
- [x] Resolver groups, assignment, transfer and triage.
- [x] Service catalogue and service-request workflow.
- [x] Request approval and fulfilment tasks.
- [x] SLA policies and ticket SLA calculations.
- [x] Tenant-configurable impact/urgency priority matrix.
- [x] Knowledge article lifecycle and portal reading.
- [x] Ticket attachments and private storage integration.
- [x] Change detail/workflow integration.
- [x] Password recovery/reset UI integration.
- [x] Dashboard summary/filter integration and reporting features.
- [x] Audit trail and administrative screens.
- [x] Fixes for the knowledge article route parameter, dashboard summary endpoint and agent dashboard response-shape integration.
- [x] Transactional email notifications for ticket creation, public replies, assignment, group routing, resolution, service-request submission and approval decisions (verified locally with Mailpit and automated unit/integration tests).


### Database and repository state

- [x] Migrations `0001`–`0009` present in the integrated project history.
- [x] Migrations `0001`–`0009` applied to the designated hosted Supabase project on 18 November 2026.
- [x] Integrated changes pushed to `TeamCVTS/cvts-service-desk`, branch `main`.
- [ ] Re-run all tests on the latest pushed commit and record the results.
- [ ] Run and pass the frontend production build on the latest commit.
- [ ] Complete a manual regression pass against the designated development/test environment.

### Not yet confirmed or not implemented

**Release and operations**
- [ ] Deploy API and frontend to approved hosting with HTTPS.
- [ ] Configure production environment variables, CORS and Supabase Auth redirect URLs.
- [ ] Configure and verify transactional email delivery for application notifications.
- [ ] Configure monitoring, structured logs and error alerts.
- [ ] Enable backups and perform a documented restore test.
- [ ] Add CI to run backend tests, frontend tests and frontend build on pull requests/pushes.
- [ ] Complete a security review and production readiness sign-off.
- [ ] Run a real-client pilot and collect acceptance evidence.

**Functional improvements**
- [x] Email notifications for ticket creation/replies/resolution, approval requests and decisions. ✅ 2026-11-24
- [ ] Email-to-ticket intake.
- [ ] Business-hours, holiday and pause-aware SLA calendars; current SLA behaviour is 24/7.
- [ ] SLA warning thresholds and automated escalation/overdue queue handling.
- [ ] SLA targets for service requests.
- [ ] Full change assessment, approval, scheduling-conflict checks and post-implementation review.
- [ ] Link knowledge articles to tickets and suggest articles during ticket submission.
- [ ] Per-customer catalogue eligibility and approver configuration.
- [ ] Dedicated sites management screen and improved customer search/detail views.
- [ ] Saved queue views, bulk actions, kanban view and additional ticket filters.
- [ ] Pagination for large lists.
- [ ] MFA enforcement for administrators.
- [ ] Stronger lifecycle handling for deactivated Supabase Auth users and inactive customers.
- [ ] Malware/virus scanning for uploaded attachments.
- [ ] Dashboard query optimisation for larger datasets and reconciliation of metrics against agreed definitions.
- [ ] Tenant provisioning/switching and configurable permission matrix, if confirmed as product requirements.

The complete requirement-by-requirement status and acceptance criteria are in [docs/SYSTEM_SPECIFICATION.md](docs/SYSTEM_SPECIFICATION.md).

## 9. Production safety rules

1. Never commit `.env` files, database passwords, Supabase service keys, JWT secrets or private tokens.
2. The Supabase service key belongs on the API server only. The browser receives only the publishable/anon key.
3. Never run `supabase db reset` against a hosted environment.
4. Never run local demo seed scripts against production.
5. Never bypass API permission checks by trusting frontend role state or JWT role claims.
6. Every data query and object lookup must be tenant-scoped and permission-checked.
7. Internal notes and internal attachments must never be exposed to customers.
8. Use new migrations for schema changes; do not rewrite migrations already applied to shared databases.
9. Do not force-push shared `main` or overwrite another developer's work.
10. Test with disposable data before applying schema or workflow changes to production.

## 10. Contribution workflow

1. Pull the latest `main`.
2. Create a feature branch.
3. Read `AI_CONTEXT.md` and the relevant section of the system specification.
4. Inspect the existing router, service, schema/model, frontend page and tests before editing.
5. Implement the smallest compatible change.
6. Add or update backend/frontend tests.
7. Add a new migration if the schema changes.
8. Run relevant tests and build checks.
9. Update this README and the specification when behaviour or status changes.
10. Open a pull request with summary, migration notes, test evidence and known limitations.

Do not mark a feature complete until its end-to-end flow, permissions, tenant isolation, persistence and failure cases have been verified.
