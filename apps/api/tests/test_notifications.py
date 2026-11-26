from uuid import uuid4
import pytest

from app.models.service_request import ServiceRequest
from app.models.ticket import Ticket
from app.services.notifications import (
    OutboundEmail,
    build_sr_created_emails,
    build_sr_decision_emails,
    build_sr_status_emails,
    build_ticket_assigned_emails,
    build_ticket_created_emails,
    build_ticket_public_reply_emails,
    build_ticket_resolved_emails,
    build_ticket_routed_emails,
    send_batch,
)


def _sample_ticket() -> Ticket:
    return Ticket(
        ticket_id=uuid4(),
        tenant_id=uuid4(),
        reference=1042,
        type="incident",
        title="VPN connection fails",
        description="Cannot connect from home office",
        status="new",
        priority="high",
        requester_name="Jane Doe",
        requester_email="jane@customer.example",
    )


def test_ticket_created_emails_include_requester_and_group():
    ticket = _sample_ticket()
    msgs = build_ticket_created_emails(ticket, ["netops@cvts.example"])
    assert len(msgs) == 2
    assert msgs[0].to == "jane@customer.example"
    assert "#1042" in msgs[0].subject
    assert "/portal/tickets/" in msgs[0].text_body
    assert msgs[1].to == "netops@cvts.example"
    assert "/agent/tickets/" in msgs[1].text_body


def test_ticket_public_reply_assignment_routing_and_resolution():
    ticket = _sample_ticket()
    ticket.resolution_summary = "Reset <VPN> token"

    reply_msgs = build_ticket_public_reply_emails(ticket, "Try reconnecting <now>", "Agent Smith")
    assert len(reply_msgs) == 1
    assert "&lt;now&gt;" in reply_msgs[0].html_body

    assign_msgs = build_ticket_assigned_emails(ticket, "agent@cvts.example")
    assert len(assign_msgs) == 1
    assert assign_msgs[0].to == "agent@cvts.example"

    route_msgs = build_ticket_routed_emails(ticket, "Network Ops", "Firewall issue", ["netops@cvts.example"])
    assert len(route_msgs) == 1
    assert "Firewall issue" in route_msgs[0].text_body

    res_msgs = build_ticket_resolved_emails(ticket)
    assert len(res_msgs) == 1
    assert "Reset <VPN> token" in res_msgs[0].text_body
    assert "Reset &lt;VPN&gt; token" in res_msgs[0].html_body


def test_service_request_lifecycle_emails():
    sr = ServiceRequest(
        request_id=uuid4(),
        tenant_id=uuid4(),
        reference=305,
        item_name="Laptop Request",
        title="Laptop Request: MacBook Pro",
        status="submitted",
        priority="normal",
        needs_approval=True,
        requester_name="Jane Doe",
        requester_email="jane@customer.example",
    )
    created_msgs = build_sr_created_emails(sr, ["lead@cvts.example"])
    assert {m.to for m in created_msgs} == {"jane@customer.example", "lead@cvts.example"}

    sr.status = "approved"
    sr.approval_decision = "approved"
    sr.approval_reason = "Approved for Q4 onboarding"
    decision_msgs = build_sr_decision_emails(sr, ["fulfilment@cvts.example"])
    assert {m.to for m in decision_msgs} == {"jane@customer.example", "fulfilment@cvts.example"}

    sr.status = "fulfilled"
    status_msgs = build_sr_status_emails(sr, [])
    assert len(status_msgs) == 1
    assert status_msgs[0].to == "jane@customer.example"


@pytest.mark.asyncio
async def test_send_batch_deduplicates_recipients(monkeypatch):
    sent: list[OutboundEmail] = []

    async def fake_send(msg: OutboundEmail) -> None:
        sent.append(msg)

    monkeypatch.setattr("app.services.notifications.send_email", fake_send)
    msg = OutboundEmail(to="Jane@Customer.Example", subject="Test", text_body="Hi", html_body="<p>Hi</p>")
    await send_batch([msg, msg])
    assert len(sent) == 1

    # ------------------------------------------------------------------ Endpoint integration tests
@pytest.fixture
def captured_emails(monkeypatch):
    """Capture every OutboundEmail dispatched via BackgroundTasks during an API call."""
    sent: list[OutboundEmail] = []

    async def fake_send_email(msg: OutboundEmail) -> None:
        sent.append(msg)

    monkeypatch.setattr("app.services.notifications.send_email", fake_send_email)
    return sent


def test_ticket_notifications_end_to_end_and_privacy(world, captured_emails):
    ann = world["ann"]
    agent = world["agent"]
    agent2 = world["agent2"]
    outsider = world["outsider"]

    # 1. Customer creates ticket -> requester receives confirmation
    res = ann.post("/tickets", {"title": "Email integration test", "description": "Testing mailpit"})
    assert res.status_code == 201
    ticket = res.json()
    tid = ticket["ticket_id"]
    ref = ticket["reference"]

    assert len(captured_emails) == 1
    assert captured_emails[0].to == "ann@acme.test"
    assert f"#{ref}" in captured_emails[0].subject

    # 2. Agent posts INTERNAL note -> ZERO emails sent (strict privacy guarantee)
    captured_emails.clear()
    res = agent.post(
        f"/tickets/{tid}/activities",
        {"kind": "internal", "body": "Secret internal investigation"},
    )
    assert res.status_code == 201
    assert len(captured_emails) == 0

    # 3. Agent posts PUBLIC reply -> requester receives email with reply text
    res = agent.post(
        f"/tickets/{tid}/activities",
        {"kind": "public", "body": "Please reboot your router"},
    )
    assert res.status_code == 201
    assert len(captured_emails) == 1
    assert captured_emails[0].to == "ann@acme.test"
    assert "Please reboot your router" in captured_emails[0].text_body

    # 4. Agent assigns ticket to agent2 -> agent2 receives assignment email (and outsider never does)
    captured_emails.clear()
    res = agent.patch(f"/tickets/{tid}/assignee", {"assignee_user_id": str(agent2.id)})
    assert res.status_code == 200
    assert [m.to for m in captured_emails] == [agent2.email]
    assert outsider.email not in [m.to for m in captured_emails]

    # 5. Agent resolves ticket -> requester receives resolution summary email
    assert agent.patch(f"/tickets/{tid}/status", {"status": "triage"}).status_code == 200
    assert agent.patch(f"/tickets/{tid}/status", {"status": "in_progress"}).status_code == 200
    captured_emails.clear()
    res = agent.patch(
        f"/tickets/{tid}/status",
        {"status": "resolved", "resolution_summary": "Router reboot fixed link"},
    )
    assert res.status_code == 200
    assert len(captured_emails) == 1
    assert captured_emails[0].to == "ann@acme.test"
    assert "Router reboot fixed link" in captured_emails[0].text_body


def test_service_request_approval_notifications_and_self_approval_exclusion(world, captured_emails):
    ann = world["ann"]
    lead = world["lead"]
    outsider = world["outsider"]

    # 1. Customer submits approval-required SR -> requester + tenant approvers emailed (never outsider)
    res = ann.post(
        "/service-requests",
        {"item_id": str(world["item_appr"]), "answers": {"spec": "16in"}},
    )
    assert res.status_code == 201
    sr = res.json()
    req_id = sr["request_id"]
    sr_ref = sr["reference"]

    recipients = {m.to for m in captured_emails}
    assert "ann@acme.test" in recipients
    assert lead.email in recipients
    assert outsider.email not in recipients

    # 2. Move to pending_approval and approve -> requester receives decision email
    captured_emails.clear()
    res = lead.post(f"/service-requests/{req_id}/transition", {"to": "pending_approval"})
    assert res.status_code == 200

    captured_emails.clear()
    res = lead.post(
        f"/service-requests/{req_id}/decision",
        {"decision": "approved", "reason": "Approved for project work"},
    )
    assert res.status_code == 200
    requester_msgs = [m for m in captured_emails if m.to == "ann@acme.test"]
    assert len(requester_msgs) == 1
    assert f"SR-{sr_ref}" in requester_msgs[0].subject
    assert "Approved for project work" in requester_msgs[0].text_body

    # 3. Approver submits their OWN request -> excluded from approver email list
    captured_emails.clear()
    res = lead.post(
        "/service-requests",
        {"item_id": str(world["item_appr"]), "answers": {"spec": "14in"}},
    )
    assert res.status_code == 201
    approval_prompts = [m for m in captured_emails if "Approval Required" in m.subject]
    assert lead.email not in {m.to for m in approval_prompts}
