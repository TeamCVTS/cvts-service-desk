# Database

PostgreSQL via Supabase. Migrations live in `supabase/migrations/` and are applied in numeric order.
Phase 2 documents migrations 0001–0013; the full table/relationship reference is completed in a later phase.

> **Status:** migrations 0006–0013 have been written and statically checked (`scripts/lint_sql.py`: FK targets
> have unique keys, objects exist before use, INSERT/UPDATE/index/constraint columns exist, no duplicate
> objects, balanced quoting; `scripts/check_models_vs_schema.py`: all 272 ORM-mapped columns exist). Both checkers
> were themselves validated by injecting faults. **They have NOT been executed against a database** in the
> authoring environment (no PostgreSQL). `bash scripts/verify_phase2.sh` (or `.ps1`) applies them on a clean
> local Supabase and records the real result in `docs/VERIFICATION_RESULTS.md`.

## Conventions

* Every tenant-owned table has `tenant_id uuid not null references tenant`.
* **Tenant consistency by construction:** each parent exposes `unique (tenant_id, <pk>)`; each child references
  `(tenant_id, <fk>)`. A row can therefore never point at another tenant's row, even if the id is known.
* Timestamps are `timestamptz` (UTC). Business calendars are evaluated in the calendar's IANA time zone.
* All API access uses a privileged connection that bypasses RLS; authorisation is enforced in the API (see
  ROLES_AND_PERMISSIONS.md). RLS is defence in depth for direct REST access (see 0010).
* No migration drops or recreates an existing table or deletes data.

## Existing migrations (unchanged)

| File | Contents |
|---|---|
| 0001_tenancy | `tenant`, `tenant_membership` (role CHECK incl. legacy roles), `audit_event`, `current_tenant()` |
| 0002_customers | `customer_organisation`, `customer_site`, `customer_contact` |
| 0003_tickets | `tenant_ticket_seq`, `next_ticket_ref()`, `ticket`, `ticket_activity`, `attachment`, `touch_updated_at()` |
| 0004_requester_portal | `customer_contact.user_id` (link auth user ↔ contact) |
| 0005_sla | `sla_policy`, `ticket_sla` |

## Phase 2 migrations

### 0006_identity_groups.sql
* **`app_user`** – profile + `is_active`, 1:1 with `auth.users`. Backfilled for every existing auth user; a trigger on
  `auth.users` creates one for every future login (hardened in 0011: `SECURITY DEFINER`, empty `search_path`, no
  EXECUTE for API roles). *A profile grants nothing by itself.*
* **`resolver_group`** – per-tenant groups; unique name (case-insensitive); **at most one active triage group** per
  tenant; optional `lead_user_id` (trigger: must be an active `group_lead`/`tenant_admin` of the tenant). A default
  "Triage" group is created for every existing tenant and by a trigger for every new tenant.
* **`group_member`** – agent ↔ group; composite FK to the group; trigger: member must hold an active
  `agent`/`group_lead`/`tenant_admin` membership in the same tenant.
* **`customer_manager_assignment`** – explicit customer ↔ customer_manager association (composite FK to the customer).
* **`permission_grant`** – explicit extra permissions per user (only a whitelisted set is honoured by the API).
* Composite unique keys added on `customer_organisation`, `customer_site`, `customer_contact`, `ticket`,
  `ticket_activity`, `sla_policy`.
* Tenant-consistency FKs added (`NOT VALID`, see below): `ticket → resolver_group / customer / contact`,
  `customer_contact → site (same customer)`, `ticket_activity`, `attachment`, `ticket_sla → ticket / policy`.
* Triggers: primary contact must belong to the customer; ticket assignee must be active staff of the tenant;
  one portal user per tenant per contact.
* `attachment.is_internal` (internal files are never served to clients).
* `tenant.settings` defaults (configurable; existing overrides win): `reopen_window_days=7`,
  `ticket_channels=[portal,agent]`, `email_intake_enabled=false`, `supports_internal_employees=true`,
  `supports_external_customers=true`, `change_classes=[standard,normal,emergency]`.

### 0007_catalogue_requests.sql
`service`, `catalogue_category`, `catalogue_item` (draft/published/retired; `customer_id` NULL = all customers,
set = customer-specific; approval requirement must name an approver; `form_version`), `catalogue_form_field`
(versioned by column, keys `^[a-z][a-z0-9_]*$`, conditional display), `service_request_submission` +
`service_request_answer` (frozen snapshot of what was submitted), `approval` (decision/comment rules, one pending
approval per approver per ticket, approver must be an active tenant member), `ticket.service_id`,
`ticket.catalogue_item_id`, FK from `sla_policy.service_id` to `service`.

### 0008_knowledge_change_notifications.sql
`knowledge_article` (audience `public | internal | customer_restricted`; `customer_restricted` **requires** a
customer, others forbid one; published needs `review_due`), `knowledge_article_version` (an approved version needs an
approver who is not the author), `knowledge_article_feedback`, `ticket_knowledge_link`, `change_record`
(class `standard | normal | emergency`; implementation cannot start without approval unless an authorised emergency;
rejection/cancellation need a reason), `notification` (outbox + in-app record).

### 0009_sla_calendar_history.sql
* **`business_calendar`**, **`business_calendar_hours`** (weekday 0=Mon, multiple windows/day),
  **`holiday`**. Default calendar per tenant: Mon–Fri 08:00–17:00, tenant time zone (Africa/Johannesburg),
  South African public holidays 2025–2028 (Sunday holidays carry a Monday "observed" row). *Ad-hoc holidays
  (e.g. election days) are not included – add them through the API; verify the list against the official gazette.*
* `sla_policy` extensions: `calendar_id`, `warning_percent`, `pause_statuses` (only `waiting_on_requester`,
  `waiting_on_third_party` allowed; **empty by default → waiting states do not pause**),
  `reopen_resolution_minutes`; targets must be > 0; **unique active policy per exact scope**
  (tenant, customer, service, type, priority) so overlapping rules are rejected. *Legacy duplicates are deactivated
  (oldest kept inactive) with a `NOTICE`.*
* `ticket_sla` extensions: warning times, `calendar_id`, permanent `*_breached_at` evidence.
* **`sla_pause`** – every pause interval; at most one open pause per ticket.
* **`ticket.first_resolved_at`** – the original resolution; immutable once set.
* **`ticket_resolution_history`** – one row per resolution cycle. Cycle 1 is created by trigger when a ticket is
  inserted (and backfilled for existing tickets; earlier reopens of legacy tickets were never recorded and cannot be
  reconstructed). A reopen closes the cycle (`reopened_at/by/reason`) and opens the next. Guard trigger: resolution
  facts, `opened_at`, `cycle_no` cannot change once set; rows cannot be deleted.
* `guard_ticket_created_at` trigger: `created_at`, `reference`, `tenant_id` are immutable.
* **`ticket_group_history`** – every transfer with mandatory reason.

### 0010_rls_audit_hardening.sql
* **Security fix:** drops the 12 read policies from 0001–0005. They let any authenticated user whose JWT had a
  `tenant_id` claim read all tickets, **internal notes**, customers and attachments of the tenant directly via the
  Supabase REST API. RLS stays enabled; with no policy, `anon`/`authenticated` are denied. Only
  `app_user` / `tenant_membership` get an own-row policy. Table grants for `anon`/`authenticated` are revoked.
* RLS enabled on all new tables (no policies).
* `audit_event` is append-only (UPDATE/DELETE/TRUNCATE rejected); `ticket_activity` rows cannot be edited.
* Indexes for group/requester queues and SLA due lookups.

### 0011_security_hardening.sql
* `handle_new_auth_user()` redefined: `SECURITY DEFINER`, **`set search_path = ''`**, every reference schema-qualified,
  `EXECUTE` revoked from `PUBLIC`, `anon`, `authenticated` (trigger firing does not need caller EXECUTE).
* **RPC surface closed:** PostgREST exposes `public` functions to API roles whenever EXECUTE is granted (the default grants
  it to `PUBLIC`). All existing public functions are revoked from `PUBLIC`/`anon`/`authenticated`; sequence privileges revoked;
  `ALTER DEFAULT PRIVILEGES` stops future tables/sequences/functions being auto-granted to API roles.
* Roles are existence-checked so it also runs on plain PostgreSQL.

### 0012_decisions_breakglass_holidays_autoclose.sql
* **`break_glass_session`** (admin, tenant, reason ≥ 15 chars, level `read|write`, `expires_at` ≤ 8 h, ended_at/by/reason) and
  **`break_glass_action`** (every request: method, path, query, HTTP status). Triggers: only an active `platform_admin` may open a
  session; sessions can only be *ended once* (nothing else mutable); actions are append-only (only the status may be filled in
  once); no deletes. No `ON DELETE CASCADE` – evidence outlives tenants/users. `audit_event.break_glass_session_id` links tenant
  audit events to the session.
* **`holiday`** gains `service_id` (service-specific), `is_active` (soft delete), `is_adhoc` (seeded public holidays stay
  `false`), audit columns; unique **active** holiday per calendar/date/scope; service-specific ⇒ once-off (CHECK).
* **`ticket_resolution_history`** gains `auto_close_warned_at` and `closed_reason` (`requester_confirmed|staff|auto_closed`).
* Tenant settings default gains `auto_close_days=7`, `auto_close_warning_hours=24` (existing overrides win).

### 0013_tenant_isolation_gaps.sql
Found by auditing every FK in 0001–0005 against the composite-key pattern: four original single-column FKs let a row reference
**another tenant's** parent (`customer_site.customer_id`, `customer_contact.customer_id`, `attachment.activity_id`,
`sla_policy.customer_id`) and the 0012 `audit_event.break_glass_session_id` FK had the same weakness. Composite
`(tenant_id, id)` FKs added; a trigger requires an attachment's activity to belong to the same ticket. A final block validates
every `NOT VALID` constraint whose data is clean and `NOTICE`s the ones legacy rows violate.

## `NOT VALID` constraints

These enforce all new and updated rows but do not re-check legacy rows, so the migration cannot fail on old data:
`fk_ticket_group_tenant`, `fk_ticket_customer_tenant`, `fk_ticket_contact_tenant`, `fk_contact_site_tenant_customer`,
`fk_activity_ticket_tenant`, `fk_attachment_ticket_tenant`, `fk_ticket_sla_ticket_tenant`, `fk_ticket_sla_policy_tenant`,
`fk_ticket_service_tenant`, `fk_ticket_item_tenant`, `fk_sla_policy_service_tenant`, `chk_sla_policy_targets`.
0013 validates every one the existing data satisfies; the rest remain enforced for new rows and are reported by verification check V15. After cleaning legacy data run `alter table <t> validate constraint <name>;`.

## Security verification (SQL)

`supabase/tests/verify_phase2.sql` asserts, on a real database: all tables exist (V01); every public table has `NOT NULL tenant_id`
(V02); RLS enabled everywhere (V03); only the two own-row policies exist (V04); `anon`/`authenticated` have no table or function
privileges beyond own-row reads (V05); no cross-tenant FK gaps (V06); the `auth.users` trigger is safe (V07, V08); every auth user has
a profile and a new login gets one with no membership (V09, V10); immutability triggers exist (V11); one triage group and default calendar
per tenant (V12); roles valid (V13); seed consistency (V14); NOT VALID constraints listed (V15); the connection role can read through
RLS (V16). It is also executed inside pytest (`test_structural_verification_sql_passes`).

**API connection requirement:** RLS is enabled with no policies, so `DATABASE_URL` must use a role that owns the tables or has
`BYPASSRLS` (Supabase's `postgres` does). Otherwise the API sees no rows (V16 detects this).

## Rollback

Migrations are forward-only. 0006–0010 only add objects, columns, triggers and drop policy objects, so a rollback is
"drop the added objects"; the dropped read policies should **not** be restored (see the security fix above).
