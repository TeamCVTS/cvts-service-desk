"""Integration test harness (REAL PostgreSQL required).

    createdb cvts_test
    export TEST_DATABASE_URL=postgresql://postgres:postgres@127.0.0.1:5432/cvts_test
    pytest -m integration

WARNING: the target database is DROPPED AND RECREATED (schemas public + auth). Use a
dedicated throwaway database only. A tiny stand-in for Supabase's `auth` schema is
created so the real migrations run unmodified.
"""
import asyncio
import os
import re
import tempfile
import time
import uuid
from pathlib import Path

import pytest

TEST_DB = os.environ.get("TEST_DATABASE_URL")

if True:
    # Must be set BEFORE app modules import (config is read at import time).
    os.environ["DATABASE_URL"] = re.sub(r"^postgres(ql)?://", "postgresql+asyncpg://", TEST_DB)
    os.environ.setdefault("SUPABASE_URL", "http://127.0.0.1:54321")
    os.environ.setdefault("SUPABASE_SERVICE_KEY", "test-service-key")
    os.environ["SUPABASE_JWT_SECRET"] = "test-jwt-secret-test-jwt-secret-1234"
    os.environ["ATTACHMENT_ROOT"] = tempfile.mkdtemp(prefix="cvts-att-")

import asyncpg  # noqa: E402
import httpx  # noqa: E402
import jwt  # noqa: E402
import pytest_asyncio  # noqa: E402

ROOT = Path(__file__).resolve().parents[4]
MIGRATIONS = sorted((ROOT / "supabase" / "migrations").glob("*.sql"))

BOOTSTRAP = """
drop schema if exists public cascade; create schema public;
drop schema if exists auth cascade;   create schema auth;
create extension if not exists "uuid-ossp"; create extension if not exists pgcrypto;
create table auth.users (id uuid primary key default gen_random_uuid(), email text unique);
create function auth.uid() returns uuid language sql stable as $$ select null::uuid $$;
do $$ begin
  if not exists (select 1 from pg_roles where rolname='anon') then create role anon; end if;
  if not exists (select 1 from pg_roles where rolname='authenticated') then create role authenticated; end if;
end $$;
"""


def _pg_dsn() -> str:
    return re.sub(r"^postgresql\+asyncpg://", "postgresql://", os.environ["DATABASE_URL"])


def make_token(user_id, *, claims_roles=None, claims_tenant=None, secret=None) -> str:
    payload = {"sub": str(user_id), "aud": "authenticated", "exp": int(time.time()) + 3600, "email": f"{user_id}@t.test"}
    if claims_roles or claims_tenant:
        payload["app_metadata"] = {k: v for k, v in (("roles", claims_roles), ("tenant_id", str(claims_tenant) if claims_tenant else None)) if v}
    return jwt.encode(payload, secret or os.environ["SUPABASE_JWT_SECRET"], algorithm="HS256")


class World:
    """Seeded fixture data + helpers. All rows are created with raw SQL (as an admin would)."""

    def __init__(self, conn):
        self.c = conn

    async def tenant(self, slug):
        return await self.c.fetchval("insert into tenant(slug,name) values($1,$1) returning tenant_id", slug)

    async def user(self, email=None):
        return await self.c.fetchval("insert into auth.users(email) values($1) returning id", email or f"{uuid.uuid4().hex[:8]}@t.test")

    async def member(self, tenant, user, role, active=True):
        await self.c.execute("insert into tenant_membership(user_id,tenant_id,role,is_active) values($1,$2,$3,$4)", user, tenant, role, active)

    async def group(self, tenant, name):
        return await self.c.fetchval("insert into resolver_group(tenant_id,name) values($1,$2) returning group_id", tenant, name)

    async def triage(self, tenant):
        return await self.c.fetchval("select group_id from resolver_group where tenant_id=$1 and is_triage", tenant)

    async def join(self, tenant, group, user):
        await self.c.execute("insert into group_member(tenant_id,group_id,user_id) values($1,$2,$3)", tenant, group, user)

    async def customer(self, tenant, code):
        return await self.c.fetchval("insert into customer_organisation(tenant_id,code,name) values($1,$2,$2) returning customer_id", tenant, code)

    async def contact(self, tenant, customer, name, user=None):
        return await self.c.fetchval(
            "insert into customer_contact(tenant_id,customer_id,name,email,user_id) values($1,$2,$3,$4,$5) returning contact_id",
            tenant, customer, name, f"{name.lower()}@x.test", user)

    async def service(self, tenant, name):
        return await self.c.fetchval("insert into service(tenant_id,name) values($1,$2) returning service_id", tenant, name)

    async def aged_resolved_ticket(self, tenant, customer, contact, group, resolved_days_ago=8):
        """A ticket resolved N days ago (created earlier still), inserted directly so tests can
        control history without waiting. The DB trigger opens/records resolution cycle 1."""
        ref = await self.c.fetchval("select public.next_ticket_ref($1)", tenant)
        return await self.c.fetchval(
            """insert into ticket(tenant_id, reference, type, title, description, status, priority, channel,
                                  customer_id, requester_contact_id, group_id, resolution_summary, resolved_at, created_at)
               values ($1,$2,'incident','Aged ticket','d','resolved','normal','portal',$3,$4,$5,'Fixed long ago',
                       now() - make_interval(days => $6), now() - make_interval(days => $6 + 20))
               returning ticket_id""",
            tenant, ref, customer, contact, group, resolved_days_ago)

    async def manage(self, tenant, user, customer):
        await self.c.execute("insert into customer_manager_assignment(tenant_id,user_id,customer_id) values($1,$2,$3)", tenant, user, customer)


@pytest.fixture(scope="session")
def db_ready():
    """One-time schema build. Synchronous on purpose (own event loop) so it never
    conflicts with pytest-asyncio loop scoping."""

    async def _build():
        conn = await asyncpg.connect(_pg_dsn())
        try:
            await conn.execute(BOOTSTRAP)
            for f in MIGRATIONS:
                try:
                    await conn.execute(f.read_text())
                except Exception as e:  # name the failing migration
                    raise RuntimeError(f"migration {f.name} failed: {e}") from e
        finally:
            await conn.close()

    asyncio.run(_build())
    yield


@pytest_asyncio.fixture
async def conn(db_ready):
    c = await asyncpg.connect(_pg_dsn())
    yield c
    await c.close()


@pytest_asyncio.fixture
async def client(db_ready):
    from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
    from sqlalchemy.pool import NullPool

    from app.db import get_db
    from app.main import app

    engine = create_async_engine(os.environ["DATABASE_URL"], poolclass=NullPool)
    maker = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)

    async def _db():
        async with maker() as s:
            yield s

    import app.db as dbmod

    original_factory = dbmod.SessionLocal
    dbmod.SessionLocal = maker              # break-glass audit rows + jobs use their own sessions
    app.dependency_overrides[get_db] = _db
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
        yield c
    app.dependency_overrides.clear()
    dbmod.SessionLocal = original_factory
    await engine.dispose()


@pytest_asyncio.fixture
async def session_maker(client):
    """Session factory bound to the test database (for calling services/jobs directly)."""
    import app.db as dbmod

    return dbmod.SessionLocal


@pytest_asyncio.fixture
async def w(conn):
    return World(conn)


def auth(user, **kw):
    return {"Authorization": f"Bearer {make_token(user, **kw)}"}
