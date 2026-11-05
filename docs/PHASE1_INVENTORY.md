# Phase 1 – Inspection and Consolidation Map

Status: **inspection complete; clean root scaffolded; no functionality built or tested yet.**

## 1. What each input contains

| Input | What it really is | Verdict |
|---|---|---|
| `cvts-service-desk (2) 1.zip` (A) | FastAPI + SQLAlchemy(async) API, Supabase migrations 0001–0005, seed, React 19/Vite/Tailwind 4 web app with agent ticket pages, requester portal, customers admin | **Base of the consolidated project** |
| `cvts-service-desk-with-service-requests.zip` (C) | Byte-identical to A for API and migrations. Adds a service-request UI backed **only** by an in-memory React reducer and `mock/serviceRequests.js` | UI reference only; mock layer is replaced, not copied |
| `CVTS-Service-Desk (2).zip` (B) | Standalone Vite prototype: five large JSX files (AppLayout 70 KB, WorkspaceScreens 73 KB, TicketDetail, TicketList, TicketFilterSidebar). No router, no auth, no API; data from `loadTickets()` and hard-coded `ASSIGNEES` / `GROUPS` (Support, Refunds, Logistics, Sales) | Layout and UX reference. Needs decomposition and API wiring |
| `Service_Desk_ITSM_Product_Specification` (docx) | v0.2 spec: roles, workflows, SLA rules, logical schema, acceptance scenarios | Governing requirements |

Archives were ~97–128 MB only because they contained `node_modules` / `.venv`; excluded.

## 2. Existing backend: what is retained

Retained as-is for now: `config.py`, `db.py`, `audit.py` (append-only writer), `models/*`, `schemas/*`, `services/contacts.py`, `services/workflow.py`, `routers/auth.py`, `routers/customers.py`, `routers/tickets.py`, migrations 0001–0005, `seed.sql`.

## 3. Defects and gaps found in the existing code (must be fixed before any "production-ready" claim)

**Security / permissions**
1. **Fail-open access.** In `routers/tickets.py`, `_is_requester_only()` is true only for users holding `requester` and no agent role. A user whose only role is `customer_manager` (or any unrecognised role) is treated as an agent and can list/read **every ticket in the tenant**, including internal notes.
2. **No group scoping.** Every agent/group_lead sees all tickets in the tenant. Spec §2/§4 and the brief require access limited to group memberships. There is no `resolver_group` table at all; `ticket.group_id` is a bare uuid with no FK.
3. **Roles come from the JWT only.** `auth.py` trusts `app_metadata.roles`/`tenant_id` and never checks `tenant_membership` or `is_active`. A deactivated user keeps access until token expiry; role changes do not take effect.
4. **`GET /customers` is open to any tenant user**, including requesters, exposing every customer organisation (cross-customer disclosure).
5. **`assign` does not validate the assignee** (any uuid is accepted; no membership/tenant check). Requester roles on `PATCH /assignee` are blocked, but group rules are absent.
6. **Internal notes**: agents can see them (correct), but the same fail-open rule in item 1 exposes them to non-requester roles.
7. `platform_admin` is treated as a normal tenant role; the spec requires platform vs tenant administration to be distinct, with audited exceptional access.
8. Attachments exist only as a table; there is no upload/download endpoint or access check.

**Data integrity / workflow**
9. Reopening (`in_progress` from `resolved`/`closed`) sets `resolved_at = None`, **erasing the original resolution evidence** that spec §8 and acceptance test "reopened ticket retains prior resolution evidence" require. Reopen has no window, reason enforcement for agents, or dispute path.
10. `ticket_sla.service_id` has no FK; `sla_policy` has no calendar, working hours, holidays, pause rules, or overlap rejection. `sla_engine` uses plain calendar minutes, and `specificity()` weights service/customer inconsistently with the spec precedence order.
11. First-response check uses any agent public activity; automatic acknowledgements are not distinguished (spec §8).
12. `ticket.reference` is an integer; the brief and portal need a displayed reference format. Sequence function is fine but not exposed as formatted text.
13. RLS policies are SELECT-only on `current_tenant()`; no customer-level or group-level policies. Writes rely entirely on the API using the service role, so API enforcement is the only guard (acceptable only if fully tested).
14. Several routes `commit()` mid-handler inside route code rather than a service-layer transaction.

**Tests**
15. Only 5 smoke tests. `test_me_with_token` already failed in project C's `.pytest_cache` because `/me` hits the database (no DB in the test environment). There are no permission, tenant-separation, workflow or SLA tests.

**Frontend**
16. `useAuth.isRequester` treats anyone with `requester` and no staff role as a requester, but role `customer_manager` and any unknown role fall into "staff" routes; `RootRedirect` only knows two destinations. No role-based route guards (`ProtectedRoute` checks authentication only).
17. One generic `AppLayout` for everything; no portal separation.
18. C's `ServiceRequestsContext`, `serviceRequestWorkflow.js`, `mock/serviceRequests.js`, plus the five request pages, are mock-driven.
19. `apps/web/package.json` listed `@tailwindcss/oxide-win32-x64-msvc`, a Windows-only native package that breaks `npm install` on Linux/macOS/CI.

**Secrets / hygiene**
20. Project A shipped `apps/api/.env`, `apps/web/.env` (identical to their `.env.example` files) and `supabase/.temp/.../docker.env`, which holds local Supabase stack keys. All excluded. The `.env.example` files contained concrete key-shaped values; replaced with placeholders. **If any of those values were ever used outside a throwaway local stack, rotate them.**
21. `.gitignorcode`, `egg-info`, `.pytest_cache`, `supabase/snippets` junk files excluded.


## 3a. Status after Phase 2 (added)

Legend: **Fixed** = implemented; items marked *(unverified)* depend on code that has not yet been executed (see PHASE2_REPORT §6).

| # | Finding | Status |
|---|---|---|
| 1 | Fail-open access for customer_manager/unknown roles | **Fixed** – deny-by-default registry; logic unit-tested (executed); route behaviour *(unverified)* |
| 2 | No group scoping / no resolver_group | **Fixed** – `resolver_group`, `group_member`, FK on ticket, scope filter *(DB part unverified)* |
| 3 | Roles/tenant from JWT only | **Fixed** – database verified on every request; executed unit tests; route behaviour *(unverified)* |
| 4 | `GET /customers` open to any tenant user | **Fixed** *(unverified)* |
| 5 | `assign` did not validate assignee | **Fixed** – active group member + DB trigger *(unverified)* |
| 6 | Internal-note exposure | **Fixed** – permission-based; unit-tested (executed); route *(unverified)* |
| 7 | Platform vs tenant admin | **Partly** – platform_admin has no tenant-data access; break-glass deferred (decision) |
| 8 | No attachment endpoints | **Partly** – list + authorised download built *(unverified)*; upload/Supabase Storage deferred |
| 9 | Reopen erased `resolved_at` | **Fixed** – resolution cycles + immutability triggers *(unverified)* |
| 10 | SLA: no calendar/holidays/pauses, weak precedence | **Fixed (engine)** – pure engine executed & tested; DB wiring *(unverified)*; admin CRUD for policies/calendars is Phase 3 |
| 11 | Automatic acknowledgements could count as first response | **Partly** – rule encoded (human staff public reply only); no auto-acks exist yet |
| 12 | `ticket.reference` is an integer | Open |
| 13 | RLS SELECT-only, over-broad | **Fixed** – policies dropped, RLS on all new tables (0010) *(unverified)* |
| 14 | Route-level commits | **Partly** – ticket operations are single-transaction; other routers unchanged |
| 15 | Only 5 smoke tests; one failing; a `4032` typo | **Replaced** – 114 executed unit tests + smoke + integration suites (latter two not yet run) |
| 16 | Frontend: no role guards / unknown roles | Open (Phase 3+) |
| 17 | Single generic layout | Open (Phase 3+) |
| 18 | Mock service-request layer | Open (Phase 4) |
| 19 | Windows-only Tailwind package | **Fixed** (Phase 1) |
| 20 | Secrets/env files shipped | **Fixed** (Phase 1); rotate any key used outside a throwaway local stack |
| 21 | Junk files | **Fixed** (Phase 1) |
| 22 | *(new)* Original RLS let any tenant JWT read all tickets/internal notes via REST | **Fixed** (0010) *(unverified)* |
| 23 | *(new)* Migrations run before seed ⇒ seeded users locked out; seeded agents in no group | **Fixed** (auth.users trigger, seed groups, `grant_dev_user.sql`) *(unverified)* |
| 24 | *(new)* Phase-1 scaffold created literal `{admin,agent,…}` directory names | **Fixed** |
| 25 | *(new, round 2)* Four original single-column FKs (`customer_site`, `customer_contact`, `attachment.activity_id`, `sla_policy.customer_id`) allowed cross-tenant references; Phase-2's own `audit_event.break_glass_session_id` FK had the same flaw | **Fixed** (0013) *(unverified)* |
| 26 | *(new, round 2)* `auth.users` trigger function used `search_path = public`; public functions executable by PUBLIC (callable via PostgREST `/rpc`) | **Fixed** (0011) *(unverified)* |
| 27 | Open decision: legacy roles | **Decided & implemented** - dormant; map to explicitly granted permissions |
| 28 | Open decision: platform-admin access | **Decided & implemented** - audited, temporary break-glass |
| 29 | Open decision: ad-hoc holidays | **Decided & implemented** - once-off, tenant-wide/service-specific, audited |
| 30 | Open decision: automatic closure of resolved tickets | **Decided & implemented** - 7 days default, notice first, configurable |

## 4. What was done in this phase

- Created `CVTS-SERVICE-DESK/` with the required layout (`apps/api`, `apps/web`, `supabase`, `docs`) from project A, and empty portal folders `pages/{admin,agent,client,auth}`, `layouts`, `hooks`, `context`, `utils`, `services`.
- Placeholder `.env.example` files; `.gitignore` extended; Windows-only dependency removed from `apps/web/package.json`.
- Secret scan of the scaffold: no JWT-like strings found.
- Nothing has been executed. See §5.

## 5. Verification blocker in this environment

This sandbox has **no network access**, and FastAPI, SQLAlchemy, pytest, Vite and PostgreSQL are not installed. Therefore the backend test suite and the frontend production build **cannot be run here**, and RLS/migrations cannot be applied to a real database. Code written without these checks would be unverified, which the brief forbids presenting as complete.

To proceed I need one of: network enabled for `pip`/`npm` plus a Postgres (or the Supabase CLI via Docker) in the sandbox; or you run the commands locally and paste back failures.

## 6. Proposed phases from here

2. **Foundation (DB + auth hardening):** migration 0006+ (resolver groups, memberships, services, catalogue, forms, approvals, KB, change, attachments, notifications, calendars/holidays, SLA extensions); membership-verified auth; fail-closed permission layer; tests for tenant/customer/group isolation.
3. **Ticket journey + SLA engine:** group-scoped queues, transfer, reopen preserving evidence, business-hours SLA with holidays and pauses.
4. **Service requests:** catalogue → submission snapshot → approvals → fulfilment; replace all mock code.
5. **Portals:** role-redirected Admin / Agent / Client portals composed from A's pages and B's layouts.
6. **KB, change, reports, audit UI, docs, full test run, release report.**

## 7. Business decisions still open (spec §15)

Internal employees vs external customers per tenant; email intake at launch; priority matrix and working hours; holidays calendar; waiting-state pause rules; reopening window; customer-specific catalogue/KB/SLA in release 1; change classes and approvers; hosting and identity provider.
