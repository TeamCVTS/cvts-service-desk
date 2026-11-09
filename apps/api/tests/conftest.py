"""Integration tests run against a real Postgres with all migrations applied
(`npx supabase start && npx supabase db reset`, or any Postgres that has an
auth.users table). Each test module works in its own throw-away tenant.

    APP_ENV=test pytest
"""
import asyncio
import os
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

import asyncpg
import jwt
import pytest
from fastapi.testclient import TestClient

os.environ.setdefault("APP_ENV", "test")

from app.config import get_settings  # noqa: E402
from app.main import app  # noqa: E402
from app.services.supabase_admin import get_supabase_admin  # noqa: E402

settings = get_settings()
DSN = settings.DATABASE_URL.replace("postgresql+asyncpg", "postgresql")


def sql(query: str, *args):
    async def run():
        conn = await asyncpg.connect(DSN)
        try:
            return await conn.fetch(query, *args)
        finally:
            await conn.close()

    return asyncio.run(run())


class FakeSupabaseAdmin:
    """Stands in for Supabase Auth: creates the auth.users row directly."""

    async def create_user(self, email, password, full_name):
        uid = uuid4()
        conn = await asyncpg.connect(DSN)
        try:
            await conn.execute(
                "insert into auth.users (id, email, aud, role) values ($1,$2,'authenticated','authenticated')",
                uid, email,
            )
        finally:
            await conn.close()
        return uid

    async def set_password(self, user_id, password):
        return None


app.dependency_overrides[get_supabase_admin] = lambda: FakeSupabaseAdmin()


def token_for(user_id: UUID, email: str) -> str:
    return jwt.encode(
        {
            "sub": str(user_id), "email": email, "aud": "authenticated",
            "iat": datetime.now(timezone.utc),
            "exp": datetime.now(timezone.utc) + timedelta(hours=1),
        },
        settings.SUPABASE_JWT_SECRET, algorithm="HS256",
    )


class Actor:
    def __init__(self, client: TestClient, user_id: UUID, email: str):
        self.id, self.email, self.c = user_id, email, client
        self.h = {"Authorization": f"Bearer {token_for(user_id, email)}"}

    def get(self, path, **kw): return self.c.get(path, headers=self.h, **kw)
    def post(self, path, json=None): return self.c.post(path, headers=self.h, json=json)
    def patch(self, path, json=None): return self.c.patch(path, headers=self.h, json=json)
    def put(self, path, json=None): return self.c.put(path, headers=self.h, json=json)


def make_user(tenant_id, tag, name, roles, customer_id=None, contact_id=None) -> tuple[UUID, str]:
    uid, email = uuid4(), f"{tag}-{uuid4().hex[:6]}@test.local"
    sql("insert into auth.users (id,email,aud,role) values ($1,$2,'authenticated','authenticated')", uid, email)
    sql("insert into user_profile (user_id,tenant_id,email,full_name) values ($1,$2,$3,$4)", uid, tenant_id, email, name)
    for r in roles:
        sql("insert into tenant_membership (user_id,tenant_id,role) values ($1,$2,$3)", uid, tenant_id, r)
    if contact_id:
        sql("update customer_contact set user_id=$1 where contact_id=$2", uid, contact_id)
    return uid, email


@pytest.fixture(scope="module")
def world():
    """Tenant A (CVTS) with admin, agent, lead, two customers; tenant B for isolation."""
    client = TestClient(app)
    slug = f"t-{uuid4().hex[:8]}"
    tid = sql("insert into tenant (slug,name) values ($1,'Test A') returning tenant_id", slug)[0][0]
    other = sql("insert into tenant (slug,name) values ($1,'Test B') returning tenant_id", slug + "b")[0][0]

    cust_a = sql("insert into customer_organisation (tenant_id,code,name) values ($1,'A1','Acme') returning customer_id", tid)[0][0]
    cust_b = sql("insert into customer_organisation (tenant_id,code,name) values ($1,'B1','Bolt') returning customer_id", tid)[0][0]
    ca1 = sql("insert into customer_contact (tenant_id,customer_id,name,email) values ($1,$2,'Ann Acme','ann@acme.test') returning contact_id", tid, cust_a)[0][0]
    ca2 = sql("insert into customer_contact (tenant_id,customer_id,name,email) values ($1,$2,'Al Acme','al@acme.test') returning contact_id", tid, cust_a)[0][0]
    cb1 = sql("insert into customer_contact (tenant_id,customer_id,name,email) values ($1,$2,'Bob Bolt','bob@bolt.test') returning contact_id", tid, cust_b)[0][0]

    group = sql("insert into resolver_group (tenant_id,name) values ($1,'Desk') returning group_id", tid)[0][0]
    group2 = sql("insert into resolver_group (tenant_id,name) values ($1,'Net') returning group_id", tid)[0][0]
    for pr, resp, reso in (("normal", 480, 2880), ("urgent", 30, 240), ("high", 120, 480)):
        sql("insert into sla_policy (tenant_id,name,priority,response_minutes,resolution_minutes) values ($1,$2,$3,$4,$5)", tid, f"P-{pr}", pr, resp, reso)

    item_appr = sql(
        """insert into catalogue_item (tenant_id,slug,name,needs_approval,title_field,fields,tasks)
           values ($1,'laptop','Laptop',true,'spec',
           '[{"key":"spec","label":"Spec","kind":"select","required":true,"options":["14in","16in"]}]'::jsonb,
           '["Order","Hand over"]'::jsonb) returning item_id""", tid)[0][0]
    item_free = sql(
        """insert into catalogue_item (tenant_id,slug,name,needs_approval,fields,tasks)
           values ($1,'reset','Password reset',false,'[]'::jsonb,'["Reset"]'::jsonb) returning item_id""", tid)[0][0]
    sql("insert into catalogue_item (tenant_id,slug,name,status) values ($1,'old','Retired thing','retired')", tid)

    def actor(uid_email): return Actor(client, *uid_email)
    w = dict(
        client=client, tid=tid, other=other, cust_a=cust_a, cust_b=cust_b, ca1=ca1, ca2=ca2, cb1=cb1,
        group=group, group2=group2, item_appr=item_appr, item_free=item_free,
        admin=actor(make_user(tid, "admin", "Ada Admin", ["tenant_admin"])),
        agent=actor(make_user(tid, "agent", "Alex Agent", ["agent"])),
        agent2=actor(make_user(tid, "agent2", "Amy Agent", ["agent"])),
        lead=actor(make_user(tid, "lead", "Lee Lead", ["group_lead"])),
        ann=actor(make_user(tid, "ann", "Ann Acme", ["requester"], contact_id=ca1)),
        al=actor(make_user(tid, "al", "Al Acme", ["requester"], contact_id=ca2)),
        mgr=actor(make_user(tid, "mgr", "Mia Manager", ["customer_manager"], contact_id=None)),
        bob=actor(make_user(tid, "bob", "Bob Bolt", ["requester"], contact_id=cb1)),
        outsider=actor(make_user(other, "outsider", "Olly Other", ["tenant_admin"])),
        nobody=actor(make_user(tid, "nobody", "No Role", [])),
    )
    # manager belongs to Acme via a third contact
    mc = sql("insert into customer_contact (tenant_id,customer_id,name,email) values ($1,$2,'Mia Manager','mia@acme.test') returning contact_id", tid, cust_a)[0][0]
    sql("update customer_contact set user_id=$1 where contact_id=$2", w["mgr"].id, mc)
    yield w
    try:  # audit_event is append-only by design; cleanup is best effort
        sql("delete from audit_event where tenant_id = any($1::uuid[])", [tid, other])
        sql("delete from tenant where tenant_id = any($1::uuid[])", [tid, other])
        sql("delete from auth.users where email like '%@test.local'")
    except Exception:
        pass  # leftovers are isolated in uniquely-named test tenants
