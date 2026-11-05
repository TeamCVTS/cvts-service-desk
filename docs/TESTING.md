# Testing and verification

## Layers

| Layer | Location | Needs | Executed in the authoring sandbox? |
|---|---|---|---|
| Pure unit tests: SLA/business-time maths, policy selection, reopen & auto-close rules, permission registry, identity→principal, record access, legacy roles, break-glass rules, holiday selection | `apps/api/tests/test_unit_*.py` | Python 3.11+ & pytest (no DB, no FastAPI) | **Yes – 152 pass under pytest 9.1.1** |
| Offline static guards: SQL linter, ORM↔schema cross-check, undefined-name check | `scripts/lint_sql.py`, `scripts/check_models_vs_schema.py` | Python only | **Yes – clean** (each validated by fault injection) |
| API smoke + deny-by-default route sweep | `apps/api/tests/test_smoke.py` | `pip install -e ".[dev]"` (no DB) | **No** – `ModuleNotFoundError: fastapi` here |
| Structural DB verification SQL (V01–V16) | `supabase/tests/verify_phase2.sql` | PostgreSQL | **No** |
| Integration (security, isolation, workflow, history, SLA persistence, decisions, DB guards) | `apps/api/tests/integration/` | PostgreSQL + `TEST_DATABASE_URL` | **No** |
| Direct Supabase REST bypass checks | `scripts/verify_rest_bypass.py` | running local Supabase + seed | **No** |

## One command (real database, produces the results report)

Needs Docker, Node (`npx supabase`), `psql`, Python 3.11+.

```bash
bash scripts/verify_phase2.sh                                   # macOS/Linux/WSL
```
```powershell
powershell -ExecutionPolicy Bypass -File scripts\verify_phase2.ps1   # Windows
```

It runs, in order, writing logs to `verification/run-<utc timestamp>/`:

1. `npx supabase start`
2. `npx supabase db reset` — applies **all migrations in order on a clean database, then `seed.sql`** (log: `migrations.log`)
3. `psql -v ON_ERROR_STOP=1 -f supabase/tests/verify_phase2.sql` — V01–V16 (`verify_phase2.log`)
4. creates the venv and `pip install -e ".[dev]"`
5. `pytest -q` with `TEST_DATABASE_URL` unset — unit + smoke (`unit_smoke.xml`)
6. drops/creates the throwaway database `cvts_test`, then `pytest tests/integration -m integration -v` (`integration.xml`)
7. `python scripts/verify_rest_bypass.py` — direct REST as `anon` and as logged-in requester/manager/agent (`rest_bypass.json`)
8. `python scripts/summarise_results.py` → **`docs/VERIFICATION_RESULTS.md`**, built only from those machine outputs

Exit status is non-zero if any step fails. **Do not hand-edit `VERIFICATION_RESULTS.md`.**

## Running pieces manually

```bash
cd apps/api && python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e ".[dev]"

pytest                                   # unit + smoke (integration dir skipped without TEST_DATABASE_URL)

createdb cvts_test                       # THROWAWAY: schemas public+auth are DROPPED and recreated
export TEST_DATABASE_URL=postgresql://postgres:postgres@127.0.0.1:5432/cvts_test    # PowerShell: $env:TEST_DATABASE_URL="..."
pytest tests/integration -m integration -v

python ../../scripts/lint_sql.py ; python ../../scripts/check_models_vs_schema.py    # no DB needed
psql "$DB_URL" -v ON_ERROR_STOP=1 -f ../../supabase/tests/verify_phase2.sql          # against any migrated DB
python ../../scripts/verify_rest_bypass.py --url http://127.0.0.1:54321 --anon-key "$(npx supabase status -o env | grep ANON_KEY | cut -d'"' -f2)"
```

Automatic closure and break-glass bookkeeping: `python -m app.jobs.auto_close` (cron / Task Scheduler), or set
`AUTO_CLOSE_INTERVAL_SECONDS` to run it inside the API.

## Coverage map (requirement → tests)

| Requirement | Tests |
|---|---|
| Requesters cannot access other customers / colleagues | `test_requester_sees_only_own_tickets`, `RequesterAccess.*` |
| Customer managers limited to associated customers (role alone grants nothing) | `test_customer_manager_scoped_to_associated_customers`, `CustomerManagerAccess.*` |
| Agents limited to authorised groups | `test_agent_limited_to_authorised_groups`, `AgentAccess.*` |
| Deactivated users / removed memberships / role changes effective on the next request | `test_deactivated_user_denied_on_next_request`, `test_removed_membership_revokes_access_immediately`, `test_role_downgrade_takes_effect_next_request` |
| Unknown roles denied; **legacy roles dormant until an admin assigns the mapped permission** | `test_unsupported_role_denied`, `LegacyRoles.*`, `test_legacy_role_grants_nothing_until_an_admin_assigns_the_mapped_permission`, `test_grant_rules_for_legacy_roles` |
| Forged JWT claims gain nothing | `test_forged_role_claim_gains_nothing`, `test_tenant_hint_must_match_membership`, `test_jwt_style_claims_have_no_entry_point` |
| Cross-tenant records unreachable | `test_cross_tenant_ticket_unreachable_even_with_known_id`, `test_cross_tenant_references_are_rejected_by_the_database` |
| Internal notes hidden from clients | `test_internal_notes_hidden_from_clients`, `test_client_timeline_hides_internal_identifiers` |
| Attachment authorisation | `test_attachment_download_authorisation`, `test_attachment_path_traversal_blocked` |
| **Platform admin: no standing access; break-glass reason, expiry, scope, recording, immutability, revocation** | `BreakGlass*` (unit), `test_platform_admin_has_no_standing_access_to_tenant_data`, `test_break_glass_requires_reason_bounded_duration_and_platform_admin`, `test_read_session_…`, `test_write_session_…`, `test_session_expires_automatically`, `test_manual_end_revocation_and_other_peoples_sessions`, `test_tenant_can_see_who_accessed_it_and_why`, `test_break_glass_evidence_is_immutable` |
| **Ad-hoc & service-specific holidays; audit; SLA uses applicable calendar** | `Holidays.*` (unit), `test_holiday_administration_permissions_and_rules`, `test_holiday_changes_move_open_ticket_deadlines_using_the_applicable_calendar`, `test_new_tickets_use_the_calendar_with_the_holiday` |
| **Automatic closure: notice first, 7-day default, configurable, history preserved, reopen allowed** | `AutoClose*`, `ReopenAfterAutoClose.*` (unit), `test_defaults_and_settings_api`, `test_notice_then_closure_preserves_history_and_allows_reopen`, `test_requester_response_prevents_automatic_closure`, `test_period_is_configurable_and_can_be_disabled`, `test_only_resolved_tickets_and_tenants_are_isolated`, `test_job_entrypoint_runs_end_to_end` |
| Resolution history survives multiple reopen/resolve cycles | `test_multiple_reopen_and_resolve_cycles_preserve_every_resolution`, `test_reopen_preserves_resolution_evidence_and_creates_new_cycle` |
| SLA: weekends, public & ad-hoc holidays, time zones (SAST, DST zone), pauses, priority, customer/service policy, transfers, reopen | `test_unit_business_time.py`, `test_unit_sla_rules.py`, `Holidays.*`, `test_sla_*`, `test_transfer_preserves_age_sla_and_history` |
| RLS / grants / REST bypass / trigger safety / tenant FKs | `verify_phase2.sql` V03–V10, V16; `test_structural_verification_sql_passes`, `test_old_permissive_policies_…`, `test_rls_blocks_a_non_privileged_role_…`; `verify_rest_bypass.py` |
| Every non-public route rejects anonymous requests | `test_every_non_public_route_rejects_anonymous_requests` |

## Fault-injection (mutation) checks actually performed

* Core rules (21 injected defects across two rounds, e.g. cross-tenant check removed, deactivated users admitted,
  legacy role auto-granting, break-glass never expiring / usable with another admin's session / reason not required,
  auto-close without notice / ignoring a requester response, service holidays applying to every service, reopen window ignored):
  **every one was detected by the unit suite.**
* `lint_sql.py` (11 injected SQL faults across all classes) and `check_models_vs_schema.py` (3 injected drifts): **all detected**
  after fixing blind spots the first round exposed (function/DO-body statements were not being inspected).
