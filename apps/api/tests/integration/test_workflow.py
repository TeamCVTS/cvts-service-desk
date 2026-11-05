"""Ticket journey, reopen/resolution history, transfers, SLA persistence and DB-level guards.
NOT EXECUTED in the authoring sandbox (no PostgreSQL there): run with TEST_DATABASE_URL set."""
import uuid
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import asyncpg
import pytest

from tests.integration._harness import auth
from tests.integration.test_security import make_world, raise_ticket

pytestmark = pytest.mark.integration
SAST = ZoneInfo("Africa/Johannesburg")


async def status(client, tid, user, to, **body):
    return await client.patch(f"/tickets/{tid}/status", json={"status": to, **body}, headers=auth(user))


async def world_with_staff(w):
    W = await make_world(w)
    # a dual-group agent for the triage -> support journey
    W.tri_agent = await w.user(); await w.member(W.t1, W.tri_agent, "agent")
    await w.join(W.t1, W.triage1, W.tri_agent); await w.join(W.t1, W.g_support, W.tri_agent)
    return W


async def test_full_incident_journey(client, w, conn):
    W = await world_with_staff(w)
    t = await raise_ticket(client, W.req_a); tid = t["ticket_id"]
    assert t["status"] == "new" and t["channel"] == "portal" and t["group_id"] == str(W.triage1)
    assert t["reference"] >= 1001

    assert (await status(client, tid, W.tri_agent, "triage")).status_code == 200
    r = await client.post(f"/tickets/{tid}/transfer", json={"group_id": str(W.g_support), "reason": "Needs 2nd line"}, headers=auth(W.tri_agent))
    assert r.status_code == 200 and r.json()["group_id"] == str(W.g_support)

    assert (await client.patch(f"/tickets/{tid}/assignee", json={"assignee_user_id": str(W.agent)}, headers=auth(W.agent))).status_code == 200
    assert (await status(client, tid, W.agent, "in_progress")).status_code == 200
    assert (await client.post(f"/tickets/{tid}/activities", json={"kind": "internal", "body": "root cause: dock"}, headers=auth(W.agent))).status_code == 201
    assert (await client.get(f"/tickets/{tid}", headers=auth(W.agent))).json()["first_response_at"] is None  # internal note != response
    assert (await client.post(f"/tickets/{tid}/activities", json={"kind": "public", "body": "We are on it"}, headers=auth(W.agent))).status_code == 201
    assert (await client.get(f"/tickets/{tid}", headers=auth(W.agent))).json()["first_response_at"] is not None

    r = await status(client, tid, W.agent, "resolved")                      # summary mandatory
    assert r.status_code == 422
    r = await status(client, tid, W.agent, "resolved", resolution_summary="Replaced dock")
    assert r.status_code == 200 and r.json()["first_resolved_at"] is not None

    # client confirms
    assert (await status(client, tid, W.req_b, "closed")).status_code == 404              # someone else
    r = await status(client, tid, W.req_a, "closed"); assert r.status_code == 200 and r.json()["status"] == "closed"
    assert (await status(client, tid, W.req_a, "cancelled")).status_code in (403, 422)     # clients cannot do arbitrary moves

    acts = (await client.get(f"/tickets/{tid}/activities", headers=auth(W.req_a))).json()
    assert [a["kind"] for a in acts].count("internal") == 0 and len(acts) >= 5
    audit = {r["action"] for r in await conn.fetch("select action from audit_event where entity_id=$1", uuid.UUID(tid))}
    assert {"create", "transfer", "assign", "status_change", "resolve", "close"} <= audit


async def test_client_cannot_perform_staff_actions(client, w, conn):
    W = await world_with_staff(w)
    t = await raise_ticket(client, W.req_a); tid = t["ticket_id"]
    assert (await status(client, tid, W.req_a, "triage")).status_code in (403, 422)
    assert (await client.post(f"/tickets/{tid}/transfer", json={"group_id": str(W.g_support), "reason": "x"}, headers=auth(W.req_a))).status_code == 403
    assert (await client.patch(f"/tickets/{tid}/assignee", json={"assignee_user_id": str(W.agent)}, headers=auth(W.req_a))).status_code == 403


async def test_assignment_rules(client, w, conn):
    W = await world_with_staff(w)
    t = await raise_ticket(client, W.req_a); tid = t["ticket_id"]
    await client.post(f"/tickets/{tid}/transfer", json={"group_id": str(W.g_support), "reason": "route"}, headers=auth(W.admin))
    patch = lambda who, target: client.patch(f"/tickets/{tid}/assignee", json={"assignee_user_id": str(target)}, headers=auth(who))  # noqa: E731
    assert (await patch(W.agent, W.lead)).status_code == 403              # agent cannot assign others
    assert (await patch(W.lead, W.agent)).status_code == 200              # group lead can
    assert (await patch(W.lead, W.agent_net)).status_code == 422          # assignee must be in the ticket's group
    assert (await patch(W.lead, W.req_a)).status_code == 422              # nor a non-staff user (membership rule)
    assert (await patch(W.lead, uuid.uuid4())).status_code == 422         # nor a random id


async def test_transfer_preserves_age_sla_and_history(client, w, conn):
    W = await world_with_staff(w)
    await conn.execute("insert into sla_policy(tenant_id,name,response_minutes,resolution_minutes) values($1,'Default',60,480)", W.t1)
    t = await raise_ticket(client, W.req_a); tid = uuid.UUID(t["ticket_id"])
    before = await conn.fetchrow("select t.created_at, s.response_due_at, s.resolution_due_at from ticket t join ticket_sla s using(ticket_id) where ticket_id=$1", tid)
    n_acts = await conn.fetchval("select count(*) from ticket_activity where ticket_id=$1", tid)

    r = await client.post(f"/tickets/{tid}/transfer", json={"group_id": str(W.g_support), "reason": "  "}, headers=auth(W.admin))
    assert r.status_code == 422                                           # reason required
    for dest in (W.g_support, W.g_network):
        assert (await client.post(f"/tickets/{tid}/transfer", json={"group_id": str(dest), "reason": f"to {dest}"}, headers=auth(W.admin))).status_code == 200
    assert (await client.post(f"/tickets/{tid}/transfer", json={"group_id": str(W.g_network), "reason": "again"}, headers=auth(W.admin))).status_code == 422  # same group

    after = await conn.fetchrow("select t.created_at, s.response_due_at, s.resolution_due_at from ticket t join ticket_sla s using(ticket_id) where ticket_id=$1", tid)
    assert dict(before) == dict(after)                                    # age and deadlines untouched
    assert await conn.fetchval("select count(*) from ticket_activity where ticket_id=$1", tid) == n_acts + 2
    hist = await conn.fetch("select from_group_id,to_group_id from ticket_group_history where ticket_id=$1 order by transferred_at", tid)
    assert [(h["from_group_id"], h["to_group_id"]) for h in hist] == [(W.triage1, W.g_support), (W.g_support, W.g_network)]
    # a group from another tenant is not a valid target
    foreign = await w.group(W.t2, "Foreign")
    assert (await client.post(f"/tickets/{tid}/transfer", json={"group_id": str(foreign), "reason": "x"}, headers=auth(W.admin))).status_code == 404


async def resolve(client, tid, user, summary="fixed"):
    r = await status(client, tid, user, "resolved", resolution_summary=summary)
    assert r.status_code == 200, r.text
    return r.json()


async def to_in_progress_in_support(client, W, tid):
    await client.post(f"/tickets/{tid}/transfer", json={"group_id": str(W.g_support), "reason": "r"}, headers=auth(W.admin))
    assert (await status(client, tid, W.agent, "triage")).status_code == 200
    assert (await status(client, tid, W.agent, "in_progress")).status_code == 200


async def test_reopen_preserves_resolution_evidence_and_creates_new_cycle(client, w, conn):
    W = await world_with_staff(w)
    t = await raise_ticket(client, W.req_a); tid = t["ticket_id"]; U = uuid.UUID(tid)
    created = (await client.get(f"/tickets/{tid}", headers=auth(W.admin))).json()["created_at"]
    await to_in_progress_in_support(client, W, tid)
    first = await resolve(client, tid, W.agent, "first fix")
    first_resolved_at, first_ever = first["resolved_at"], first["first_resolved_at"]

    assert (await status(client, tid, W.req_a, "in_progress")).status_code == 422          # reason required
    r = await status(client, tid, W.req_a, "in_progress", status_reason="Still failing")
    assert r.status_code == 200
    body = r.json()
    assert body["reopened_count"] == 1 and body["resolved_at"] is None and body["status"] == "in_progress"
    assert body["first_resolved_at"] == first_ever and body["created_at"] == created      # evidence + age preserved

    c1 = await conn.fetchrow("select * from ticket_resolution_history where ticket_id=$1 and cycle_no=1", U)
    assert c1["resolved_at"].isoformat().replace("+00:00", "Z")[:19] == first_resolved_at.replace("+00:00", "Z")[:19]
    assert c1["resolution_summary"] == "first fix" and c1["reopen_reason"] == "Still failing" and c1["reopened_by"] == W.req_a
    c2 = await conn.fetchrow("select * from ticket_resolution_history where ticket_id=$1 and cycle_no=2", U)
    assert c2 and c2["opened_reason"] == "Still failing" and c2["resolved_at"] is None

    second = await resolve(client, tid, W.agent, "second fix")
    assert second["first_resolved_at"] == first_ever                                      # original never overwritten
    cycles = (await client.get(f"/tickets/{tid}/resolution-history", headers=auth(W.req_a))).json()
    assert [c["cycle_no"] for c in cycles] == [1, 2]
    assert cycles[0]["resolution_summary"] == "first fix" and cycles[1]["resolution_summary"] == "second fix"
    # the complete timeline survived
    kinds = [a["body"] for a in (await client.get(f"/tickets/{tid}/activities", headers=auth(W.req_a))).json()]
    assert any("Resolved (cycle 1)" in k for k in kinds) and any("Reopened (cycle 2)" in k for k in kinds) and any("Resolved (cycle 2)" in k for k in kinds)
    assert await conn.fetchval("select count(*) from audit_event where entity_id=$1 and action='reopen'", U) == 1


async def test_multiple_reopen_and_resolve_cycles_preserve_every_resolution(client, w, conn):
    """Three full cycles: every earlier resolution (time, resolver, summary) and reopen (who/why) survives."""
    W = await world_with_staff(w)
    t = await raise_ticket(client, W.req_a); tid = t["ticket_id"]; U = uuid.UUID(tid)
    await to_in_progress_in_support(client, W, tid)
    first = await resolve(client, tid, W.agent, "fix #1")
    assert (await status(client, tid, W.req_a, "in_progress", status_reason="regressed once")).status_code == 200
    await resolve(client, tid, W.agent, "fix #2")
    assert (await status(client, tid, W.req_a, "in_progress", status_reason="regressed twice")).status_code == 200
    final = await resolve(client, tid, W.agent, "fix #3")
    assert final["reopened_count"] == 2 and final["first_resolved_at"] == first["first_resolved_at"]

    rows = await conn.fetch("select cycle_no,resolution_summary,resolved_by,reopen_reason,reopened_by,opened_reason from ticket_resolution_history where ticket_id=$1 order by cycle_no", U)
    assert [r["cycle_no"] for r in rows] == [1, 2, 3]
    assert [r["resolution_summary"] for r in rows] == ["fix #1", "fix #2", "fix #3"]
    assert all(r["resolved_by"] == W.agent for r in rows)
    assert [r["reopen_reason"] for r in rows] == ["regressed once", "regressed twice", None]
    assert [r["reopened_by"] for r in rows[:2]] == [W.req_a, W.req_a] and rows[2]["reopened_by"] is None
    assert [r["opened_reason"] for r in rows] == [None, "regressed once", "regressed twice"]
    stamps = await conn.fetch("select resolved_at, opened_at from ticket_resolution_history where ticket_id=$1 order by cycle_no", U)
    assert all(a["resolved_at"] >= a["opened_at"] for a in stamps)
    assert stamps[0]["resolved_at"] < stamps[1]["opened_at"] <= stamps[1]["resolved_at"] < stamps[2]["opened_at"]   # strictly ordered timeline
    bodies = [a["body"] for a in (await client.get(f"/tickets/{tid}/activities", headers=auth(W.admin))).json()]
    for needle in ("Resolved (cycle 1)", "Reopened (cycle 2)", "Resolved (cycle 2)", "Reopened (cycle 3)", "Resolved (cycle 3)"):
        assert any(needle in b for b in bodies), needle                      # complete timeline, nothing erased
    assert await fails_sql(conn, "update ticket_resolution_history set resolved_at = now() where ticket_id=$1 and cycle_no=2", U)


async def fails_sql(conn, sql, *args):
    try:
        async with conn.transaction():
            await conn.execute(sql, *args)
    except asyncpg.PostgresError:
        return True
    return False


async def test_reopen_window_is_enforced_and_configurable(client, w, conn):
    W = await world_with_staff(w)
    assert (await conn.fetchval("select settings->>'reopen_window_days' from tenant where tenant_id=$1", W.t1)) == "7"  # default
    t = await raise_ticket(client, W.req_a); tid = t["ticket_id"]
    await to_in_progress_in_support(client, W, tid); await resolve(client, tid, W.agent)

    await conn.execute("update tenant set settings = settings || '{\"reopen_window_days\": 0}' where tenant_id=$1", W.t1)
    r = await status(client, tid, W.req_a, "in_progress", status_reason="late")
    assert r.status_code == 403 and "window" in r.json()["detail"]
    assert (await status(client, tid, W.agent, "in_progress", status_reason="late")).status_code == 403   # plain agent: no override
    assert (await status(client, tid, W.lead, "in_progress", status_reason="customer escalated")).status_code == 200  # group lead may override


async def test_closed_ticket_can_be_reopened_by_client_within_window(client, w):
    W = await world_with_staff(w)
    t = await raise_ticket(client, W.req_a); tid = t["ticket_id"]
    await to_in_progress_in_support(client, W, tid); await resolve(client, tid, W.agent)
    assert (await status(client, tid, W.req_a, "closed")).status_code == 200
    assert (await status(client, tid, W.req_a, "in_progress", status_reason="regressed")).status_code == 200


# ---------- SLA persistence ----------
async def test_sla_deadlines_use_business_calendar(client, w, conn):
    W = await world_with_staff(w)
    await conn.execute("insert into sla_policy(tenant_id,name,response_minutes,resolution_minutes) values($1,'Default',60,480)", W.t1)
    t = await raise_ticket(client, W.req_a)
    due = datetime.fromisoformat(t["resolution_due_at"]).astimezone(SAST)
    created = datetime.fromisoformat(t["created_at"]).astimezone(SAST)
    assert due > created and due.weekday() < 5 and 8 <= due.hour <= 17
    assert (due.hour, due.minute) <= (17, 0)
    hol = await conn.fetchval("select count(*) from holiday h join business_calendar c using(calendar_id) where c.tenant_id=$1", W.t1)
    assert hol >= 40                                                                   # SA holidays seeded per tenant


async def test_customer_specific_policy_wins(client, w, conn):
    W = await world_with_staff(w)
    await conn.execute("insert into sla_policy(tenant_id,name,response_minutes,resolution_minutes) values($1,'Default',60,480)", W.t1)
    await conn.execute("insert into sla_policy(tenant_id,name,customer_id,response_minutes,resolution_minutes) values($1,'VIP',$2,15,60)", W.t1, W.cust_a)
    a, b = await raise_ticket(client, W.req_a), await raise_ticket(client, W.req_b)
    pol = lambda tid: conn.fetchval("select p.name from ticket_sla s join sla_policy p using(policy_id) where ticket_id=$1", uuid.UUID(tid))  # noqa: E731
    assert await pol(a["ticket_id"]) == "VIP" and await pol(b["ticket_id"]) == "Default"


async def test_default_policy_does_not_pause_on_waiting_states(client, w, conn):
    W = await world_with_staff(w)
    await conn.execute("insert into sla_policy(tenant_id,name,response_minutes,resolution_minutes) values($1,'Default',60,480)", W.t1)
    t = await raise_ticket(client, W.req_a); tid = t["ticket_id"]
    await to_in_progress_in_support(client, W, tid)
    assert (await status(client, tid, W.agent, "waiting_on_requester")).status_code == 200
    assert (await status(client, tid, W.agent, "in_progress")).status_code == 200
    assert await conn.fetchval("select count(*) from sla_pause where ticket_id=$1", uuid.UUID(tid)) == 0


async def test_configured_pause_is_recorded_and_extends_deadline(client, w, conn):
    W = await world_with_staff(w)
    await conn.execute("insert into sla_policy(tenant_id,name,response_minutes,resolution_minutes,pause_statuses) values($1,'Pausing',60,480,'{waiting_on_requester}')", W.t1)
    t = await raise_ticket(client, W.req_a); tid = t["ticket_id"]; U = uuid.UUID(tid)
    await to_in_progress_in_support(client, W, tid)
    assert (await status(client, tid, W.agent, "waiting_on_requester")).status_code == 200
    assert await conn.fetchval("select count(*) from sla_pause where ticket_id=$1 and ended_at is null", U) == 1
    assert (await status(client, tid, W.agent, "in_progress")).status_code == 200
    assert await conn.fetchval("select count(*) from sla_pause where ticket_id=$1 and ended_at is not null", U) == 1


# ---------- database-level guards (cannot be bypassed by a buggy route) ----------
async def _fails(conn, sql, *args):
    with pytest.raises(asyncpg.PostgresError):
        async with conn.transaction():
            await conn.execute(sql, *args)


async def test_database_guards(client, w, conn):
    W = await world_with_staff(w)
    t = await raise_ticket(client, W.req_a); U = uuid.UUID(t["ticket_id"])
    await to_in_progress_in_support(client, W, t["ticket_id"]); await resolve(client, t["ticket_id"], W.agent)

    await _fails(conn, "update ticket set created_at = created_at - interval '1 day' where ticket_id=$1", U)
    await _fails(conn, "update ticket set first_resolved_at = now() where ticket_id=$1", U)
    await _fails(conn, "update ticket_resolution_history set resolved_at = now() where ticket_id=$1 and cycle_no=1", U)
    await _fails(conn, "delete from ticket_resolution_history where ticket_id=$1", U)
    await _fails(conn, "update ticket_activity set body='tampered' where ticket_id=$1", U)
    await _fails(conn, "update audit_event set action='x' where entity_id=$1", U)
    await _fails(conn, "delete from audit_event where entity_id=$1", U)
    await _fails(conn, "truncate audit_event")


async def test_tenant_consistency_constraints(client, w, conn):
    W = await world_with_staff(w)
    foreign_group = await w.group(W.t2, "Foreign")
    foreign_cust = await w.customer(W.t2, "FC")
    args = (W.t1, 9001)
    await _fails(conn, "insert into ticket(tenant_id,reference,title,description,group_id) values($1,$2,'t','d',$3)", *args, foreign_group)
    await _fails(conn, "insert into ticket(tenant_id,reference,title,description,customer_id) values($1,$2,'t','d',$3)", *args, foreign_cust)
    await _fails(conn, "insert into ticket(tenant_id,reference,title,description,requester_contact_id) values($1,$2,'t','d',$3)", *args, uuid.uuid4())
    await _fails(conn, "insert into ticket(tenant_id,reference,title,description,assignee_user_id) values($1,$2,'t','d',$3)", *args, W.req_a)  # non-staff assignee
    await _fails(conn, "insert into group_member(tenant_id,group_id,user_id) values($1,$2,$3)", W.t1, W.g_support, W.req_a)                 # requester in a group
    await _fails(conn, "insert into group_member(tenant_id,group_id,user_id) values($1,$2,$3)", W.t2, W.g_support, W.agent)                 # tenant/group mismatch
    await _fails(conn, "insert into customer_manager_assignment(tenant_id,user_id,customer_id) values($1,$2,$3)", W.t1, W.mgr_a, foreign_cust)
    await _fails(conn, "update resolver_group set lead_user_id=$2 where group_id=$1", W.g_support, W.req_a)                                 # lead must be lead/admin
    await _fails(conn, "insert into resolver_group(tenant_id,name,is_triage) values($1,'Second triage',true)", W.t1)                         # one triage group per tenant
    await _fails(conn, "insert into sla_policy(tenant_id,name,response_minutes,resolution_minutes) values($1,'a',0,10)", W.t1)              # target must be > 0
    await conn.execute("insert into sla_policy(tenant_id,name,response_minutes,resolution_minutes) values($1,'one',10,10)", W.t1)
    await _fails(conn, "insert into sla_policy(tenant_id,name,response_minutes,resolution_minutes) values($1,'dup',20,20)", W.t1)           # ambiguous duplicate scope
