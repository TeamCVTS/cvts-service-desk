"""Loads the database facts that decide who a user is, on EVERY request.

Nothing here is cached across requests: revoking a user, membership, role,
group membership, customer association or grant takes effect on the next call.
"""
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.authz.principal import IdentityFacts, MembershipFact
from app.models import (
    AppUser,
    CustomerContact,
    CustomerManagerAssignment,
    GroupMember,
    PermissionGrant,
    ResolverGroup,
    Tenant,
    TenantMembership,
)


async def load_identity_facts(db: AsyncSession, user_id: UUID, email: str | None) -> IdentityFacts:
    user = (await db.execute(select(AppUser).where(AppUser.user_id == user_id))).scalar_one_or_none()

    memberships = tuple(
        MembershipFact(m.tenant_id, m.role, bool(m.is_active))
        for m in (
            await db.execute(select(TenantMembership).where(TenantMembership.user_id == user_id))
        ).scalars()
    )
    tenant_ids = {m.tenant_id for m in memberships}

    tenant_status: dict[UUID, str] = {}
    groups: dict[UUID, set[UUID]] = {}
    managed: dict[UUID, set[UUID]] = {}
    grants: dict[UUID, set[str]] = {}
    contact: dict[UUID, tuple[UUID, UUID]] = {}

    if tenant_ids:
        for t in (await db.execute(select(Tenant).where(Tenant.tenant_id.in_(tenant_ids)))).scalars():
            tenant_status[t.tenant_id] = t.status

        rows = await db.execute(
            select(GroupMember.tenant_id, GroupMember.group_id)
            .join(
                ResolverGroup,
                (ResolverGroup.group_id == GroupMember.group_id)
                & (ResolverGroup.tenant_id == GroupMember.tenant_id),
            )
            .where(
                GroupMember.user_id == user_id,
                GroupMember.is_active.is_(True),
                ResolverGroup.is_active.is_(True),
            )
        )
        for tid, gid in rows:
            groups.setdefault(tid, set()).add(gid)

        for tid, cid in await db.execute(
            select(CustomerManagerAssignment.tenant_id, CustomerManagerAssignment.customer_id).where(
                CustomerManagerAssignment.user_id == user_id,
                CustomerManagerAssignment.is_active.is_(True),
            )
        ):
            managed.setdefault(tid, set()).add(cid)

        for tid, perm in await db.execute(
            select(PermissionGrant.tenant_id, PermissionGrant.permission).where(
                PermissionGrant.user_id == user_id, PermissionGrant.is_active.is_(True)
            )
        ):
            grants.setdefault(tid, set()).add(perm)

        for c in (
            await db.execute(
                select(CustomerContact).where(
                    CustomerContact.user_id == user_id, CustomerContact.is_active.is_(True)
                )
            )
        ).scalars():
            contact[c.tenant_id] = (c.contact_id, c.customer_id)

    return IdentityFacts(
        user_id=user_id,
        email=email or (user.email if user else None),
        user_exists=user is not None,
        user_active=bool(user and user.is_active),
        memberships=memberships,
        tenant_status=tenant_status,
        active_group_ids={k: frozenset(v) for k, v in groups.items()},
        managed_customer_ids={k: frozenset(v) for k, v in managed.items()},
        explicit_grants={k: frozenset(v) for k, v in grants.items()},
        contact=contact,
    )
