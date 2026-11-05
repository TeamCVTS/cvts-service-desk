"""Phase-2 decisions: legacy roles, break-glass, ad-hoc/service holidays, automatic closure.
Pure logic: executed without any database."""
import unittest
from datetime import date, datetime, timedelta, timezone
from uuid import uuid4
from zoneinfo import ZoneInfo

from app.authz import access
from app.authz.access import TicketFacts
from app.authz.break_glass import (
    ACCESS_LEVELS, HARD_MAX_MINUTES, NEVER, READ_PERMISSIONS, WRITE_PERMISSIONS,
    BreakGlassError, SessionFacts, break_glass_principal, session_is_active, validate_request,
)
from app.authz.principal import AuthzDenied, MembershipFact
from app.authz.roles import (
    LEGACY_GRANTABLE, LEGACY_ROLE_PERMISSIONS, LEGACY_ROLES, P, SUPPORTED_ROLES, permissions_for_roles,
)
from app.services.business_time import BusinessCalendar, add_business_minutes
from app.services.calendar_rules import HolidayRow, applicable_holidays
from app.services.lifecycle_rules import (
    AutoCloseConfig, auto_close_config, auto_close_stage, check_reopen, reopen_reference_time,
)
from tests._factories import CUST_A, G_SUPPORT, T1, T2, build_principal, facts, principal

SAST, UTC = ZoneInfo("Africa/Johannesburg"), timezone.utc
NOW = datetime(2026, 11, 10, 12, tzinfo=UTC)


# ======================= legacy roles =======================
class LegacyRoles(unittest.TestCase):
    def test_legacy_roles_are_not_supported_roles_and_carry_no_base_permissions(self):
        self.assertFalse(LEGACY_ROLES & SUPPORTED_ROLES)
        self.assertEqual(permissions_for_roles(sorted(LEGACY_ROLES)), frozenset())

    def test_mapping_is_exactly_the_decision(self):
        self.assertEqual(LEGACY_ROLE_PERMISSIONS, {
            "process_owner": P.CATALOGUE_MANAGE_OWNED,
            "knowledge_author": P.KB_AUTHOR,
            "knowledge_approver": P.KB_APPROVE,
        })

    def test_existing_legacy_users_get_no_access_until_an_admin_assigns_permissions(self):
        for role in LEGACY_ROLES:
            with self.assertRaises(AuthzDenied) as cm:
                principal((role,))
            self.assertEqual(cm.exception.status_code, 403)

    def test_explicit_grant_activates_only_the_mapped_permission(self):
        for role, perm in LEGACY_ROLE_PERMISSIONS.items():
            p = principal((role,), grants=(perm,))
            self.assertEqual(p.permissions, frozenset({perm}), role)
            self.assertTrue(access.ticket_scope(p).is_empty)          # still no ticket/customer data
            self.assertFalse(access.can_read_ticket(p, TicketFacts(T1, CUST_A, None, G_SUPPORT)))

    def test_grant_without_the_matching_legacy_role_is_ignored(self):
        with self.assertRaises(AuthzDenied):
            principal(("knowledge_author",), grants=(P.KB_APPROVE,))        # wrong mapping
        p = principal(("agent",), grants=(P.KB_AUTHOR, P.CATALOGUE_MANAGE_OWNED, P.KB_APPROVE), groups=(G_SUPPORT,))
        for perm in LEGACY_GRANTABLE:
            self.assertNotIn(perm, p.permissions)                           # agents do not inherit them

    def test_revoked_grant_removes_access_immediately(self):
        with self.assertRaises(AuthzDenied):
            principal(("process_owner",), grants=())

    def test_legacy_role_alongside_a_supported_role_adds_only_its_mapped_permission(self):
        p = principal(("requester", "knowledge_author"), grants=(P.KB_AUTHOR,), contact=(uuid4(), CUST_A))
        self.assertIn(P.KB_AUTHOR, p.permissions)
        self.assertNotIn(P.KB_APPROVE, p.permissions)
        self.assertNotIn(P.TICKETS_INTERNAL_READ, p.permissions)

    def test_requested_role_may_be_a_legacy_role_only_if_assigned(self):
        with self.assertRaises(AuthzDenied):
            principal(("requester",), requested_role="knowledge_author")


# ======================= break-glass =======================
def session(**kw):
    base = dict(session_id=uuid4(), admin_user_id=None, tenant_id=T1, access_level="read",
                started_at=NOW - timedelta(minutes=5), expires_at=NOW + timedelta(minutes=25), ended_at=None)
    base.update(kw)
    return SessionFacts(**base)


def admin_facts(**kw):
    return facts(roles=("platform_admin",), tenant=T2, **kw)   # home tenant is the platform tenant (T2)


class BreakGlassRequest(unittest.TestCase):
    def test_reason_is_mandatory_and_substantial(self):
        for bad in (None, "", "   ", "too short"):
            with self.assertRaises(BreakGlassError) as cm:
                validate_request(bad, 30, "read")
            self.assertEqual(cm.exception.status_code, 422)
        self.assertEqual(validate_request("  Investigating INC-1042 data fault  ", 30, "read")[0], "Investigating INC-1042 data fault")

    def test_duration_is_bounded_and_never_exceeds_hard_cap(self):
        ok = "Investigating production incident 42"
        self.assertEqual(validate_request(ok, None, None), (ok, 30, "read"))
        for bad in (0, 4, 121, 10_000):
            with self.assertRaises(BreakGlassError):
                validate_request(ok, bad, "read")
        self.assertEqual(validate_request(ok, 480, "read", max_minutes=10_000)[1], 480)  # hard cap
        with self.assertRaises(BreakGlassError):
            validate_request(ok, 481, "read", max_minutes=10_000)
        self.assertEqual(HARD_MAX_MINUTES, 480)

    def test_access_level_must_be_known(self):
        with self.assertRaises(BreakGlassError):
            validate_request("Investigating production incident 42", 30, "root")
        self.assertEqual(ACCESS_LEVELS, ("read", "write"))


class BreakGlassSession(unittest.TestCase):
    def setUp(self):
        self.f = admin_facts()
        self.s = session(admin_user_id=self.f.user_id)

    def test_active_session_yields_scoped_principal_for_that_tenant_only(self):
        p = break_glass_principal(self.f, self.s, NOW, tenant_active=True)
        self.assertEqual(p.tenant_id, T1)
        self.assertEqual(p.break_glass_session_id, self.s.session_id)
        self.assertEqual(p.permissions, READ_PERMISSIONS)
        self.assertTrue(access.can_read_ticket(p, TicketFacts(T1, CUST_A, None, G_SUPPORT)))
        self.assertFalse(access.can_read_ticket(p, TicketFacts(T2, None, None, None)))   # other tenants stay closed

    def test_read_level_cannot_modify(self):
        p = break_glass_principal(self.f, self.s, NOW, tenant_active=True)
        t = TicketFacts(T1, CUST_A, None, G_SUPPORT)
        self.assertFalse(access.can_update_ticket(p, t))
        self.assertFalse(access.can_write_internal(p, t))
        self.assertFalse(access.can_transfer(p, t))

    def test_write_level_adds_ticket_actions_but_never_administration(self):
        p = break_glass_principal(self.f, session(admin_user_id=self.f.user_id, access_level="write"), NOW, tenant_active=True)
        self.assertEqual(p.permissions, WRITE_PERMISSIONS)
        self.assertTrue(access.can_update_ticket(p, TicketFacts(T1, CUST_A, None, G_SUPPORT)))
        for forbidden in NEVER:
            self.assertNotIn(forbidden, p.permissions)
        for forbidden in (P.TENANT_USERS_MANAGE, P.TENANT_CONFIG_MANAGE, P.PLATFORM_BREAK_GLASS):
            self.assertNotIn(forbidden, p.permissions)

    def test_session_expires_automatically(self):
        later = self.s.expires_at
        self.assertTrue(session_is_active(self.s, later - timedelta(seconds=1)))
        self.assertFalse(session_is_active(self.s, later))                      # exactly at expiry
        with self.assertRaises(AuthzDenied):
            break_glass_principal(self.f, self.s, later + timedelta(minutes=1), tenant_active=True)

    def test_ended_session_is_dead(self):
        ended = session(admin_user_id=self.f.user_id, ended_at=NOW - timedelta(minutes=1))
        with self.assertRaises(AuthzDenied):
            break_glass_principal(self.f, ended, NOW, tenant_active=True)

    def test_someone_elses_or_missing_session_is_indistinguishable(self):
        other = session(admin_user_id=uuid4())
        errs = []
        for s in (other, None):
            with self.assertRaises(AuthzDenied) as cm:
                break_glass_principal(self.f, s, NOW, tenant_active=True)
            errs.append((cm.exception.status_code, cm.exception.detail))
        self.assertEqual(errs[0], errs[1])

    def test_deactivated_or_demoted_admin_loses_session_immediately(self):
        with self.assertRaises(AuthzDenied):
            break_glass_principal(admin_facts(user_active=False), self.s, NOW, tenant_active=True)
        demoted = facts(roles=("tenant_admin",), tenant=T2)
        s = session(admin_user_id=demoted.user_id)
        with self.assertRaises(AuthzDenied):                                    # tenant_admin is NOT a platform_admin
            break_glass_principal(demoted, s, NOW, tenant_active=True)
        revoked = admin_facts(member_active=False)
        with self.assertRaises(AuthzDenied):
            break_glass_principal(revoked, session(admin_user_id=revoked.user_id), NOW, tenant_active=True)

    def test_inactive_target_tenant_denied(self):
        with self.assertRaises(AuthzDenied):
            break_glass_principal(self.f, self.s, NOW, tenant_active=False)

    def test_regular_platform_admin_principal_still_has_no_tenant_data(self):
        p = build_principal(self.f)
        self.assertIsNone(p.break_glass_session_id)
        self.assertTrue(access.ticket_scope(p).is_empty)


# ======================= holidays =======================
class Holidays(unittest.TestCase):
    SVC_A, SVC_B = uuid4(), uuid4()
    rows = [
        HolidayRow(date(2026, 11, 11)),                              # tenant-wide once-off
        HolidayRow(date(2026, 11, 12), SVC_A),                       # service A only
        HolidayRow(date(2026, 11, 13), None, is_active=False),       # deactivated
    ]

    def test_selection(self):
        self.assertEqual(applicable_holidays(self.rows, None), {date(2026, 11, 11)})
        self.assertEqual(applicable_holidays(self.rows, self.SVC_A), {date(2026, 11, 11), date(2026, 11, 12)})
        self.assertEqual(applicable_holidays(self.rows, self.SVC_B), {date(2026, 11, 11)})

    def test_deactivated_holiday_never_applies(self):
        self.assertNotIn(date(2026, 11, 13), applicable_holidays(self.rows, self.SVC_A))

    def sla_due(self, service_id):
        cal = BusinessCalendar.standard(holidays=applicable_holidays(self.rows, service_id))
        start = datetime(2026, 11, 10, 16, tzinfo=SAST).astimezone(UTC)        # Tue 16:00
        return add_business_minutes(cal, start, 180).astimezone(SAST).replace(tzinfo=None)

    def test_adhoc_tenant_holiday_moves_sla_deadline(self):
        # Tue 16:00 + 3h: 1h Tue, Wed 11th is a tenant-wide holiday, Thu 12th 08:00 + 2h = 10:00
        self.assertEqual(self.sla_due(None), datetime(2026, 11, 12, 10, 0))

    def test_service_specific_holiday_only_affects_that_service(self):
        self.assertEqual(self.sla_due(self.SVC_A), datetime(2026, 11, 13, 10, 0))   # Thu 12th also skipped for A
        self.assertEqual(self.sla_due(self.SVC_B), datetime(2026, 11, 12, 10, 0))

    def test_deactivating_a_holiday_restores_normal_deadline(self):
        off = [HolidayRow(r.day, r.service_id, False) for r in self.rows]
        cal = BusinessCalendar.standard(holidays=applicable_holidays(off, self.SVC_A))
        start = datetime(2026, 11, 10, 16, tzinfo=SAST).astimezone(UTC)
        due = add_business_minutes(cal, start, 180).astimezone(SAST).replace(tzinfo=None)
        self.assertEqual(due, datetime(2026, 11, 11, 10, 0))


# ======================= automatic closure =======================
CFG = AutoCloseConfig(days=7, warning_hours=24)
R = datetime(2026, 11, 1, 10, tzinfo=UTC)   # resolved


def stage(now, *, warned=None, responded=False, status="resolved", cfg=CFG, resolved=R):
    return auto_close_stage(status=status, resolved_at=resolved, warned_at=warned, now=now, cfg=cfg, requester_responded=responded)


class AutoCloseConfigTests(unittest.TestCase):
    def test_defaults_are_seven_days_and_24h_notice(self):
        for s in (None, {}, {"auto_close_days": "x"}):
            self.assertEqual(auto_close_config(s), AutoCloseConfig(7, 24))

    def test_configurable_and_zero_disables(self):
        self.assertEqual(auto_close_config({"auto_close_days": 14, "auto_close_warning_hours": 48}), AutoCloseConfig(14, 48))
        self.assertFalse(auto_close_config({"auto_close_days": 0}).enabled)
        self.assertEqual(stage(R + timedelta(days=99), cfg=auto_close_config({"auto_close_days": 0})), "none")

    def test_invalid_values_fall_back_and_notice_fits_inside_period(self):
        self.assertEqual(auto_close_config({"auto_close_days": -1}).days, 7)
        self.assertEqual(auto_close_config({"auto_close_days": 9999}).days, 7)
        c = auto_close_config({"auto_close_days": 1, "auto_close_warning_hours": 500})
        self.assertLess(c.warning_hours, 24)


class AutoCloseStages(unittest.TestCase):
    def test_nothing_happens_early(self):
        self.assertEqual(stage(R + timedelta(days=5, hours=23)), "none")

    def test_warns_one_notice_period_before_closure(self):
        self.assertEqual(stage(R + timedelta(days=6)), "warn")                       # 7d - 24h
        self.assertEqual(stage(R + timedelta(days=6, hours=5)), "warn")

    def test_does_not_close_without_prior_warning_even_if_overdue(self):
        self.assertEqual(stage(R + timedelta(days=30)), "warn")                      # warn first, never straight to close

    def test_closes_after_closure_date_and_full_notice(self):
        warned = R + timedelta(days=6)
        self.assertEqual(stage(R + timedelta(days=6, hours=23), warned=warned), "none")
        self.assertEqual(stage(R + timedelta(days=7), warned=warned), "close")

    def test_late_warning_still_gets_full_notice(self):
        warned = R + timedelta(days=7, hours=10)                                     # job was down
        self.assertEqual(stage(R + timedelta(days=8, hours=9), warned=warned), "none")
        self.assertEqual(stage(R + timedelta(days=8, hours=10), warned=warned), "close")

    def test_requester_response_cancels_closure(self):
        self.assertEqual(stage(R + timedelta(days=30), warned=R + timedelta(days=6), responded=True), "none")

    def test_only_resolved_tickets_with_a_resolution_time(self):
        for st in ("new", "triage", "in_progress", "waiting_on_requester", "closed", "cancelled"):
            self.assertEqual(stage(R + timedelta(days=30), status=st), "none")
        self.assertEqual(stage(R + timedelta(days=30), resolved=None), "none")


class ReopenAfterAutoClose(unittest.TestCase):
    def test_window_runs_from_closure_after_automatic_closure(self):
        closed = R + timedelta(days=7)
        self.assertEqual(reopen_reference_time(R, closed, "auto_closed"), closed)
        self.assertEqual(reopen_reference_time(R, closed, "requester_confirmed"), R)
        self.assertEqual(reopen_reference_time(R, None, None), R)

    def test_reopen_within_window_after_auto_close_is_allowed_and_after_it_is_not(self):
        closed = R + timedelta(days=7)
        ref = reopen_reference_time(R, closed, "auto_closed")
        kw = dict(status="closed", reason="Still broken", can_override_window=False, window_days=7, last_resolved_at=ref)
        check_reopen(now=closed + timedelta(days=6, hours=23), **kw)               # 13 days after resolution: OK
        from app.services.lifecycle_rules import LifecycleError
        with self.assertRaises(LifecycleError):
            check_reopen(now=closed + timedelta(days=7, seconds=1), **kw)

    def test_without_the_rule_a_matching_window_could_never_overlap(self):
        from app.services.lifecycle_rules import LifecycleError
        closed = R + timedelta(days=7)
        with self.assertRaises(LifecycleError):                                      # measured from resolution: already expired
            check_reopen(status="closed", last_resolved_at=R, now=closed + timedelta(hours=1), window_days=7,
                         reason="x", can_override_window=False)


if __name__ == "__main__":
    unittest.main()
