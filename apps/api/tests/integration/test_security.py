"""Phase-2 security proofs against a real database (Section 7 of the brief).
NOT EXECUTED in the authoring sandbox (no PostgreSQL there): run with TEST_DATABASE_URL set."""
import os
import uuid
from pathlib import Path

import pytest

from tests.integration._harness import auth, make_token

pytestmark = pytest.mark.integration


async def make_world(w):
    """Two tenants; T1 has two customers, groups, and one user per role."""
    W = type("W", (), {})()
    W.t1, W.t2 = await w.tenant(f"t1-{uuid.uuid4().hex[:6]}"), await w.tenant(f"t2-{uuid.uuid4().hex[:6]}")
    W.cust_a, W.cust_b = await w.customer(W.t1, "A"), await w.customer(W.t1, "B")
    W.cust_c = await w.customer(W.t2, "C")
    W.g_support, W.g_network = await w.group(W.t1, "Support"), await w.group(W.t1, "Network")
    W.triage1 = await w.triage(W.t1)

    W.admin = await w.user(); await w.member(W.t1, W.admin, "tenant_admin")
    W.agent = await w.user(); await w.member(W.t1, W.agent, "agent"); await w.join(W.t1, W.g_support, W.agent)
    W.agent_net = await w.user(); await w.member(W.t1, W.agent_net, "agent"); await w.join(W.t1, W.g_network, W.agent_net)
    W.lead = await w.user(); await w.member(W.t1, W.lead, "group_lead"); await w.join(W.t1, W.g_support, W.lead)

    W.req_a = await w.user(); await w.member(W.t1, W.req_a, "requester")
    W.contact_a = await w.contact(W.t1, W.cust_a, "Alice", W.req_a)
    W.req_a2 = await w.user(); await w.member(W.t1, W.req_a2, "requester")
    W.contact_a2 = await w.contact(W.t1, W.cust_a, "Anna", W.req_a2)
    W.req_b = await w.user(); await w.member(W.t1, W.req_b, "requester")
    W.contact_b = await w.contact(W.t1, W.cust_b, "Bob", W.req_b)

    W.mgr_a = await w.user(); await w.member(W.t1, W.mgr_a, "customer_manager"); await w.manage(W.t1, W.mgr_a, W.cust_a)
    W.mgr_none = await w.user(); await w.member(W.t1, W.mgr_none, "customer_manager")

    W.t2_admin = await w.user(); await w.member(W.t2, W.t2_admin, "tenant_admin")
    return W


async def raise_ticket(client, user, title="Printer on fire", **extra):
    r = await client.post("/tickets", json={"title": title, "description": "d", **extra}, headers=auth(user))
    assert r.status_code == 201, r.text
    return r.json()


async def route(conn, ticket_id, group_id):
    await conn.execute("update ticket set group_id=$2 where ticket_id=$1", uuid.UUID(ticket_id), group_id)


# ---------- identity verification ----------
async def test_me_reports_database_roles_not_token_claims(client, w):
    W = await make_world(w)
    r = await client.get("/me", headers=auth(W.req_a, claims_roles=["tenant_admin"], claims_tenant=W.t1))
    assert r.status_code == 200
    assert r.json()["roles"] == ["requester"]
    assert "tickets.read_all" not in r.json()["permissions"]


async def test_forged_role_claim_gains_nothing(client, w):
    W = await make_world(w)
    other = await raise_ticket(client, W.req_b)
    r = await client.get("/tickets", headers=auth(W.req_a, claims_roles=["tenant_admin", "agent"]))
    assert other["ticket_id"] not in [t["ticket_id"] for t in r.json()]


async def test_deactivated_user_denied_on_next_request(client, w, conn):
    W = await make_world(w)
    h = auth(W.agent)
    assert (await client.get("/tickets", headers=h)).status_code == 200
    await conn.execute("update app_user set is_active=false where user_id=$1", W.agent)
    assert (await client.get("/tickets", headers=h)).status_code == 403  # same still-valid JWT


async def test_removed_membership_revokes_access_immediately(client, w, conn):
    W = await make_world(w)
    h = auth(W.admin)
    assert (await client.get("/customers", headers=h)).status_code == 200
    await conn.execute("update tenant_membership set is_active=false where user_id=$1", W.admin)
    assert (await client.get("/customers", headers=h)).status_code == 403
    assert (await client.get("/me", headers=h)).status_code == 403


async def test_role_downgrade_takes_effect_next_request(client, w, conn):
    W = await make_world(w)
    h = auth(W.admin)
    assert (await client.post("/customers", json={"code": "Z1", "name": "Z"}, headers=h)).status_code == 201
    await conn.execute("update tenant_membership set role='agent' where user_id=$1", W.admin)
    assert (await client.post("/customers", json={"code": "Z2", "name": "Z"}, headers=h)).status_code == 403


@pytest.mark.parametrize("legacy_role", ["process_owner", "knowledge_author", "knowledge_approver"])
async def test_unsupported_role_denied(client, w, legacy_role):
    W = await make_world(w)
    u = await w.user(); await w.member(W.t1, u, legacy_role)
    assert (await client.get("/tickets", headers=auth(u))).status_code == 403


async def test_no_membership_denied_and_bad_token_rejected(client, w):
    W = await make_world(w)
    u = await w.user()
    assert (await client.get("/me", headers=auth(u))).status_code == 403
    assert (await client.get("/me")).status_code == 401
    bad = {"Authorization": f"Bearer {make_token(W.admin, secret='wrong-secret-wrong-secret-wrong-12')}"}
    assert (await client.get("/me", headers=bad)).status_code == 401


async def test_tenant_hint_must_match_membership(client, w):
    W = await make_world(w)
    assert (await client.get("/me", headers={**auth(W.t2_admin), "X-Tenant-ID": str(W.t1)})).status_code == 403
    assert (await client.get("/me", headers=auth(W.t2_admin, claims_tenant=W.t1))).status_code == 403  # forged claim
    assert (await client.get("/me", headers={**auth(W.t2_admin), "X-Tenant-ID": str(W.t2)})).status_code == 200


async def test_requested_role_must_be_assigned(client, w):
    W = await make_world(w)
    assert (await client.get("/me", headers={**auth(W.req_a), "X-Active-Role": "tenant_admin"})).status_code == 403


# ---------- record-level isolation ----------
async def test_requester_sees_only_own_tickets(client, w):
    W = await make_world(w)
    mine, colleague, other_cust = (await raise_ticket(client, u) for u in (W.req_a, W.req_a2, W.req_b))
    ids = [t["ticket_id"] for t in (await client.get("/tickets", headers=auth(W.req_a))).json()]
    assert ids == [mine["ticket_id"]]
    for t in (colleague, other_cust):  # same customer colleague + other customer
        assert (await client.get(f"/tickets/{t['ticket_id']}", headers=auth(W.req_a))).status_code == 404


async def test_customer_manager_scoped_to_associated_customers(client, w):
    W = await make_world(w)
    a1, a2, b1 = (await raise_ticket(client, u) for u in (W.req_a, W.req_a2, W.req_b))
    ids = {t["ticket_id"] for t in (await client.get("/tickets", headers=auth(W.mgr_a))).json()}
    assert ids == {a1["ticket_id"], a2["ticket_id"]}
    assert (await client.get(f"/tickets/{b1['ticket_id']}", headers=auth(W.mgr_a))).status_code == 404
    assert (await client.get("/tickets", headers=auth(W.mgr_none))).json() == []  # role alone grants nothing


async def test_customers_endpoint_is_scoped_for_clients(client, w):
    W = await make_world(w)
    assert [c["code"] for c in (await client.get("/customers", headers=auth(W.req_a))).json()] == ["A"]
    assert [c["code"] for c in (await client.get("/customers", headers=auth(W.mgr_a))).json()] == ["A"]
    assert {c["code"] for c in (await client.get("/customers", headers=auth(W.agent))).json()} >= {"A", "B"}
    assert (await client.post("/customers", json={"code": "X", "name": "X"}, headers=auth(W.req_a))).status_code == 403


async def test_agent_limited_to_authorised_groups(client, w, conn):
    W = await make_world(w)
    t_support, t_net = await raise_ticket(client, W.req_a), await raise_ticket(client, W.req_b)
    await route(conn, t_support["ticket_id"], W.g_support)
    await route(conn, t_net["ticket_id"], W.g_network)
    ids = {t["ticket_id"] for t in (await client.get("/tickets", headers=auth(W.agent))).json()}
    assert ids == {t_support["ticket_id"]}
    assert (await client.get(f"/tickets/{t_net['ticket_id']}", headers=auth(W.agent))).status_code == 404
    assert (await client.get(f"/tickets/{t_net['ticket_id']}/activities", headers=auth(W.agent))).status_code == 404
    # admin sees everything in the tenant
    assert len((await client.get("/tickets", headers=auth(W.admin))).json()) == 2


async def test_explicit_read_all_grant_widens_scope(client, w, conn):
    W = await make_world(w)
    t = await raise_ticket(client, W.req_b); await route(conn, t["ticket_id"], W.g_network)
    assert (await client.get(f"/tickets/{t['ticket_id']}", headers=auth(W.agent))).status_code == 404
    await conn.execute("insert into permission_grant(tenant_id,user_id,permission) values($1,$2,'tickets.read_all')", W.t1, W.agent)
    assert (await client.get(f"/tickets/{t['ticket_id']}", headers=auth(W.agent))).status_code == 200
    await conn.execute("update permission_grant set is_active=false where user_id=$1", W.agent)
    assert (await client.get(f"/tickets/{t['ticket_id']}", headers=auth(W.agent))).status_code == 404  # revoked at once


async def test_cross_tenant_ticket_unreachable_even_with_known_id(client, w):
    W = await make_world(w)
    t = await raise_ticket(client, W.req_a)
    for path in (f"/tickets/{t['ticket_id']}", f"/tickets/{t['ticket_id']}/activities", f"/tickets/{t['ticket_id']}/attachments"):
        assert (await client.get(path, headers=auth(W.t2_admin))).status_code == 404
    r = await client.patch(f"/tickets/{t['ticket_id']}/status", json={"status": "triage"}, headers=auth(W.t2_admin))
    assert r.status_code == 404


async def test_clients_cannot_raise_tickets_for_others_or_choose_groups(client, w):
    W = await make_world(w)
    body = {"title": "x", "description": "d"}
    assert (await client.post("/tickets", json={**body, "customer_id": str(W.cust_b)}, headers=auth(W.req_a))).status_code == 403
    assert (await client.post("/tickets", json={**body, "requester_contact_id": str(W.contact_b)}, headers=auth(W.req_a))).status_code == 403
    assert (await client.post("/tickets", json={**body, "group_id": str(W.g_support)}, headers=auth(W.req_a))).status_code == 403
    unlinked = await w.user(); await w.member(W.t1, unlinked, "requester")
    assert (await client.post("/tickets", json=body, headers=auth(unlinked))).status_code == 403


# ---------- internal notes ----------
async def test_internal_notes_hidden_from_clients(client, w, conn):
    W = await make_world(w)
    t = await raise_ticket(client, W.req_a); await route(conn, t["ticket_id"], W.g_support)
    tid = t["ticket_id"]
    assert (await client.post(f"/tickets/{tid}/activities", json={"kind": "internal", "body": "SECRET-NOTE"}, headers=auth(W.agent))).status_code == 201
    assert (await client.post(f"/tickets/{tid}/activities", json={"kind": "public", "body": "Looking into it"}, headers=auth(W.agent))).status_code == 201
    for who in (W.req_a, W.mgr_a):
        body = (await client.get(f"/tickets/{tid}/activities", headers=auth(who))).text
        assert "SECRET-NOTE" not in body and "Looking into it" in body
    assert "SECRET-NOTE" in (await client.get(f"/tickets/{tid}/activities", headers=auth(W.agent))).text
    assert (await client.post(f"/tickets/{tid}/activities", json={"kind": "internal", "body": "x"}, headers=auth(W.req_a))).status_code == 403
    assert (await client.post(f"/tickets/{tid}/activities", json={"kind": "internal", "body": "x"}, headers=auth(W.mgr_a))).status_code == 403


async def test_client_timeline_hides_internal_identifiers(client, w, conn):
    W = await make_world(w)
    t = await raise_ticket(client, W.req_a); await route(conn, t["ticket_id"], W.g_support)
    r = await client.patch(f"/tickets/{t['ticket_id']}/assignee", json={"assignee_user_id": str(W.agent)}, headers=auth(W.agent))
    assert r.status_code == 200, r.text
    acts = (await client.get(f"/tickets/{t['ticket_id']}/activities", headers=auth(W.req_a))).json()
    assert all(a["before_value"] is None and a["after_value"] is None for a in acts)
    assert str(W.agent) not in str(acts)


# ---------- attachments ----------
async def _attach(conn, W, ticket_id, *, internal=False, key=None, content=b"PAYLOAD"):
    root = Path(os.environ["ATTACHMENT_ROOT"]); name = key or f"{uuid.uuid4().hex}.txt"
    if not key:
        (root / name).write_bytes(content)
    return await conn.fetchval(
        "insert into attachment(tenant_id,ticket_id,storage_key,file_name,content_type,is_internal) values($1,$2,$3,'f.txt','text/plain',$4) returning attachment_id",
        W.t1, uuid.UUID(ticket_id), name, internal)


async def test_attachment_download_authorisation(client, w, conn):
    W = await make_world(w)
    t = await raise_ticket(client, W.req_a); await route(conn, t["ticket_id"], W.g_support)
    public, internal = await _attach(conn, W, t["ticket_id"]), await _attach(conn, W, t["ticket_id"], internal=True)
    dl = lambda a: f"/attachments/{a}/download"  # noqa: E731

    assert (await client.get(dl(public))).status_code == 401                              # anonymous
    r = await client.get(dl(public), headers=auth(W.req_a)); assert r.status_code == 200 and r.content == b"PAYLOAD"
    assert (await client.get(dl(public), headers=auth(W.mgr_a))).status_code == 200
    assert (await client.get(dl(internal), headers=auth(W.req_a))).status_code == 404     # internal file, client
    assert (await client.get(dl(internal), headers=auth(W.mgr_a))).status_code == 404
    assert (await client.get(dl(public), headers=auth(W.req_b))).status_code == 404       # other customer
    assert (await client.get(dl(public), headers=auth(W.req_a2))).status_code == 404      # colleague's ticket
    assert (await client.get(dl(public), headers=auth(W.mgr_none))).status_code == 404    # unassociated manager
    assert (await client.get(dl(public), headers=auth(W.agent_net))).status_code == 404   # staff, wrong group
    assert (await client.get(dl(public), headers=auth(W.t2_admin))).status_code == 404    # other tenant
    assert (await client.get(dl(internal), headers=auth(W.agent))).status_code == 200     # authorised staff
    assert (await client.get(dl(uuid.uuid4()), headers=auth(W.agent))).status_code == 404
    names = [a["file_name"] for a in (await client.get(f"/tickets/{t['ticket_id']}/attachments", headers=auth(W.req_a))).json()]
    assert len(names) == 1  # list hides the internal file too
    acts = await conn.fetchval("select count(*) from audit_event where action='download'")
    assert acts >= 3  # successful downloads are audited


async def test_attachment_path_traversal_blocked(client, w, conn):
    W = await make_world(w)
    t = await raise_ticket(client, W.req_a)
    bad = await _attach(conn, W, t["ticket_id"], key="../../../../etc/passwd")
    assert (await client.get(f"/attachments/{bad}/download", headers=auth(W.req_a))).status_code == 404


# ---------- administration permissions ----------
async def test_admin_operations_require_admin_permissions(client, w):
    W = await make_world(w)
    for who in (W.agent, W.lead, W.req_a, W.mgr_a):
        assert (await client.post("/groups", json={"name": "Nope"}, headers=auth(who))).status_code == 403
        assert (await client.put(f"/customers/{W.cust_a}/managers/{W.mgr_a}", headers=auth(who))).status_code == 403
    assert (await client.post("/groups", json={"name": "Finance"}, headers=auth(W.admin))).status_code == 201
    assert (await client.get("/groups", headers=auth(W.req_a))).status_code == 403


async def test_group_membership_rules(client, w):
    W = await make_world(w)
    # requesters cannot be group members (DB trigger -> 422)
    r = await client.put(f"/groups/{W.g_support}/members/{W.req_a}", headers=auth(W.admin))
    assert r.status_code == 422
    # cross-tenant group id is a 404
    assert (await client.put(f"/groups/{W.g_support}/members/{W.agent}", headers=auth(W.t2_admin))).status_code == 404
    # agent sees only own groups
    assert {g["name"] for g in (await client.get("/groups", headers=auth(W.agent))).json()} == {"Support"}
    # removing membership immediately removes ticket visibility
    t = await raise_ticket(client, W.req_a)
    await client.post(f"/tickets/{t['ticket_id']}/transfer", json={"group_id": str(W.g_support), "reason": "route"}, headers=auth(W.admin))
    assert (await client.get(f"/tickets/{t['ticket_id']}", headers=auth(W.agent))).status_code == 200
    assert (await client.delete(f"/groups/{W.g_support}/members/{W.agent}", headers=auth(W.admin))).status_code == 204
    assert (await client.get(f"/tickets/{t['ticket_id']}", headers=auth(W.agent))).status_code == 404


async def test_customer_manager_association_requires_role(client, w):
    W = await make_world(w)
    r = await client.put(f"/customers/{W.cust_b}/managers/{W.agent}", headers=auth(W.admin))
    assert r.status_code == 422  # agent does not hold customer_manager
    assert (await client.put(f"/customers/{W.cust_b}/managers/{W.mgr_none}", headers=auth(W.admin))).status_code == 204
    t = await raise_ticket(client, W.req_b)
    assert (await client.get(f"/tickets/{t['ticket_id']}", headers=auth(W.mgr_none))).status_code == 200
    assert (await client.delete(f"/customers/{W.cust_b}/managers/{W.mgr_none}", headers=auth(W.admin))).status_code == 204
    assert (await client.get(f"/tickets/{t['ticket_id']}", headers=auth(W.mgr_none))).status_code == 404
