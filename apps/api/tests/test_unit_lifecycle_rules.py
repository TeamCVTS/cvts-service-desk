import unittest
from datetime import datetime, timedelta, timezone

from app.services.lifecycle_rules import (
    LifecycleError, check_client_transition, check_reopen, check_resolve, next_cycle_no, reopen_window_days,
)

NOW = datetime(2026, 11, 10, 12, tzinfo=timezone.utc)


def reopen(**kw):
    base = dict(status="resolved", last_resolved_at=NOW - timedelta(days=2), now=NOW, window_days=7,
                reason="Still broken", can_override_window=False)
    base.update(kw)
    return check_reopen(**base)


class Reopen(unittest.TestCase):
    def test_within_window_allowed(self):
        reopen()
        reopen(status="closed")

    def test_exactly_at_window_edge_allowed(self):
        reopen(last_resolved_at=NOW - timedelta(days=7))

    def test_after_window_denied_for_clients_and_agents(self):
        with self.assertRaises(LifecycleError) as cm:
            reopen(last_resolved_at=NOW - timedelta(days=7, seconds=1))
        self.assertEqual(cm.exception.status_code, 403)

    def test_override_permission_ignores_window(self):
        reopen(last_resolved_at=NOW - timedelta(days=30), can_override_window=True)

    def test_reason_required(self):
        for bad in (None, "", "   "):
            with self.assertRaises(LifecycleError) as cm:
                reopen(reason=bad)
            self.assertEqual(cm.exception.status_code, 422)

    def test_only_resolved_or_closed(self):
        for st in ("new", "triage", "in_progress", "cancelled", "waiting_on_requester"):
            with self.assertRaises(LifecycleError):
                reopen(status=st)

    def test_window_is_configurable(self):
        reopen(last_resolved_at=NOW - timedelta(days=20), window_days=30)
        with self.assertRaises(LifecycleError):
            reopen(last_resolved_at=NOW - timedelta(days=2), window_days=1)

    def test_window_setting_parsing_defaults_to_7(self):
        self.assertEqual(reopen_window_days({}), 7)
        self.assertEqual(reopen_window_days(None), 7)
        self.assertEqual(reopen_window_days({"reopen_window_days": 14}), 14)
        self.assertEqual(reopen_window_days({"reopen_window_days": "abc"}), 7)
        self.assertEqual(reopen_window_days({"reopen_window_days": -3}), 7)


class ClientTransitions(unittest.TestCase):
    def test_allowed(self):
        check_client_transition("resolved", "closed")       # confirm
        check_client_transition("resolved", "in_progress")  # dispute/reopen

    def test_forbidden(self):
        for cur, tgt in (("new", "closed"), ("in_progress", "resolved"), ("in_progress", "cancelled"), ("triage", "in_progress")):
            with self.assertRaises(LifecycleError) as cm:
                check_client_transition(cur, tgt)
            self.assertEqual(cm.exception.status_code, 403)


class Resolve(unittest.TestCase):
    def test_summary_required(self):
        for bad in (None, "", "  "):
            with self.assertRaises(LifecycleError):
                check_resolve(bad)
        check_resolve("Replaced the dock")

    def test_cycle_numbers(self):
        self.assertEqual(next_cycle_no([]), 1)
        self.assertEqual(next_cycle_no([1]), 2)
        self.assertEqual(next_cycle_no([1, 2, 3]), 4)


if __name__ == "__main__":
    unittest.main()
