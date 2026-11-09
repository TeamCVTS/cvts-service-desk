"""Create demo sign-in accounts for the seeded CVTS tenant (idempotent).

    cd apps/api && python -m scripts.seed_users

Needs the tenant from supabase/seed.sql and a reachable Supabase Auth
(SUPABASE_URL + SUPABASE_SERVICE_KEY in .env). Also usable on a fresh
hosted project to create the FIRST administrator:

    python -m scripts.seed_users --admin-only --email you@company.com --password '...'
"""
import argparse
import asyncio

from sqlalchemy import select

from app.db import SessionLocal
from app.models import (
    CustomerContact, GroupMember, ResolverGroup, Tenant, TenantMembership, UserProfile,
)
from app.services.supabase_admin import get_supabase_admin

PASSWORD = "ChangeMe123!"   # demo only - change or delete these accounts before go-live

DEMO = [
    # email, name, roles, contact email (customer users), groups
    ("admin@cvts.demo", "Ada Admin", ["tenant_admin"], None, []),
    ("lead@cvts.demo", "Lee Lead", ["group_lead"], None, ["Service Desk", "Network & Infrastructure"]),
    ("agent@cvts.demo", "Jordan Davis", ["agent"], None, ["Service Desk"]),
    ("agent2@cvts.demo", "Sam Patel", ["agent"], None, ["Network & Infrastructure"]),
    ("customer@cvts.demo", "Olivia Rhye", ["requester"], "olivia.rhye@northstar.example", []),
    ("manager@cvts.demo", "Phoenix Baker", ["customer_manager"], "phoenix.baker@northstar.example", []),
]


async def ensure_user(db, sb, tenant, email, name, roles, contact_email, groups, password):
    uid = await sb.find_user_id_by_email(email)
    if uid is None:
        uid = await sb.create_user(email, password, name)
        print(f"  created auth user {email}")
    else:
        await sb.set_password(uid, password)
        print(f"  auth user {email} exists (password reset)")

    profile = (await db.execute(select(UserProfile).where(UserProfile.user_id == uid))).scalar_one_or_none()
    if profile is None:
        db.add(UserProfile(user_id=uid, tenant_id=tenant.tenant_id, email=email, full_name=name))
    existing = {
        m.role for m in (
            await db.execute(select(TenantMembership).where(
                TenantMembership.user_id == uid, TenantMembership.tenant_id == tenant.tenant_id))
        ).scalars()
    }
    for r in roles:
        if r not in existing:
            db.add(TenantMembership(user_id=uid, tenant_id=tenant.tenant_id, role=r))
    if contact_email:
        c = (await db.execute(select(CustomerContact).where(
            CustomerContact.tenant_id == tenant.tenant_id, CustomerContact.email == contact_email))).scalar_one_or_none()
        if c is None:
            print(f"  ! contact {contact_email} not found - run supabase/seed.sql first")
        else:
            c.user_id = uid
    for gname in groups:
        g = (await db.execute(select(ResolverGroup).where(
            ResolverGroup.tenant_id == tenant.tenant_id, ResolverGroup.name == gname))).scalar_one_or_none()
        if g is not None:
            have = (await db.execute(select(GroupMember).where(
                GroupMember.group_id == g.group_id, GroupMember.user_id == uid))).first()
            if not have:
                db.add(GroupMember(group_id=g.group_id, user_id=uid, tenant_id=tenant.tenant_id))
    await db.flush()


async def main(args):
    sb = get_supabase_admin()
    async with SessionLocal() as db:
        tenant = (await db.execute(select(Tenant).where(Tenant.slug == args.tenant))).scalar_one_or_none()
        if tenant is None:
            raise SystemExit(f"Tenant '{args.tenant}' not found. Apply migrations + supabase/seed.sql first.")
        if args.admin_only:
            if not (args.email and args.password):
                raise SystemExit("--admin-only needs --email and --password")
            await ensure_user(db, sb, tenant, args.email, args.name or "Administrator",
                              ["tenant_admin"], None, [], args.password)
        else:
            for email, name, roles, contact, groups in DEMO:
                await ensure_user(db, sb, tenant, email, name, roles, contact, groups, PASSWORD)
        await db.commit()
    print("Done.")
    if not args.admin_only:
        print(f"Demo password for every account: {PASSWORD}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--tenant", default="cvts")
    ap.add_argument("--admin-only", action="store_true")
    ap.add_argument("--email")
    ap.add_argument("--password")
    ap.add_argument("--name")
    asyncio.run(main(ap.parse_args()))
