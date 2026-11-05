"""Database-level isolation and the structural verification SQL, run inside pytest.
NOT EXECUTED in the authoring sandbox (no PostgreSQL there)."""
import re
import uuid
from pathlib import Path

import asyncpg
import pytest

from tests.integration._harness import ROOT
from tests.integration.test_security import make_world, raise_ticket
from tests.integration.test_workflow import world_with_staff

pytestmark = pytest.mark.integration
VERIFY_SQL = ROOT / "supabase" / "tests" / "verify_phase2.sql"


async def fails(conn, sql, *args):
    with pytest.raises(asyncpg.PostgresError):
        async with conn.transaction():
            await conn.execute(sql, *args)


async def test_structural_verification_sql_passes(db_ready, conn):
    """Runs supabase/tests/verify_phase2.sql (V01-V15). Any FAIL raises and fails this test."""
    notices: list[str] = []
    conn.add_log_listener(lambda _c, msg: notices.append(msg.message))
    await conn.execute(VERIFY_SQL.read_text())
    results = [m for m in notices if re.match(r"(PASS|FAIL|SKIP|WARN)\|V\d+\|", m)]
    failed = [m for m in results if m.startswith("FAIL")]
    assert not failed, failed
    passed = {m.split("|")[1] for m in results if m.startswith("PASS")}
    # every check except the seed/probe ones that may legitimately SKIP must have PASSED
    assert {f"V{n:02d}" for n in (1, 2, 3, 4, 5, 6, 7, 8, 9, 11, 12, 13, 16)} <= passed, results


async def test_cross_tenant_references_are_rejected_by_the_database(client, w, conn):
    W = await world_with_staff(w)
    foreign_cust = await w.customer(W.t2, "FC2")
    foreign_contact = await w.contact(W.t2, foreign_cust, "Fiona")
    t = await raise_ticket(client, W.req_a)
    other_ticket = await raise_ticket(client, W.req_b)
    act = await conn.fetchval("select activity_id from ticket_activity where ticket_id=$1 limit 1", uuid.UUID(other_ticket["ticket_id"]))

    # the four original single-column FKs fixed by 0013
    await fails(conn, "insert into customer_site(tenant_id,customer_id,name) values($1,$2,'x')", W.t1, foreign_cust)
    await fails(conn, "insert into customer_contact(tenant_id,customer_id,name,email) values($1,$2,'x','x@x.test')", W.t1, foreign_cust)
    await fails(conn, "insert into sla_policy(tenant_id,name,customer_id,response_minutes,resolution_minutes) values($1,'p',$2,10,10)", W.t1, foreign_cust)
    await fails(conn, "insert into attachment(tenant_id,ticket_id,activity_id,storage_key,file_name) values($1,$2,$3,'k','f')",
                W.t1, uuid.UUID(t["ticket_id"]), act)               # activity belongs to a DIFFERENT ticket
    # and the earlier ones
    await fails(conn, "update ticket set requester_contact_id=$2 where ticket_id=$1", uuid.UUID(t["ticket_id"]), foreign_contact)
    await fails(conn, "update ticket set customer_id=$2 where ticket_id=$1", uuid.UUID(t["ticket_id"]), foreign_cust)
    await fails(conn, "update ticket set group_id=$2 where ticket_id=$1", uuid.UUID(t["ticket_id"]), await w.group(W.t2, "G2"))
    await fails(conn, "insert into ticket_activity(tenant_id,ticket_id,kind,body) values($1,$2,'public','x')", W.t2, uuid.UUID(t["ticket_id"]))
    await fails(conn, "insert into holiday(tenant_id,calendar_id,holiday_date,name) values($1,(select calendar_id from business_calendar where tenant_id=$2),current_date,'x')", W.t2, W.t1)


async def test_old_permissive_policies_are_gone_and_api_roles_are_locked_out(db_ready, conn):
    assert await conn.fetchval("select count(*) from pg_policies where schemaname='public'") == 2
    names = {r["policyname"] for r in await conn.fetch("select policyname from pg_policies where schemaname='public'")}
    assert names == {"app_user_read_self", "membership_read_self"}
    for role in ("anon", "authenticated"):
        for table in ("ticket", "ticket_activity", "attachment", "customer_organisation", "audit_event", "sla_policy", "break_glass_session"):
            assert not await conn.fetchval("select has_table_privilege($1, $2, 'select,insert,update,delete')", role, f"public.{table}"), (role, table)


async def test_rls_blocks_a_non_privileged_role_even_if_it_were_granted_access(db_ready, conn):
    """Defence in depth: grant SELECT to an API role on purpose and prove RLS (no policy) still returns no rows."""
    async with conn.transaction():
        await conn.execute("grant select on public.ticket to authenticated")
        await conn.execute("set local role authenticated")
        assert await conn.fetchval("select count(*) from public.ticket") == 0
        await conn.execute("reset role")
        await conn.execute("revoke select on public.ticket from authenticated")


async def test_new_auth_user_gets_profile_without_any_access(client, w, conn):
    u = await w.user()
    assert await conn.fetchval("select is_active from app_user where user_id=$1", u) is True
    assert await conn.fetchval("select count(*) from tenant_membership where user_id=$1", u) == 0
    from tests.integration._harness import auth
    assert (await client.get("/me", headers=auth(u))).status_code == 403          # a profile alone grants nothing
