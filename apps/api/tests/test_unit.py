"""Pure logic, no database."""
from datetime import datetime, timedelta, timezone

import pytest

from app.services.sla_engine import evaluate_resolution, evaluate_response
from app.services.sr_workflow import available_transitions
from app.services.workflow import (
    InvalidTransition, allowed_next, priority_from_matrix, validate_transition,
)
from app.permissions import area_for

NOW = datetime(2026, 1, 1, 12, tzinfo=timezone.utc)


def test_ticket_transitions():
    validate_transition("new", "triage")
    validate_transition("resolved", "in_progress")
    with pytest.raises(InvalidTransition):
        validate_transition("new", "resolved")
    with pytest.raises(InvalidTransition):
        validate_transition("cancelled", "in_progress")


def test_customer_may_only_confirm_or_reopen():
    assert allowed_next("resolved", customer=True) == ["closed", "in_progress"]
    assert allowed_next("in_progress", customer=True) == []
    assert "resolved" in allowed_next("in_progress", customer=False)


@pytest.mark.parametrize("impact,urgency,expected", [
    ("high", "high", "urgent"), ("high", "medium", "high"), ("medium", "medium", "normal"),
    ("low", "high", "normal"), ("low", "low", "low"), (None, "high", None),
])
def test_priority_matrix(impact, urgency, expected):
    assert priority_from_matrix(impact, urgency) == expected


def test_sla_results():
    due = NOW + timedelta(hours=1)
    assert evaluate_response(None, due, NOW) == "running"
    assert evaluate_response(None, due, NOW + timedelta(hours=2)) == "breached"
    assert evaluate_response(NOW, due, NOW + timedelta(hours=9)) == "met"
    assert evaluate_resolution(NOW + timedelta(hours=2), due, NOW) == "breached"


def test_sr_transitions_by_role():
    assert available_transitions("submitted", True, staff=True) == ["pending_approval", "cancelled"]
    assert available_transitions("submitted", False, staff=True) == ["in_fulfilment", "cancelled"]
    assert available_transitions("submitted", True, staff=False) == ["cancelled"]
    assert available_transitions("in_fulfilment", True, staff=False) == []
    assert available_transitions("rejected", True, staff=True) == []


def test_areas():
    assert area_for(["tenant_admin", "agent"]) == "admin"
    assert area_for(["group_lead"]) == "agent"
    assert area_for(["customer_manager"]) == "customer"
    assert area_for([]) is None


def test_change_workflow_transitions():
    from app.services.change_workflow import (
        InvalidChangeTransition,
        validate_change_transition,
    )

    validate_change_transition("new", "in_progress")
    validate_change_transition("in_progress", "received")
    validate_change_transition("received", "closed")
    validate_change_transition("new", "cancelled")
    with pytest.raises(InvalidChangeTransition):
        validate_change_transition("new", "closed")


def test_knowledge_workflow_transitions():
    from app.services.knowledge import InvalidKBTransition, validate_kb_transition

    validate_kb_transition("draft", "in_review")
    validate_kb_transition("in_review", "published")
    validate_kb_transition("published", "retired")
    with pytest.raises(InvalidKBTransition):
        validate_kb_transition("draft", "published")


def test_priority_matrix_default_matches_original_ticket_mapping():
    from app.services.priority_matrix import DEFAULT_MATRIX

    assert DEFAULT_MATRIX[("high", "high")] == "urgent"
    assert DEFAULT_MATRIX[("high", "low")] == "normal"
    assert DEFAULT_MATRIX[("medium", "low")] == "low"
    assert DEFAULT_MATRIX[("low", "low")] == "low"
