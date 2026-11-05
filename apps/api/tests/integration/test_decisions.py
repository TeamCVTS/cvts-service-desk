"""Phase-2 policy decisions against a real database: legacy roles, break-glass, holidays,
automatic closure. NOT EXECUTED in the authoring sandbox (no PostgreSQL there)."""
import uuid
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import asyncpg
import pytest

from tests.integration._harness import auth
from tests.integration.test_security import make_world, raise_ticket
from tests.integration.test_workflow import resolve, status, to_in_progress_in_support, world_with_staff

pytestmark = pytest.mark.integration
SAST, UTC = ZoneInfo("Africa/Johannesburg"), timezone.utc
REASON = "Investigating production incident INC-1042"


async def fails(conn, sql, *args):
    with pytest.raises(asyncpg.PostgresError):
        async with conn.transaction():
            await conn.execute(sql, *args)


# ======================= 1. legacy roles =======================
@pytest.mark.parametrize("role,perm", [
    ("process_owner", "catalogue.manage_owned"),
    ("knowledge_author", "kb.author"),
    ("knowledge_approver", "kb.approve"),
])
async def test_legacy_role_grants_nothing_until_an_admin_assigns_the_mapped_permission(client, w, role, perm):
    W = await make_world(w)
    u = await w.user(); await w.member(W.t1, u, role)

    assert (await client.get("/me", headers=auth(u))).status_code == 403            # existing legacy user: no access
    assert (await client.get("/tickets", headers=auth(u))).status_code == 403

    assert (await client.put(f"/admin/users/{u}/permissions/{perm}", headers=auth(W.agent))).status_code == 403  # not an admin
    assert (await client.put(f"/admin/users/{u}/permissions/{perm}", headers=auth(W.admin))).status_code == 204

    me = await client.get("/me", headers=auth(u))
    assert me.status_code == 200 and me.json()["permissions"] == [perm]
    assert (await client.get("/tickets", headers=auth(u))).json() == []            # mapped permission != ticket access
    assert (await client.get("/customers", headers=auth(u))).json() == []

    assert (await client.delete(f"/admin/users/{u}/permissions/{perm}", headers=auth(W.admin))).status_code == 204
    assert (await client.get("/me", headers=auth(u))).status_code == 403            # revoked at once


async def test_grant_rules_for_legacy_roles(client, w, conn):
    W = await make_world(w)
    author = await w.user(); await w.member(W.t1, author, "knowledge_author")
    # wrong mapping for the held legacy role
    assert (await client.put(f"/admin/users/{author}/permissions/kb.approve", headers=auth(W.admin))).status_code == 422
    # a general permission cannot be granted to a user with no supported role
    assert (await client.put(f"/admin/users/{author}/permissions/tickets.read_all", headers=auth(W.admin))).status_code == 422
    # user from another tenant / unknown permission
    assert (await client.put(f"/admin/users/{W.t2_admin}/permissions/kb.author", headers=auth(W.admin))).status_code == 404
    assert (await client.put(f"/admin/users/{W.agent}/permissions/tickets.update", headers=auth(W.admin))).status_code == 422
    # supported-role users do NOT inherit legacy-mapped permissions even if one is forced in
    assert (await client.put(f"/admin/users/{W.agent}/permissions/kb.author", headers=auth(W.admin))).status_code == 422
    await conn.execute("insert into permission_grant(tenant_id,user_id,permission) values($1,$2,'kb.author')", W.t1, W.agent)
    assert "kb.author" not in (await client.get("/me", headers=auth(W.agent))).json()["permissions"]


# ======================= 2. platform break-glass =======================
async def bg_world(w):
    W = await make_world(w)
    W.t_platform = await w.tenant(f"platform-{uuid.uuid4().hex[:6]}")
    W.padmin = await w.user(); await w.member(W.t_platform, W.padmin, "platform_admin")
    return W


async def open_bg(client, W, level="read", minutes=30, reason=REASON, tenant=None, user=None):
    return await client.post("/platform/break-glass", headers=auth(user or W.padmin), json={
        "tenant_id": str(tenant or W.t1), "reason": reason, "duration_minutes": minutes, "access_level": level})


def bg(user, sid):
    return {**auth(user), "X-Break-Glass-Session": str(sid)}


async def test_platform_admin_has_no_standing_access_to_tenant_data(client, w):
    W = await bg_world(w)
    t = await raise_ticket(client, W.req_a)
    assert (await client.get("/tickets", headers=auth(W.padmin))).json() == []               # own (platform) tenant: nothing
    assert (await client.get(f"/tickets/{t['ticket_id']}", headers=auth(W.padmin))).status_code == 404
    assert (await client.get("/me", headers={**auth(W.padmin), "X-Tenant-ID": str(W.t1)})).status_code == 403
    assert (await client.get("/customers", headers=auth(W.padmin))).json() == []


async def test_break_glass_requires_reason_bounded_duration_and_platform_admin(client, w):
    W = await bg_world(w)
    assert (await open_bg(client, W, reason="short")).status_code == 422
    assert (await open_bg(client, W, reason="   ")).status_code == 422
    assert (await open_bg(client, W, minutes=1)).status_code == 422
    assert (await open_bg(client, W, minutes=100_000)).status_code == 422
    assert (await open_bg(client, W, level="root")).status_code == 422
    assert (await open_bg(client, W, tenant=uuid.uuid4())).status_code == 404
    for who in (W.admin, W.agent, W.req_a, W.mgr_a):                                       # tenant admins are NOT platform admins
        assert (await open_bg(client, W, user=who)).status_code == 403


async def test_read_session_gives_scoped_read_only_access_and_is_fully_recorded(client, w, conn):
    W = await bg_world(w)
    t = await raise_ticket(client, W.req_a); tid = t["ticket_id"]
    await conn.execute("update ticket set group_id=$2 where ticket_id=$1", uuid.UUID(tid), W.g_support)
    await client.post(f"/tickets/{tid}/activities", json={"kind": "internal", "body": "INTERNAL-NOTE"}, headers=auth(W.agent))

    r = await open_bg(client, W, "read"); assert r.status_code == 201, r.text
    sid = r.json()["session_id"]; h = bg(W.padmin, sid)
    assert r.json()["access_level"] == "read" and r.json()["reason"] == REASON

    assert any(x["ticket_id"] == tid for x in (await client.get("/tickets", headers=h)).json())
    assert "INTERNAL-NOTE" in (await client.get(f"/tickets/{tid}/activities", headers=h)).text   # investigation access
    me = (await client.get("/me", headers=h)).json()
    assert me["break_glass_session_id"] == sid and me["tenant_id"] == str(W.t1) and me["roles"] == ["platform_admin"]
    # read level cannot change anything
    assert (await client.post(f"/tickets/{tid}/activities", json={"kind": "public", "body": "x"}, headers=h)).status_code == 403
    assert (await status(client, tid, W.padmin, "triage")).status_code == 404                  # (no header => no access)
    assert (await client.patch(f"/tickets/{tid}/status", json={"status": "triage"}, headers=h)).status_code == 403
    # never administration, never other tenants, never a second session
    assert (await client.post("/groups", json={"name": "X"}, headers=h)).status_code == 403
    assert (await client.patch("/admin/settings", json={"auto_close_days": 3}, headers=h)).status_code == 403
    assert (await client.put(f"/admin/users/{W.agent}/permissions/tickets.read_all", headers=h)).status_code == 403
    assert (await open_bg(client, W, tenant=W.t2, user=W.padmin) ).status_code == 201          # a separate session for another tenant is a new, audited act
    assert (await client.get("/platform/break-glass", headers=h)).status_code == 403          # cannot chain sessions from inside one
    assert (await client.get("/me", headers={**h, "X-Tenant-ID": str(W.t2)})).status_code == 400

    # the record: who, tenant, reason, start/end, every request with its outcome
    s = await conn.fetchrow("select * from break_glass_session where session_id=$1", uuid.UUID(sid))
    assert (s["admin_user_id"], s["tenant_id"], s["reason"]) == (W.padmin, W.t1, REASON) and s["expires_at"] > s["started_at"]
    acts = await conn.fetch("select method,path,status_code from break_glass_action where session_id=$1 order by occurred_at", uuid.UUID(sid))
    assert len(acts) >= 8 and all(a["status_code"] is not None for a in acts)
    assert ("POST", "/groups", 403) in [(a["method"], a["path"], a["status_code"]) for a in acts]
    opened = await conn.fetchval("select count(*) from audit_event where action='break_glass_open' and break_glass_session_id=$1", uuid.UUID(sid))
    assert opened == 1                                                                         # opening is in the TENANT's audit trail


async def test_write_session_can_act_on_tickets_and_every_change_is_audited_with_the_session(client, w, conn):
    W = await bg_world(w)
    t = await raise_ticket(client, W.req_a); tid = t["ticket_id"]
    sid = (await open_bg(client, W, "write")).json()["session_id"]; h = bg(W.padmin, sid)
    r = await client.post(f"/tickets/{tid}/transfer", json={"group_id": str(W.g_support), "reason": "Support-initiated fix"}, headers=h)
    assert r.status_code == 200, r.text
    assert (await client.post(f"/tickets/{tid}/activities", json={"kind": "public", "body": "Platform support here"}, headers=h)).status_code == 201
    linked = await conn.fetch("select action from audit_event where break_glass_session_id=$1 and entity_id=$2", uuid.UUID(sid), uuid.UUID(tid))
    assert {"transfer"} <= {x["action"] for x in linked}
    assert (await client.put(f"/groups/{W.g_support}/members/{W.agent_net}", headers=h)).status_code == 403   # no administration


async def test_session_expires_automatically(client, w, conn):
    W = await bg_world(w)
    sid = await conn.fetchval(
        """insert into break_glass_session(admin_user_id,tenant_id,reason,access_level,started_at,expires_at)
           values($1,$2,$3,'read', now() - interval '2 hours', now() - interval '1 hour') returning session_id""",
        W.padmin, W.t1, REASON)
    assert (await client.get("/tickets", headers=bg(W.padmin, sid))).status_code == 403
    live = (await open_bg(client, W, minutes=5)).json()["session_id"]
    assert (await client.get("/tickets", headers=bg(W.padmin, live))).status_code == 200
    # expires_at is immutable by design (guard trigger), so the exact-expiry boundary is covered by the unit tests


async def test_manual_end_revocation_and_other_peoples_sessions(client, w, conn):
    W = await bg_world(w)
    other_admin = await w.user(); await w.member(W.t_platform, other_admin, "platform_admin")
    sid = (await open_bg(client, W)).json()["session_id"]; h = bg(W.padmin, sid)
    assert (await client.get("/tickets", headers=bg(other_admin, sid))).status_code == 403           # someone else's session
    assert (await client.get("/tickets", headers=bg(W.padmin, uuid.uuid4()))).status_code == 403     # same answer for unknown ids
    assert (await open_bg(client, W)).status_code == 409                                              # one live session per tenant
    assert (await client.delete(f"/platform/break-glass/{sid}", headers=auth(other_admin))).status_code == 404
    assert (await client.delete(f"/platform/break-glass/{sid}", headers=auth(W.padmin))).status_code == 204
    assert (await client.get("/tickets", headers=h)).status_code == 403                               # dead immediately
    s = await conn.fetchrow("select ended_at,end_reason from break_glass_session where session_id=$1", uuid.UUID(sid))
    assert s["ended_at"] is not None and s["end_reason"] == "manual"

    sid2 = (await open_bg(client, W)).json()["session_id"]
    await conn.execute("update tenant_membership set is_active=false where user_id=$1", W.padmin)   # demoted
    assert (await client.get("/tickets", headers=bg(W.padmin, sid2))).status_code == 403


async def test_tenant_can_see_who_accessed_it_and_why(client, w):
    W = await bg_world(w)
    t = await raise_ticket(client, W.req_a)
    sid = (await open_bg(client, W)).json()["session_id"]
    await client.get(f"/tickets/{t['ticket_id']}", headers=bg(W.padmin, sid))
    seen = (await client.get("/admin/break-glass", headers=auth(W.admin))).json()
    assert [x["reason"] for x in seen] == [REASON]
    acts = (await client.get(f"/admin/break-glass/{sid}/actions", headers=auth(W.admin))).json()
    assert any(a["path"] == f"/tickets/{t['ticket_id']}" for a in acts)
    assert (await client.get("/admin/break-glass", headers=auth(W.agent))).status_code == 403
    assert (await client.get("/admin/break-glass", headers=auth(W.t2_admin))).json() == []          # other tenants see nothing
    assert (await client.get(f"/admin/break-glass/{sid}/actions", headers=auth(W.t2_admin))).status_code == 404


async def test_break_glass_evidence_is_immutable(client, w, conn):
    W = await bg_world(w)
    sid = uuid.UUID((await open_bg(client, W)).json()["session_id"])
    await client.get("/me", headers=bg(W.padmin, sid))
    await fails(conn, "update break_glass_session set reason='nothing to see here, honest' where session_id=$1", sid)
    await fails(conn, "update break_glass_session set expires_at = expires_at + interval '1 hour' where session_id=$1", sid)
    await fails(conn, "delete from break_glass_session where session_id=$1", sid)
    await fails(conn, "delete from break_glass_action where session_id=$1", sid)
    await fails(conn, "update break_glass_action set path='/x' where session_id=$1", sid)
    await fails(conn, "insert into break_glass_session(admin_user_id,tenant_id,reason,expires_at) values($1,$2,'too short',now()+interval '1 hour')", W.padmin, W.t1)
    await fails(conn, "insert into break_glass_session(admin_user_id,tenant_id,reason,expires_at) values($1,$2,$3,now()+interval '9 hours')", W.padmin, W.t1, REASON)  # > 8h cap
    await fails(conn, "insert into break_glass_session(admin_user_id,tenant_id,reason,expires_at) values($1,$2,$3,now()+interval '1 hour')", W.admin, W.t1, REASON)  # not a platform admin


# ======================= 3. ad-hoc & service-specific holidays =======================
async def default_calendar(client, who):
    return (await client.get("/calendars", headers=auth(who))).json()[0]["calendar_id"]


async def test_holiday_administration_permissions_and_rules(client, w, conn):
    W = await make_world(w)
    cal = await default_calendar(client, W.admin)
    d = (date.today() + timedelta(days=40)).isoformat()
    for who in (W.agent, W.lead, W.req_a, W.mgr_a):
        assert (await client.get("/calendars", headers=auth(who))).status_code == 403
        assert (await client.post(f"/calendars/{cal}/holidays", json={"holiday_date": d, "name": "x"}, headers=auth(who))).status_code == 403
    r = await client.post(f"/calendars/{cal}/holidays", json={"holiday_date": d, "name": "Company shutdown"}, headers=auth(W.admin))
    assert r.status_code == 201 and r.json()["is_adhoc"] and r.json()["is_active"], r.text
    hid = r.json()["holiday_id"]
    assert (await client.post(f"/calendars/{cal}/holidays", json={"holiday_date": d, "name": "dup"}, headers=auth(W.admin))).status_code == 409
    r = await client.patch(f"/calendars/{cal}/holidays/{hid}", json={"name": "Company shutdown (extended)"}, headers=auth(W.admin))
    assert r.status_code == 200 and r.json()["name"].endswith("(extended)")
    assert (await client.delete(f"/calendars/{cal}/holidays/{hid}", headers=auth(W.admin))).json()["is_active"] is False
    assert (await client.post(f"/calendars/{cal}/holidays", json={"holiday_date": d, "name": "again"}, headers=auth(W.admin))).status_code == 201  # same date allowed once the old one is inactive
    assert len((await client.get(f"/calendars/{cal}/holidays?include_inactive=true", headers=auth(W.admin))).json()) >= 4

    public = await conn.fetchval("select holiday_id from holiday where calendar_id=$1 and not is_adhoc limit 1", uuid.UUID(cal))
    assert (await client.patch(f"/calendars/{cal}/holidays/{public}", json={"name": "x"}, headers=auth(W.admin))).status_code == 422
    assert (await client.delete(f"/calendars/{cal}/holidays/{public}", headers=auth(W.admin))).status_code == 422
    assert (await client.get("/calendars", headers=auth(W.t2_admin))).json()[0]["calendar_id"] != cal      # separate calendars
    assert (await client.post(f"/calendars/{cal}/holidays", json={"holiday_date": d, "name": "x"}, headers=auth(W.t2_admin))).status_code == 404
    other_service = await w.service(W.t2, "Other tenant svc")
    assert (await client.post(f"/calendars/{cal}/holidays", json={"holiday_date": d, "name": "x", "service_id": str(other_service)}, headers=auth(W.admin))).status_code == 422

    actions = {r["action"] for r in await conn.fetch("select action from audit_event where entity_type='holiday' and tenant_id=$1", W.t1)}
    assert {"create", "update", "deactivate"} <= actions                                                  # all changes audited


async def test_holiday_changes_move_open_ticket_deadlines_using_the_applicable_calendar(client, w, conn):
    W = await world_with_staff(w)
    await conn.execute("insert into sla_policy(tenant_id,name,response_minutes,resolution_minutes) values($1,'Default',60,480)", W.t1)
    svc = await w.service(W.t1, "Payroll")
    plain, on_service = await raise_ticket(client, W.req_a), await raise_ticket(client, W.req_b)
    await conn.execute("update ticket set service_id=$2 where ticket_id=$1", uuid.UUID(on_service["ticket_id"]), svc)
    cal = await default_calendar(client, W.admin)

    due = lambda t: client.get(f"/tickets/{t['ticket_id']}", headers=auth(W.admin))                       # noqa: E731
    d0_plain = datetime.fromisoformat((await due(plain)).json()["resolution_due_at"])
    d0_svc = datetime.fromisoformat((await due(on_service)).json()["resolution_due_at"])
    holiday_day = d0_plain.astimezone(SAST).date().isoformat()   # a working day, by construction

    # service-specific once-off holiday: only the ticket on that service moves
    r = await client.post(f"/calendars/{cal}/holidays", json={"holiday_date": holiday_day, "name": "Payroll freeze", "service_id": str(svc)}, headers=auth(W.admin))
    assert r.status_code == 201, r.text
    d1_plain = datetime.fromisoformat((await due(plain)).json()["resolution_due_at"])
    d1_svc = datetime.fromisoformat((await due(on_service)).json()["resolution_due_at"])
    assert d1_plain == d0_plain                       # tenant calendar unaffected for other services
    assert d1_svc > d0_svc and d1_svc.astimezone(SAST).date().isoformat() != holiday_day
    assert r.json()["tickets_recalculated"] >= 1

    # tenant-wide once-off holiday: everything moves (and a created_at/age is never touched)
    created_before = (await due(plain)).json()["created_at"]
    tw = await client.post(f"/calendars/{cal}/holidays", json={"holiday_date": holiday_day, "name": "Office closed"}, headers=auth(W.admin))
    assert tw.status_code == 201
    d2_plain = datetime.fromisoformat((await due(plain)).json()["resolution_due_at"])
    assert d2_plain > d0_plain and (await due(plain)).json()["created_at"] == created_before

    # deactivating restores the original deadline
    assert (await client.delete(f"/calendars/{cal}/holidays/{tw.json()['holiday_id']}", headers=auth(W.admin))).status_code == 200
    assert datetime.fromisoformat((await due(plain)).json()["resolution_due_at"]) == d0_plain
    assert (await client.delete(f"/calendars/{cal}/holidays/{r.json()['holiday_id']}", headers=auth(W.admin))).status_code == 200
    assert datetime.fromisoformat((await due(on_service)).json()["resolution_due_at"]) == d0_svc


async def test_new_tickets_use_the_calendar_with_the_holiday(client, w, conn):
    W = await world_with_staff(w)
    await conn.execute("insert into sla_policy(tenant_id,name,response_minutes,resolution_minutes) values($1,'Default',60,480)", W.t1)
    cal = await default_calendar(client, W.admin)
    baseline = await raise_ticket(client, W.req_a)
    day = datetime.fromisoformat((await client.get(f"/tickets/{baseline['ticket_id']}", headers=auth(W.admin))).json()["resolution_due_at"]).astimezone(SAST).date().isoformat()
    await client.post(f"/calendars/{cal}/holidays", json={"holiday_date": day, "name": "Closed"}, headers=auth(W.admin))
    later = await raise_ticket(client, W.req_a, title="after holiday created")
    assert datetime.fromisoformat(later["resolution_due_at"]).astimezone(SAST).date().isoformat() != day


# ======================= 4. automatic closure =======================
async def run_job(session_maker, now=None):
    from app.services.auto_close import run_auto_close

    async with session_maker() as s:
        return await run_auto_close(s, now)


async def test_defaults_and_settings_api(client, w, conn):
    W = await make_world(w)
    st = (await client.get("/admin/settings", headers=auth(W.admin))).json()
    assert st["auto_close_days"] == 7 and st["auto_close_warning_hours"] == 24 and st["reopen_window_days"] == 7
    assert (await client.patch("/admin/settings", json={"auto_close_days": 10}, headers=auth(W.agent))).status_code == 403
    assert (await client.patch("/admin/settings", json={"auto_close_days": 400}, headers=auth(W.admin))).status_code == 422
    assert (await client.patch("/admin/settings", json={"auto_close_days": 2, "auto_close_warning_hours": 48}, headers=auth(W.admin))).status_code == 422
    assert (await client.patch("/admin/settings", json={}, headers=auth(W.admin))).status_code == 422
    ok = await client.patch("/admin/settings", json={"auto_close_days": 14, "auto_close_warning_hours": 48}, headers=auth(W.admin))
    assert ok.status_code == 200 and ok.json()["auto_close_days"] == 14 and ok.json()["reopen_window_days"] == 7   # untouched keys preserved
    assert await conn.fetchval("select count(*) from audit_event where entity_type='tenant_settings' and tenant_id=$1", W.t1) == 1


async def test_notice_then_closure_preserves_history_and_allows_reopen(client, w, conn, session_maker):
    W = await world_with_staff(w)
    tid = await w.aged_resolved_ticket(W.t1, W.cust_a, W.contact_a, W.g_support, resolved_days_ago=8)   # already past 7 days
    now = datetime.now(UTC)

    r1 = await run_job(session_maker, now)
    assert r1["warned"] >= 1 and r1["closed"] == 0                                  # warn first, never close unwarned
    row = await conn.fetchrow("select status from ticket where ticket_id=$1", tid)
    assert row["status"] == "resolved"
    notes = await conn.fetch("select channel,template,payload from notification where ticket_id=$1", tid)
    assert {n["channel"] for n in notes} == {"in_app", "email"} and all(n["template"] == "ticket_auto_close_warning" for n in notes)
    assert await conn.fetchval("select auto_close_warned_at is not null from ticket_resolution_history where ticket_id=$1 and cycle_no=1", tid)
    assert "closed automatically" in (await client.get(f"/tickets/{tid}/activities", headers=auth(W.req_a))).text   # requester sees the notice

    r_again = await run_job(session_maker, now + timedelta(hours=1))                # still inside the notice period
    assert r_again["closed"] == 0 and await conn.fetchval("select count(*) from notification where ticket_id=$1", tid) == 2   # no duplicate notices

    r2 = await run_job(session_maker, now + timedelta(hours=25))                    # notice period fully elapsed
    assert r2["closed"] >= 1
    t = await conn.fetchrow("select status,closed_at,resolved_at,resolution_summary,first_resolved_at from ticket where ticket_id=$1", tid)
    assert t["status"] == "closed" and t["resolution_summary"] == "Fixed long ago" and t["first_resolved_at"] is not None
    c1 = await conn.fetchrow("select closed_reason,closed_by,resolved_at,resolution_summary from ticket_resolution_history where ticket_id=$1 and cycle_no=1", tid)
    assert c1["closed_reason"] == "auto_closed" and c1["closed_by"] is None and c1["resolution_summary"] == "Fixed long ago"
    acts = (await client.get(f"/tickets/{tid}/activities", headers=auth(W.req_a))).json()
    assert any("Automatically closed" in a["body"] for a in acts) and len(acts) >= 2                      # timeline preserved + extended
    assert await conn.fetchval("select count(*) from audit_event where entity_id=$1 and action in ('auto_close_warning','auto_close')", tid) == 2

    # the requester can reopen within the reopening window; history gains cycle 2
    r = await status(client, str(tid), W.req_a, "in_progress", status_reason="Not actually fixed")
    assert r.status_code == 200 and r.json()["reopened_count"] == 1
    cycles = await conn.fetch("select cycle_no,closed_reason,reopen_reason from ticket_resolution_history where ticket_id=$1 order by cycle_no", tid)
    assert [c["cycle_no"] for c in cycles] == [1, 2] and cycles[0]["reopen_reason"] == "Not actually fixed"


async def test_requester_response_prevents_automatic_closure(client, w, conn, session_maker):
    W = await world_with_staff(w)
    tid = await w.aged_resolved_ticket(W.t1, W.cust_a, W.contact_a, W.g_support, resolved_days_ago=8)
    assert (await client.post(f"/tickets/{tid}/activities", json={"kind": "public", "body": "Still happening, please look again"}, headers=auth(W.req_a))).status_code == 201
    await run_job(session_maker, datetime.now(UTC) + timedelta(days=2))
    await run_job(session_maker, datetime.now(UTC) + timedelta(days=3))
    assert await conn.fetchval("select status from ticket where ticket_id=$1", tid) == "resolved"
    assert await conn.fetchval("select count(*) from notification where ticket_id=$1", tid) == 0
    # a staff reply is NOT a requester response
    tid2 = await w.aged_resolved_ticket(W.t1, W.cust_b, W.contact_b, W.g_support, resolved_days_ago=8)
    await client.post(f"/tickets/{tid2}/activities", json={"kind": "public", "body": "Closing note from us"}, headers=auth(W.agent))
    await run_job(session_maker)
    assert await conn.fetchval("select count(*) from notification where ticket_id=$1", tid2) == 2


async def test_period_is_configurable_and_can_be_disabled(client, w, conn, session_maker):
    W = await world_with_staff(w)
    tid = await w.aged_resolved_ticket(W.t1, W.cust_a, W.contact_a, W.g_support, resolved_days_ago=8)
    assert (await client.patch("/admin/settings", json={"auto_close_days": 30}, headers=auth(W.admin))).status_code == 200
    await run_job(session_maker, datetime.now(UTC) + timedelta(days=1))
    assert await conn.fetchval("select count(*) from notification where ticket_id=$1", tid) == 0     # 8d < 30d - 24h
    assert (await client.patch("/admin/settings", json={"auto_close_days": 0}, headers=auth(W.admin))).status_code == 200
    await run_job(session_maker, datetime.now(UTC) + timedelta(days=90))
    assert await conn.fetchval("select status from ticket where ticket_id=$1", tid) == "resolved"    # disabled
    assert (await client.patch("/admin/settings", json={"auto_close_days": 7, "auto_close_warning_hours": 24}, headers=auth(W.admin))).status_code == 200
    r = await run_job(session_maker)
    assert r["warned"] >= 1


async def test_only_resolved_tickets_and_tenants_are_isolated(client, w, conn, session_maker):
    W = await world_with_staff(w)
    open_t = await raise_ticket(client, W.req_a)                                                   # new ticket
    await run_job(session_maker, datetime.now(UTC) + timedelta(days=60))
    assert (await client.get(f"/tickets/{open_t['ticket_id']}", headers=auth(W.admin))).json()["status"] == "new"
    await conn.execute("update tenant set settings = settings || '{\"auto_close_days\": 0}' where tenant_id=$1", W.t2)
    t2c = await w.customer(W.t2, "T2C"); t2k = await w.contact(W.t2, t2c, "Tina"); t2g = await w.group(W.t2, "T2 desk")
    t2_ticket = await w.aged_resolved_ticket(W.t2, t2c, t2k, t2g, 30)
    await run_job(session_maker)
    assert await conn.fetchval("select status from ticket where ticket_id=$1", t2_ticket) == "resolved"   # that tenant disabled it


async def test_job_entrypoint_runs_end_to_end(client, w, conn, session_maker):
    W = await world_with_staff(w)
    await w.aged_resolved_ticket(W.t1, W.cust_a, W.contact_a, W.g_support, resolved_days_ago=8)
    from app.jobs.auto_close import run_once

    out = await run_once()
    assert set(out) >= {"warned", "closed", "break_glass_sessions_expired"} and out["warned"] >= 1
