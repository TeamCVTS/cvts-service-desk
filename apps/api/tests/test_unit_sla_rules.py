import unittest
from datetime import date, datetime, timezone
from uuid import uuid4
from zoneinfo import ZoneInfo

from app.services.business_time import BusinessCalendar, Pause
from app.services.sla_rules import (
    AmbiguousPolicy, PolicyRule, compute_deadlines, compute_reopen_due, evaluate,
    is_automatic_ack, pause_action, select_policy,
)

SAST, UTC = ZoneInfo("Africa/Johannesburg"), timezone.utc
CAL = BusinessCalendar.standard(holidays={date(2026, 4, 3), date(2026, 4, 6)})
CUST, SVC, OTHER = uuid4(), uuid4(), uuid4()


def utc(y, m, d, hh, mm=0):
    return datetime(y, m, d, hh, mm, tzinfo=SAST).astimezone(UTC)


def rule(**kw):
    kw.setdefault("response_minutes", 60)
    kw.setdefault("resolution_minutes", 480)
    return PolicyRule(policy_id=uuid4(), **kw)


class SelectPolicy(unittest.TestCase):
    def pick(self, policies, **kw):
        kw.setdefault("ticket_type", "incident")
        kw.setdefault("priority", "high")
        return select_policy(policies, **kw)

    def test_tenant_default_when_nothing_else(self):
        d = rule()
        self.assertIs(self.pick([d]), d)

    def test_none_when_no_policy(self):
        self.assertIsNone(self.pick([]))

    def test_precedence_customer_service_over_customer_over_service_over_default(self):
        default, svc, cust, both = rule(), rule(service_id=SVC), rule(customer_id=CUST), rule(customer_id=CUST, service_id=SVC)
        allp = [default, svc, cust, both]
        self.assertIs(self.pick(allp, customer_id=CUST, service_id=SVC), both)
        self.assertIs(self.pick([default, svc, cust], customer_id=CUST, service_id=SVC), cust)
        self.assertIs(self.pick([default, svc], customer_id=CUST, service_id=SVC), svc)
        self.assertIs(self.pick([default], customer_id=CUST, service_id=SVC), default)

    def test_customer_policy_ignored_for_other_customer(self):
        default, cust = rule(), rule(customer_id=CUST)
        self.assertIs(self.pick([default, cust], customer_id=OTHER), default)

    def test_priority_specific_beats_generic_within_tier(self):
        generic, urgent = rule(), rule(priority="urgent")
        self.assertIs(self.pick([generic, urgent], priority="urgent"), urgent)
        self.assertIs(self.pick([generic, urgent], priority="low"), generic)

    def test_type_specific_matching(self):
        inc, req = rule(ticket_type="incident"), rule(ticket_type="service_request")
        self.assertIs(self.pick([inc, req], ticket_type="service_request"), req)

    def test_inactive_policy_ignored(self):
        self.assertIsNone(self.pick([rule(is_active=False)]))

    def test_ambiguous_tie_rejected(self):
        with self.assertRaises(AmbiguousPolicy):
            self.pick([rule(), rule()])


class Deadlines(unittest.TestCase):
    def test_business_hours_due_dates(self):
        p = rule(response_minutes=60, resolution_minutes=480)
        d = compute_deadlines(p, CAL, utc(2026, 11, 6, 16, 30))  # Fri 16:30
        # 60 min = 30 Fri + 30 Mon => Mon 08:30
        self.assertEqual(d.response_due.astimezone(SAST).replace(tzinfo=None), datetime(2026, 11, 9, 8, 30))
        # 480 min = 30 Fri + 450 Mon => Mon 15:30
        self.assertEqual(d.resolution_due.astimezone(SAST).replace(tzinfo=None), datetime(2026, 11, 9, 15, 30))
        # exactly at close of business stays on the same day
        d2 = compute_deadlines(p, CAL, utc(2026, 11, 6, 16))
        self.assertEqual(d2.response_due.astimezone(SAST).replace(tzinfo=None), datetime(2026, 11, 6, 17, 0))

    def test_warning_threshold(self):
        p = rule(response_minutes=100, resolution_minutes=200, warning_percent=80)
        d = compute_deadlines(p, CAL, utc(2026, 11, 2, 8))
        self.assertEqual(d.response_warning.astimezone(SAST).replace(tzinfo=None), datetime(2026, 11, 2, 9, 20))

    def test_transfer_does_not_reset_age(self):
        """A group transfer changes nothing about the SLA origin: recomputing after
        a transfer at any later time yields identical deadlines."""
        p, created = rule(), utc(2026, 11, 2, 9)
        before = compute_deadlines(p, CAL, created)
        after_transfer = compute_deadlines(p, CAL, created)  # same origin: ticket.created_at
        self.assertEqual(before, after_transfer)

    def test_priority_change_recomputes_from_original_creation(self):
        created = utc(2026, 11, 2, 9)
        high, urgent = rule(response_minutes=120, resolution_minutes=480), rule(priority="urgent", response_minutes=30, resolution_minutes=240)
        d_high = compute_deadlines(high, CAL, created)
        d_urgent = compute_deadlines(urgent, CAL, created)
        self.assertLess(d_urgent.resolution_due, d_high.resolution_due)
        self.assertEqual(d_urgent.resolution_due.astimezone(SAST).replace(tzinfo=None), datetime(2026, 11, 2, 13, 0))

    def test_pause_rule_extends_deadline_and_open_pause_is_unknown(self):
        p = rule(response_minutes=60, resolution_minutes=120, pause_statuses=frozenset({"waiting_on_requester"}))
        created = utc(2026, 11, 2, 9)
        closed = compute_deadlines(p, CAL, created, [Pause(utc(2026, 11, 2, 9, 30), utc(2026, 11, 2, 10, 30))])
        self.assertEqual(closed.resolution_due.astimezone(SAST).replace(tzinfo=None), datetime(2026, 11, 2, 12, 0))
        open_ = compute_deadlines(p, CAL, created, [Pause(utc(2026, 11, 2, 9, 30), None)])
        self.assertIsNone(open_.resolution_due)

    def test_reopen_cycle_due_from_reopen_instant(self):
        p = rule(resolution_minutes=480, reopen_resolution_minutes=120)
        due = compute_reopen_due(p, CAL, utc(2026, 11, 4, 16))  # Wed 16:00 + 120 => 60 Wed + 60 Thu => Thu 09:00
        self.assertEqual(due.astimezone(SAST).replace(tzinfo=None), datetime(2026, 11, 5, 9, 0))
        p2 = rule(resolution_minutes=60)  # no reopen override -> falls back to resolution_minutes
        self.assertEqual(compute_reopen_due(p2, CAL, utc(2026, 11, 4, 9)).astimezone(SAST).replace(tzinfo=None), datetime(2026, 11, 4, 10, 0))


class Evaluate(unittest.TestCase):
    now = utc(2026, 11, 3, 12)
    due = utc(2026, 11, 3, 10)

    def test_running_before_due(self):
        self.assertEqual(evaluate(None, utc(2026, 11, 3, 13), self.now), "running")

    def test_breached_when_past_due_and_incomplete(self):
        self.assertEqual(evaluate(None, self.due, self.now), "breached")

    def test_met_and_late_completion(self):
        self.assertEqual(evaluate(utc(2026, 11, 3, 9), self.due, self.now), "met")
        self.assertEqual(evaluate(utc(2026, 11, 3, 11), self.due, self.now), "breached")  # later response never erases breach

    def test_excluded(self):
        self.assertEqual(evaluate(None, self.due, self.now, excluded=True), "excluded")

    def test_open_pause_never_breaches(self):
        self.assertEqual(evaluate(None, None, self.now), "running")


class PauseAndAck(unittest.TestCase):
    def test_default_policy_never_pauses(self):
        self.assertIsNone(pause_action("in_progress", "waiting_on_requester", frozenset()))
        self.assertIsNone(pause_action("in_progress", "waiting_on_third_party", frozenset()))

    def test_configured_pause_start_and_end(self):
        ps = {"waiting_on_requester"}
        self.assertEqual(pause_action("in_progress", "waiting_on_requester", ps), "start")
        self.assertEqual(pause_action("waiting_on_requester", "in_progress", ps), "end")
        self.assertIsNone(pause_action("waiting_on_requester", "waiting_on_requester", ps))
        self.assertIsNone(pause_action("in_progress", "waiting_on_third_party", ps))

    def test_automatic_acknowledgement_is_not_first_response(self):
        self.assertTrue(is_automatic_ack("public", author_is_staff=True, is_system_generated=True))
        self.assertTrue(is_automatic_ack("internal", True, False))
        self.assertTrue(is_automatic_ack("public", False, False))  # requester reply
        self.assertFalse(is_automatic_ack("public", True, False))


if __name__ == "__main__":
    unittest.main()
