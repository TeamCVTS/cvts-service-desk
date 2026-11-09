"""Small lookups shared by routers."""

from collections.abc import Iterable
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.customer import CustomerOrganisation
from app.models.profile import ResolverGroup, UserProfile


async def user_names(
    db: AsyncSession, tenant_id: UUID, user_ids: Iterable[UUID | None]
) -> dict[UUID, str]:
    ids = {u for u in user_ids if u is not None}
    if not ids:
        return {}
    rows = await db.execute(
        select(UserProfile.user_id, UserProfile.full_name).where(
            UserProfile.tenant_id == tenant_id, UserProfile.user_id.in_(ids)
        )
    )
    return {uid: name for uid, name in rows.all()}


async def group_names(
    db: AsyncSession, tenant_id: UUID, group_ids: Iterable[UUID | None]
) -> dict[UUID, str]:
    ids = {g for g in group_ids if g is not None}
    if not ids:
        return {}
    rows = await db.execute(
        select(ResolverGroup.group_id, ResolverGroup.name).where(
            ResolverGroup.tenant_id == tenant_id, ResolverGroup.group_id.in_(ids)
        )
    )
    return {gid: name for gid, name in rows.all()}


async def customer_names(
    db: AsyncSession, tenant_id: UUID, customer_ids: Iterable[UUID | None]
) -> dict[UUID, str]:
    ids = {c for c in customer_ids if c is not None}
    if not ids:
        return {}
    rows = await db.execute(
        select(CustomerOrganisation.customer_id, CustomerOrganisation.name).where(
            CustomerOrganisation.tenant_id == tenant_id,
            CustomerOrganisation.customer_id.in_(ids),
        )
    )
    return {cid: name for cid, name in rows.all()}
