# Phase 2 report - decisions implemented, verification status

## 0. Bottom line

* The four policy decisions (legacy roles, break-glass, ad-hoc holidays, automatic closure) are **implemented, unit-tested
  (executed) and covered by integration tests (written, not executed)**.
* **The database-backed verification you asked for has NOT been run.** The authoring environment has no network, no
  PostgreSQL/Docker/Supabase CLI and no FastAPI/SQLAlchemy/asyncpg (the bundled `.venv` is a Windows one whose compiled
  parts - `pydantic_core`, `asyncpg`, `greenlet` - cannot load on Linux). I therefore **could not** run the migrations, the
  seed, the smoke tests, the integration tests or the REST-bypass checks, and **no result for any of them is claimed**.
* In its place I built and checked what *can* run offline, found and fixed real defects with it, and shipped an automated
  kit that performs the full verification on a real stack and writes `docs/VERIFICATION_RESULTS.md` from tool output
  (`bash scripts/verify_phase2.sh` / `scripts\verify_phase2.ps1`).
* **Phase 3 must not start**: the gate (migrations clean, critical DB/auth/tenant-isolation tests passing) is unmet *because it
  is unverified*, not because anything was observed failing.

## 1. Decisions implemented

| Decision | Implementation | Where |
|---|---|---|
| **Legacy roles** map to explicitly assigned permissions; not granted automatically; no access until assigned | `process_owner→catalogue.manage_owned`, `knowledge_author→kb.author`, `knowledge_approver→kb.approve`. A legacy role has **no base permissions**; each mapped permission is effective only if the user holds that role **and** an admin has granted it. No grant ⇒ 403 "No permissions assigned". Mapped permissions give no ticket/customer scope. Admin endpoints `PUT/DELETE /admin/users/{u}/permissions/{p}` (audited, validated). | `authz/roles.py`, `authz/principal.py`, `routers/admin_access.py` |
| **Platform admin break-glass**: audited, temporary, reason, recorded, auto-expiring, never permanent | `POST /platform/break-glass` (reason ≥ 15 chars, one tenant, 5-120 min [configurable, hard DB cap 8 h], level `read`/`write`). Use via `X-Break-Glass-Session`. Re-validated against the DB on every request (session owner, not ended, `now < expires_at`, admin still active `platform_admin`, tenant active). Fixed small permission set; **never** user/role/config/group admin, approvals, or chained sessions. Records administrator, tenant, reason, start, end/expiry + end reason, and **every request** (method, path, query, status); opening/ending and all audit events carry the session id; tenants can list sessions and actions (`GET /admin/break-glass`). Tables are append-only. | `authz/break_glass.py`, `services/break_glass.py`, `routers/platform.py`, `auth.py`, `main.py` (outcome middleware), migration 0012 |
| **Ad-hoc holidays**: tenant admins create/update/deactivate; tenant-wide and service-specific; audited; SLA uses applicable calendar | `GET/POST/PATCH/DELETE /calendars/{id}/holidays` (`tenant.config.manage`). Once-off only (seeded public holidays are read-only); deactivation is a soft delete; duplicates on the same date/scope rejected (409). `load_calendar(…, service_id)` applies tenant-wide + that service's holidays, ignoring inactive ones. After any change, deadlines of still-running tickets on that calendar (and service) are **recalculated from original creation time**; recorded breaches are never undone. All changes audited with before/after and the recalculation count. | `routers/calendars.py`, `services/calendar_rules.py`, `services/sla_engine.py`, migration 0012 |
| **Automatic closure** after 7 days without requester response; notice first; history preserved; reopen within window; configurable | Job (`python -m app.jobs.auto_close`, or in-process via `AUTO_CLOSE_INTERVAL_SECONDS`) with advisory lock + `SKIP LOCKED`. Per cycle: **warn** at (closure date − notice) [in-app + email outbox rows to the requester, a visible system note, `auto_close_warned_at`]; **close** only when the closure date has passed **and** the full notice period has elapsed since the warning (so a late job still gives full notice). Closing stamps the cycle `closed_reason='auto_closed'`; resolution, cycles and the whole timeline are untouched. After an automatic closure the reopening window runs **from the closure** (otherwise a 7-day close and 7-day window could never overlap). Tenant settings `auto_close_days` (default 7, 0 disables), `auto_close_warning_hours` (default 24), `reopen_window_days` (default 7) via `PATCH /admin/settings` (audited). | `services/auto_close.py`, `services/lifecycle_rules.py`, `services/ticket_lifecycle.py`, `jobs/auto_close.py`, `routers/admin_access.py`, migration 0012 |

## 2. Defects found and fixed during this round (by inspection and the offline checkers)

1. **Incomplete tenant isolation (my Phase-2 claim was wrong).** Auditing every FK from 0001–0005 showed four single-column FKs that let a row reference
   another tenant's parent - `customer_site.customer_id`, `customer_contact.customer_id`, `attachment.activity_id`, `sla_policy.customer_id` - plus
   `audit_event.break_glass_session_id`. Fixed in **0013** (composite FKs + same-ticket trigger). `verify_phase2.sql` V06 now checks this generically.
2. **`auth.users` trigger function**: was `SECURITY DEFINER` with `search_path = public`. Now empty `search_path`, schema-qualified, EXECUTE revoked (0011).
3. **REST/RPC exposure**: public functions were executable by `PUBLIC` (so callable through PostgREST `/rpc`). Revoked, with default privileges tightened (0011).
4. **Seed produced no usable users** (item 2 of your list): it now creates six demo users (admin, group lead, agent, requester, customer manager, platform admin)
   with identities, memberships, group memberships, a contact link and a manager association; dev-only password; the `auth.users` trigger creates their profiles.
   *Risk:* this uses GoTrue's table layout; if your local GoTrue version rejects it, use Studio + `supabase/scripts/grant_dev_user.sql`.
5. `get_principal` read the database **before** validating the break-glass header, and compared the token's *home-tenant claim* with the session tenant (would have
   broken every break-glass request). Both fixed.
6. My SQL linter initially **missed statements inside function/DO bodies** (so the seed's INSERT/UPDATE columns were never checked). Fixed; faults re-injected and detected.
7. Smoke sweep updated to cover the 16 new routes; a vacuous assertion and a no-op line were removed from the new tests.

## 3. Your 16 verification items

"Executed" means actually run with results in hand. "Static evidence" is what I established by reading/offline tools. **No item is claimed as passed on a real database.**

| # | Item | Executed result | Static evidence | Still required |
|---|---|---|---|---|
| 1 | Migrations 0001-0013 apply in order on a clean DB | **NOT RUN** | `lint_sql.py` clean over 14 files / 38 tables (FK targets unique, objects exist before use, columns exist, no duplicates, quoting balanced); linter fault-injection validated | `verify_phase2.sh` step 2 |
| 2 | Reset + seed → valid users & memberships | **NOT RUN** | Seed rewritten; its INSERT/UPDATE columns linted | step 2 + check V14 |
| 3 | Existing users & the `auth.users` trigger | **NOT RUN** | 0006 backfills **all** `auth.users`; trigger present | V09, V10, `test_new_auth_user_gets_profile_without_any_access` |
| 4 | Tenant isolation on every tenant-owned table | **NOT RUN** | 5 gaps found & fixed (0013); V02/V06 written to prove it | V02, V06, `test_cross_tenant_references_are_rejected_by_the_database` |
| 5 | RLS enabled on all relevant tables | **NOT RUN** | 38/38 created tables have `enable row level security` (scripted count) | V03 |
| 6 | Dropping old policies caused no unintended access / broke nothing | **NOT RUN** | Web app uses only `supabase.auth.*` (no table/RPC/storage calls, grep-verified); the API uses a privileged DB role. Dependency made explicit: `DATABASE_URL` role must own tables / have BYPASSRLS | V04, V16, whole integration suite |
| 7 | Direct Supabase REST cannot bypass the API | **NOT RUN** | No policies + no grants + no function EXECUTE for API roles (0010/0011) | `verify_rest_bypass.py` |
| 8 | Internal notes unreadable by clients | logic: **152 unit tests pass** (incl. `visible_activity_kinds`, internal permission checks) | route code inspected | `test_internal_notes_hidden_from_clients`, `…hides_internal_identifiers` |
| 9 | Auth dependency re-checks DB membership & permissions every request | `build_principal` rules: **unit tests pass** | `get_principal` reloads facts each request; the only cache is per-request `request.state` | integration tests |
| 10 | Revoked memberships/roles lose access immediately | rules: **unit pass** | follows from #9 | `test_removed_membership_…`, `test_role_downgrade_…`, `test_deactivated_user_…` |
| 11 | Agents cannot see tickets outside their groups | scope rules: **unit pass** | SQL filter built from the same `TicketScope` | `test_agent_limited_to_authorised_groups` |
| 12 | Customer managers cannot see unrelated customers | scope rules: **unit pass** | same | `test_customer_manager_scoped_…` |
| 13 | Platform admins cannot access tenant data without break-glass | rules: **unit pass** (no standing perms, session checks, expiry, revocation, tenant scoping) | no data permission in `ROLE_PERMISSIONS["platform_admin"]` | `test_platform_admin_has_no_standing_access_…` + break-glass tests |
| 14 | Trigger has safe privileges and restricted search_path | **NOT RUN** | 0011 definition inspected | V07, V08 |
| 15 | Resolution history survives multiple reopen/resolve cycles | **NOT RUN** (DB triggers/ORM) | immutability triggers + lifecycle code inspected; rules unit-tested | `test_multiple_reopen_and_resolve_cycles_…`, `test_database_guards` |
| 16 | SLA: weekends, public/ad-hoc holidays, time zones, pauses | **Executed: pass** - 27 business-time + 22 SLA-rule + holiday tests (SAST, a DST zone, split shifts, overnight/open pauses, service-specific holidays, UTC in/out) | DB wiring inspected | `test_sla_*`, holiday integration tests |

## 4. What was actually executed (this environment)

| Check | Command (run from repo root unless noted) | Result |
|---|---|---|
| Unit suites under **pytest 9.1.1** (pure-Python pytest taken from the bundled venv) | `cd apps/api && PYTHONPATH=<bundled site-packages> python3 -m pytest -p no:cacheprovider tests/test_unit_business_time.py tests/test_unit_sla_rules.py tests/test_unit_authz.py tests/test_unit_lifecycle_rules.py tests/test_unit_decisions.py -q` | **152 passed, 0 failed** (27 + 22 + 53 + 12 + 38) |
| Fault injection on rules | scratch copy, one defect at a time | **21/21 detected** |
| `python3 scripts/lint_sql.py` | 14 SQL files | **clean** (38 tables, 22 functions, 31 constraints, 57 indexes, 29 triggers); 11/11 injected faults detected |
| `python3 scripts/check_models_vs_schema.py` | 272 ORM columns | **clean**; 3/3 injected drifts detected |
| Undefined-name / import check over all `app/` + `tests/` | ad-hoc AST script | clean (2 known false positives: `from app import models`, `__file__`) |
| `bash -n scripts/verify_phase2.sh`; AST-parse of all 73 Python files | - | OK |
| RLS count; web `supabase.*` usage grep | scripted | 38/38; auth-only |
| `tests/test_smoke.py` | same pytest invocation | **NOT EXECUTED** - collection error `ModuleNotFoundError: No module named 'fastapi'` (environment) |
| Migrations / seed / `verify_phase2.sql` / integration tests / REST bypass | - | **NOT EXECUTED** (no PostgreSQL / Supabase) |

Failures observed in executed checks: **none** (apart from the environmental smoke-test collection error above). One earlier unit-test
failure this round was an intentional contract change (platform admin now also holds `platform.break_glass`); the assertion was updated and
strengthened (it still requires **zero** ticket/customer/internal-note permissions).

## 5. Outstanding / manual verification

1. **Run `scripts/verify_phase2.sh` (or `.ps1`)** and attach `docs/VERIFICATION_RESULTS.md`. Expect first-run fixes: the integration suite (65 tests) and migrations 0006-0013 have never run.
2. Local-GoTrue compatibility of the seed's `auth.users`/`auth.identities` inserts.
3. Confirm the API's `DATABASE_URL` role passes **V16** (owns tables / BYPASSRLS).
4. Confirm `authenticated`/`anon` behaviour with a real PostgREST in `verify_rest_bypass.py` (it also exercises GoTrue password login for the demo users).
5. Decide the production scheduler for `python -m app.jobs.auto_close` (cron/Task Scheduler/Supabase scheduled function) or enable `AUTO_CLOSE_INTERVAL_SECONDS`.
6. Email **delivery** for notifications is not built (rows are written to the outbox).
7. Verify the generated SA public-holiday list against the official gazette (ad-hoc days are now manageable through the API).

## 6. Interpretations I made (please confirm or correct)

1. *Legacy roles "map to permissions"* → three new permission names, each requiring role + explicit grant (alternative: an administrator simply changes the role).
2. *"Requester response"* = a public message after resolution from the requester contact **or any contact of the same customer**. A response **cancels** auto-closure but does **not** auto-reopen the ticket - it stays `resolved` until staff act. Say if responses should reopen it.
3. After auto-closure the reopening window runs from the closure; for requester-confirmed/staff closure it runs from resolution (unchanged).
4. Break-glass default level is `read`; `write` can transfer/assign/resolve/reply but never administer; default 30 min, cap 120 (configurable), hard cap 8 h; one live session per admin per tenant.
5. Only once-off holidays are editable; the seeded public holidays are not (change via a data migration).
6. Auto-close/notice rules use calendar days/hours (not business time), as specified ("seven calendar days").

## 7. Files

**New:** migrations `0011`, `0012`, `0013`; `supabase/tests/verify_phase2.sql`; `scripts/{verify_phase2.sh,verify_phase2.ps1,verify_rest_bypass.py,summarise_results.py,lint_sql.py,check_models_vs_schema.py,gen_roles_doc.py}`;
`app/authz/break_glass.py`; `app/services/{break_glass,auto_close,calendar_rules}.py`; `app/jobs/{__init__,auto_close}.py`; `app/models/notification.py`; `app/routers/{platform,admin_access,calendars}.py`; `app/schemas/admin.py`;
`tests/test_unit_decisions.py`, `tests/integration/{test_decisions,test_isolation_db}.py`; `docs/VERIFICATION_RESULTS.md`.
**Modified:** `authz/{roles,principal}.py`, `auth.py`, `config.py`, `main.py`, `audit.py`, `models/{audit,history,__init__}.py`, `services/{sla_engine,ticket_lifecycle,lifecycle_rules}.py`,
`schemas/ticket.py`, `routers/auth.py`, `supabase/seed.sql`, `tests/{test_smoke,test_unit_authz}.py`, `tests/integration/{_harness,test_workflow}.py`, and the docs.
**Removed:** none.
