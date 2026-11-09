"""End-to-end API behaviour against a real database."""
import pytest

from tests.conftest import sql


# ---------------------------------------------------------------- areas & access
def test_me_reports_area(world):
    assert world["admin"].get("/me").json()["area"] == "admin"
    assert world["agent"].get("/me").json()["area"] == "agent"
    assert world["lead"].get("/me").json()["area"] == "agent"
    me = world["ann"].get("/me").json()
    assert me["area"] == "customer" and me["contact"]["customer_name"] == "Acme"


def test_unauthenticated_and_roleless(world):
    c = world["client"]
    assert c.get("/tickets").status_code == 401
    assert c.get("/tickets", headers={"Authorization": "Bearer nonsense"}).status_code == 401
    assert world["nobody"].get("/tickets").status_code == 403


@pytest.mark.parametrize("path", ["/users", "/audit"])
def test_admin_only_reads(world, path):
    assert world["admin"].get(path).status_code == 200
    assert world["agent"].get(path).status_code == 403
    assert world["ann"].get(path).status_code == 403


def test_staff_only_reads(world):
    for path in ("/dashboard", "/customers", "/staff", "/groups", "/sla-policies", "/contacts"):
        assert world["agent"].get(path).status_code == 200, path
        assert world["ann"].get(path).status_code == 403, path


def test_agent_cannot_configure(world):
    a = world["agent"]
    assert a.post("/customers", {"code": "X", "name": "X"}).status_code == 403
    assert a.post("/groups", {"name": "G"}).status_code == 403
    assert a.post("/sla-policies", {"name": "S", "response_minutes": 1, "resolution_minutes": 2}).status_code == 403
    assert a.post("/catalogue", {"name": "Z"}).status_code == 403


def test_tenant_isolation(world):
    t = world["ann"].post("/tickets", {"title": "Printer", "description": "jam"}).json()
    out = world["outsider"]
    assert out.get(f"/tickets/{t['ticket_id']}").status_code == 404
    assert out.get("/tickets").json() == []
    assert out.get("/customers").json() == []
    assert out.get("/catalogue").json() == []


# ---------------------------------------------------------------- tickets
def test_ticket_lifecycle(world):
    ann, agent, admin = world["ann"], world["agent"], world["admin"]
    t = ann.post("/tickets", {"title": "VPN down", "description": "cannot connect", "priority": "high"})
    assert t.status_code == 201, t.text
    t = t.json()
    tid = t["ticket_id"]
    assert t["status"] == "new" and t["channel"] == "portal" and t["customer_name"] == "Acme"
    assert t["response_due_at"] and t["resolution_due_at"], "SLA snapshot expected"
    assert t["allowed_next"] == []

    # customer cannot triage or change state
    assert ann.patch(f"/tickets/{tid}/status", {"status": "triage"}).status_code == 403
    assert ann.patch(f"/tickets/{tid}", {"priority": "urgent"}).status_code == 403

    # staff path
    assert agent.patch(f"/tickets/{tid}/status", {"status": "resolved", "resolution_summary": "x"}).status_code == 422
    assert agent.patch(f"/tickets/{tid}/status", {"status": "triage"}).status_code == 200
    r = agent.patch(f"/tickets/{tid}/assignee", {"assignee_user_id": str(agent.id)})
    assert r.json()["assignee_name"] == "Alex Agent"
    assert agent.patch(f"/tickets/{tid}/assignee", {"assignee_user_id": str(world["ann"].id)}).status_code == 422

    # waiting needs a reason
    agent.patch(f"/tickets/{tid}/status", {"status": "in_progress"})
    assert agent.patch(f"/tickets/{tid}/status", {"status": "waiting_on_requester"}).status_code == 422
    assert agent.patch(f"/tickets/{tid}/status", {"status": "waiting_on_requester", "status_reason": "need logs"}).status_code == 200

    # internal note hidden from customer; customer reply returns it to in_progress
    agent.post(f"/tickets/{tid}/activities", {"kind": "internal", "body": "secret"})
    agent.post(f"/tickets/{tid}/activities", {"kind": "public", "body": "Please send logs"})
    kinds = [a["kind"] for a in ann.get(f"/tickets/{tid}/activities").json()]
    assert "internal" not in kinds and "public" in kinds
    assert any(a["body"] == "secret" for a in agent.get(f"/tickets/{tid}/activities").json())
    assert ann.post(f"/tickets/{tid}/activities", {"kind": "internal", "body": "x"}).status_code == 403
    ann.post(f"/tickets/{tid}/activities", {"kind": "public", "body": "attached"})
    assert agent.get(f"/tickets/{tid}").json()["status"] == "in_progress"
    assert agent.get(f"/tickets/{tid}").json()["response_result"] == "met"

    # resolve, then customer reopens with reason or confirms
    res = agent.patch(f"/tickets/{tid}/status", {"status": "resolved", "resolution_summary": "Reset gateway"})
    assert res.status_code == 200 and res.json()["allowed_next"] == ["closed", "in_progress"]
    ann_view = ann.get(f"/tickets/{tid}").json()
    assert ann_view["allowed_next"] == ["closed", "in_progress"]
    assert ann.patch(f"/tickets/{tid}/status", {"status": "in_progress"}).status_code == 422
    re = ann.patch(f"/tickets/{tid}/status", {"status": "in_progress", "status_reason": "still broken"})
    assert re.status_code == 200 and re.json()["reopened_count"] == 1
    agent.patch(f"/tickets/{tid}/status", {"status": "resolved", "resolution_summary": "Replaced client"})
    assert ann.patch(f"/tickets/{tid}/status", {"status": "closed"}).json()["status"] == "closed"

    # audit trail recorded
    actions = {e["action"] for e in admin.get("/audit?entity_type=ticket").json() if e["entity_id"] == tid}
    assert {"create", "status_change", "assign"} <= actions


def test_ticket_visibility_between_customers(world):
    t = world["ann"].post("/tickets", {"title": "Mine", "description": "d"}).json()
    tid = t["ticket_id"]
    assert world["al"].get(f"/tickets/{tid}").status_code == 404       # same org, not the requester
    assert world["bob"].get(f"/tickets/{tid}").status_code == 404      # other org
    assert world["mgr"].get(f"/tickets/{tid}").status_code == 200      # customer manager sees the org
    assert tid not in [x["ticket_id"] for x in world["al"].get("/tickets").json()]
    assert tid in [x["ticket_id"] for x in world["mgr"].get("/tickets").json()]
    assert tid not in [x["ticket_id"] for x in world["bob"].get("/tickets").json()]


def test_triage_patch_matrix_group_and_sla(world):
    agent = world["agent"]
    t = world["ann"].post("/tickets", {"title": "Slow", "description": "d"}).json()
    tid = t["ticket_id"]
    first_due = t["resolution_due_at"]
    r = agent.patch(f"/tickets/{tid}", {"impact": "high", "urgency": "high"}).json()
    assert r["priority"] == "urgent" and r["resolution_due_at"] != first_due   # urgent policy: 4h
    r = agent.patch(f"/tickets/{tid}", {"group_id": str(world["group"])}).json()
    assert r["group_name"] == "Desk"
    # moving between groups needs a reason
    assert agent.patch(f"/tickets/{tid}", {"group_id": str(world["group2"])}).status_code == 422
    r = agent.patch(f"/tickets/{tid}", {"group_id": str(world["group2"]), "group_reason": "network fault"}).json()
    assert r["group_name"] == "Net"


def test_agent_creates_for_contact_and_filters(world):
    agent = world["agent"]
    t = agent.post("/tickets", {
        "title": "Phone broken", "description": "d", "requester_contact_id": str(world["cb1"]),
        "impact": "low", "urgency": "low",
    })
    assert t.status_code == 201, t.text
    t = t.json()
    assert t["customer_name"] == "Bolt" and t["priority"] == "low" and t["channel"] == "agent"
    ids = lambda q: [x["ticket_id"] for x in agent.get(f"/tickets?{q}").json()]
    assert t["ticket_id"] in ids(f"customer_id={world['cust_b']}")
    assert t["ticket_id"] in ids("unassigned=true&status=open")
    assert t["ticket_id"] in ids(f"q={t['reference']}")
    assert t["ticket_id"] not in ids(f"customer_id={world['cust_a']}")
    # a customer can't raise a ticket on someone else's behalf or log non-incidents
    assert world["ann"].post("/tickets", {"title": "x", "description": "y", "type": "change"}).status_code == 403


# ---------------------------------------------------------------- service requests
def test_catalogue_visibility(world):
    names = [i["name"] for i in world["ann"].get("/catalogue").json()]
    assert "Laptop" in names and "Retired thing" not in names
    assert "Retired thing" in [i["name"] for i in world["admin"].get("/catalogue?all=true").json()]
    assert "Retired thing" not in [i["name"] for i in world["agent"].get("/catalogue?all=true").json()]


def test_request_with_approval_end_to_end(world):
    ann, agent, admin, lead = world["ann"], world["agent"], world["admin"], world["lead"]
    bad = ann.post("/service-requests", {"item_id": str(world["item_appr"]), "answers": {"spec": "nope"}})
    assert bad.status_code == 422
    assert ann.post("/service-requests", {"item_id": str(world["item_appr"]), "answers": {}}).status_code == 422

    r = ann.post("/service-requests", {"item_id": str(world["item_appr"]), "answers": {"spec": "16in"}, "notes": "urgent-ish"})
    assert r.status_code == 201, r.text
    r = r.json()
    rid = r["request_id"]
    assert r["status"] == "submitted" and r["title"] == "Laptop: 16in" and len(r["tasks"]) == 2
    assert r["details"][-1] == {"label": "Additional notes", "value": "urgent-ish"}
    assert r["allowed_next"] == ["cancelled"]

    # others can't see it
    assert world["al"].get(f"/service-requests/{rid}").status_code == 404
    assert world["bob"].get(f"/service-requests/{rid}").status_code == 404
    assert world["mgr"].get(f"/service-requests/{rid}").status_code == 200

    # customer can't progress it, agent sends for approval
    assert ann.post(f"/service-requests/{rid}/transition", {"to": "in_fulfilment"}).status_code == 422
    assert agent.post(f"/service-requests/{rid}/transition", {"to": "in_fulfilment"}).status_code == 422  # approval required first
    assert agent.post(f"/service-requests/{rid}/transition", {"to": "pending_approval"}).json()["status"] == "pending_approval"

    # an agent may not approve; admin/lead may; reject needs reason
    assert agent.post(f"/service-requests/{rid}/decision", {"decision": "approved"}).status_code == 403
    assert ann.post(f"/service-requests/{rid}/decision", {"decision": "approved"}).status_code == 403
    assert agent.get(f"/service-requests/{rid}").json()["can_decide"] is False
    assert admin.get(f"/service-requests/{rid}").json()["can_decide"] is True
    ok = admin.post(f"/service-requests/{rid}/decision", {"decision": "approved", "reason": "Budget ok"}).json()
    assert ok["status"] == "approved" and ok["approval"]["by"] == "Ada Admin"

    # fulfilment: tasks gate completion
    started = agent.post(f"/service-requests/{rid}/transition", {"to": "in_fulfilment"}).json()
    assert started["assignee_name"] == "Alex Agent"
    assert agent.post(f"/service-requests/{rid}/transition", {"to": "fulfilled"}).status_code == 422
    for t in started["tasks"]:
        assert agent.patch(f"/service-requests/{rid}/tasks/{t['task_id']}", {"done": True}).status_code == 200
    assert ann.patch(f"/service-requests/{rid}/tasks/{started['tasks'][0]['task_id']}", {"done": False}).status_code == 403
    assert agent.post(f"/service-requests/{rid}/transition", {"to": "fulfilled"}).json()["status"] == "fulfilled"
    assert agent.post(f"/service-requests/{rid}/transition", {"to": "closed"}).json()["status"] == "closed"

    # internal notes never reach the customer
    agent.post(f"/service-requests/{rid}/activities", {"kind": "internal", "body": "vendor delay"})
    assert "vendor delay" not in str(ann.get(f"/service-requests/{rid}").json())
    assert "vendor delay" in str(agent.get(f"/service-requests/{rid}").json())


def test_request_rejection_and_cancel_rules(world):
    ann, agent, admin = world["ann"], world["agent"], world["admin"]
    rid = ann.post("/service-requests", {"item_id": str(world["item_appr"]), "answers": {"spec": "14in"}}).json()["request_id"]
    agent.post(f"/service-requests/{rid}/transition", {"to": "pending_approval"})
    assert admin.post(f"/service-requests/{rid}/decision", {"decision": "rejected"}).status_code == 422
    rej = admin.post(f"/service-requests/{rid}/decision", {"decision": "rejected", "reason": "No budget"}).json()
    assert rej["status"] == "rejected" and rej["allowed_next"] == []
    assert agent.post(f"/service-requests/{rid}/transition", {"to": "in_fulfilment"}).status_code == 422

    rid2 = ann.post("/service-requests", {"item_id": str(world["item_appr"]), "answers": {"spec": "14in"}}).json()["request_id"]
    assert ann.post(f"/service-requests/{rid2}/transition", {"to": "cancelled"}).status_code == 422  # reason needed
    assert ann.post(f"/service-requests/{rid2}/transition", {"to": "cancelled", "reason": "changed mind"}).json()["status"] == "cancelled"


def test_request_without_approval_and_self_approval(world):
    agent, admin = world["agent"], world["admin"]
    rid = world["ann"].post("/service-requests", {"item_id": str(world["item_free"]), "answers": {}}).json()["request_id"]
    assert agent.post(f"/service-requests/{rid}/transition", {"to": "in_fulfilment"}).json()["status"] == "in_fulfilment"

    # an admin cannot approve a request they raised themselves
    mine = admin.post("/service-requests", {"item_id": str(world["item_appr"]), "answers": {"spec": "14in"}}).json()
    admin.post(f"/service-requests/{mine['request_id']}/transition", {"to": "pending_approval"})
    assert admin.post(f"/service-requests/{mine['request_id']}/decision", {"decision": "approved"}).status_code == 403
    assert world["lead"].post(f"/service-requests/{mine['request_id']}/decision", {"decision": "approved"}).status_code == 200


def test_request_lists_scoped(world):
    ids = lambda who: {r["request_id"] for r in world[who].get("/service-requests").json()}
    ann_req = world["ann"].post("/service-requests", {"item_id": str(world["item_free"]), "answers": {}}).json()["request_id"]
    assert ann_req in ids("ann") and ann_req in ids("mgr") and ann_req in ids("agent")
    assert ann_req not in ids("al") and ann_req not in ids("bob") and ann_req not in ids("outsider")


# ---------------------------------------------------------------- admin
def test_user_management(world):
    admin = world["admin"]
    r = admin.post("/users", {"email": "new.agent@test.local", "full_name": "Nia Agent", "password": "Passw0rd!x", "roles": ["agent"], "group_ids": [str(world["group"])]})
    assert r.status_code == 201, r.text
    u = r.json()
    assert u["area"] == "agent" and u["group_ids"] == [str(world["group"])]
    assert admin.post("/users", {"email": "NEW.agent@test.local", "full_name": "Dup", "password": "Passw0rd!x", "roles": ["agent"]}).status_code == 409
    # customer users need an organisation and get linked to a contact
    assert admin.post("/users", {"email": "c1@test.local", "full_name": "C One", "password": "Passw0rd!x", "roles": ["requester"]}).status_code == 422
    c = admin.post("/users", {"email": "c1@test.local", "full_name": "C One", "password": "Passw0rd!x", "roles": ["requester"], "customer_id": str(world["cust_b"])})
    assert c.status_code == 201 and c.json()["customer_name"] == "Bolt"
    assert admin.post("/users", {"email": "mix@test.local", "full_name": "Mix", "password": "Passw0rd!x", "roles": ["agent", "requester"], "customer_id": str(world["cust_b"])}).status_code == 422

    # the new agent shows up for assignment and can be promoted, then deactivated
    assert u["user_id"] in [s["user_id"] for s in world["agent"].get("/staff").json()]
    p = admin.patch(f"/users/{u['user_id']}", {"roles": ["group_lead"]}).json()
    assert p["roles"] == ["group_lead"]
    d = admin.patch(f"/users/{u['user_id']}", {"is_active": False}).json()
    assert d["is_active"] is False
    assert u["user_id"] not in [s["user_id"] for s in world["agent"].get("/staff").json()]


def test_admin_cannot_lock_themselves_out(world):
    admin = world["admin"]
    me = str(admin.id)
    assert admin.patch(f"/users/{me}", {"is_active": False}).status_code == 422
    assert admin.patch(f"/users/{me}", {"roles": ["agent"]}).status_code == 422


def test_deactivated_user_loses_access_immediately(world):
    admin = world["admin"]
    uid = admin.post("/users", {"email": "temp@test.local", "full_name": "Temp", "password": "Passw0rd!x", "roles": ["agent"]}).json()["user_id"]
    from uuid import UUID
    from tests.conftest import Actor
    temp = Actor(world["client"], UUID(uid), "temp@test.local")
    assert temp.get("/tickets").status_code == 200
    admin.patch(f"/users/{uid}", {"is_active": False})
    assert temp.get("/tickets").status_code == 403


def test_groups_catalogue_sla_admin(world):
    admin = world["admin"]
    g = admin.post("/groups", {"name": "Apps team"})
    assert g.status_code == 201
    gid = g.json()["group_id"]
    assert admin.post("/groups", {"name": "Apps team"}).status_code == 409
    assert admin.put(f"/groups/{gid}/members", {"user_ids": [str(world["agent"].id)]}).json()["member_ids"] == [str(world["agent"].id)]
    assert admin.put(f"/groups/{gid}/members", {"user_ids": [str(world["ann"].id)]}).status_code == 422

    item = admin.post("/catalogue", {
        "name": "Badge", "needs_approval": False, "title_field": "who",
        "fields": [{"key": "who", "label": "Who", "kind": "text", "required": True}], "tasks": ["Print badge"],
    })
    assert item.status_code == 201, item.text
    iid = item.json()["item_id"]
    assert admin.post("/catalogue", {"name": "Bad", "fields": [{"key": "c", "label": "C", "kind": "select"}]}).status_code == 422
    v2 = admin.patch(f"/catalogue/{iid}", {"tasks": ["Print badge", "Hand over"]}).json()
    assert v2["version"] == 2
    admin.patch(f"/catalogue/{iid}", {"status": "retired"})
    assert "Badge" not in [i["name"] for i in world["ann"].get("/catalogue").json()]

    # SLA: ambiguous duplicate scope rejected, response must not exceed resolution
    assert admin.post("/sla-policies", {"name": "dup", "priority": "normal", "response_minutes": 10, "resolution_minutes": 20}).status_code == 409
    assert admin.post("/sla-policies", {"name": "bad", "priority": "low", "response_minutes": 50, "resolution_minutes": 20}).status_code == 422
    ok = admin.post("/sla-policies", {"name": "Acme urgent", "customer_id": str(world["cust_a"]), "priority": "urgent", "response_minutes": 15, "resolution_minutes": 120})
    assert ok.status_code == 201 and ok.json()["customer_name"] == "Acme"


def test_customers_and_contacts_admin(world):
    admin = world["admin"]
    c = admin.post("/customers", {"code": "Z9", "name": "Zed Co"})
    assert c.status_code == 201
    cid = c.json()["customer_id"]
    assert admin.post("/customers", {"code": "Z9", "name": "Again"}).status_code == 409
    assert admin.patch(f"/customers/{cid}", {"name": "Zed Company"}).json()["name"] == "Zed Company"
    k = admin.post(f"/customers/{cid}/contacts", {"name": "Zoe", "email": "Zoe@Zed.test"})
    assert k.status_code == 201 and k.json()["email"] == "zoe@zed.test"
    assert [x["name"] for x in world["agent"].get(f"/customers/{cid}/contacts").json()] == ["Zoe"]
    assert admin.patch(f"/customers/{cid}/status", {"status": "inactive"}).json()["status"] == "inactive"


def test_dashboard(world):
    d = world["agent"].get("/dashboard").json()
    assert d["tickets"]["open"] >= 1 and "age_bands" in d["tickets"]
    assert d["requests"]["open"] >= 1
