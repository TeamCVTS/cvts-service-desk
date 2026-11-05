from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession

from app.audit import AuditWriter
from app.auth import get_principal
from app.authz.principal import Principal
from app.authz.roles import P
from app.db import get_db
from app.models import AppUser, GroupMember, ResolverGroup
from app.permissions import require_permission
from app.schemas.access import GroupCreate, GroupMemberOut, GroupOut, GroupPatch
from app.services.db_errors import translate_db_error

router = APIRouter(prefix="/groups", tags=["groups"])


async def _group(db: AsyncSession, p: Principal, group_id: UUID) -> ResolverGroup:
    g = (
        await db.execute(
            select(ResolverGroup).where(ResolverGroup.group_id == group_id, ResolverGroup.tenant_id == p.tenant_id)
        )
    ).scalar_one_or_none()
    if g is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Group not found")
    return g


def _can_manage_members(p: Principal, g: ResolverGroup) -> bool:
    return p.has(P.TENANT_GROUPS_MANAGE) or (g.lead_user_id == p.user_id and "group_lead" in p.roles)


@router.get("", response_model=list[GroupOut])
async def list_groups(
    db: AsyncSession = Depends(get_db),
    p: Principal = Depends(require_permission(P.TICKETS_READ_GROUP, P.TENANT_GROUPS_MANAGE, any_of=True)),
) -> list[ResolverGroup]:
    stmt = select(ResolverGroup).where(ResolverGroup.tenant_id == p.tenant_id)
    if not p.has(P.TENANT_GROUPS_MANAGE):
        stmt = stmt.where(ResolverGroup.group_id.in_(p.group_ids or {UUID(int=0)}))
    return list((await db.execute(stmt.order_by(ResolverGroup.name))).scalars().all())


@router.post("", response_model=GroupOut, status_code=status.HTTP_201_CREATED)
async def create_group(
    payload: GroupCreate,
    db: AsyncSession = Depends(get_db),
    p: Principal = Depends(require_permission(P.TENANT_GROUPS_MANAGE)),
) -> ResolverGroup:
    g = ResolverGroup(
        tenant_id=p.tenant_id, name=payload.name.strip(), description=payload.description,
        lead_user_id=payload.lead_user_id, created_by=p.user_id, updated_by=p.user_id,
    )
    db.add(g)
    try:
        await db.flush()
        await AuditWriter(db).record(
            tenant_id=p.tenant_id, actor_id=p.user_id, entity_type="resolver_group", entity_id=g.group_id,
            action="create", after={"name": g.name, "lead_user_id": str(g.lead_user_id) if g.lead_user_id else None},
        )
        await db.commit()
    except DBAPIError as e:
        await db.rollback()
        raise translate_db_error(e)
    await db.refresh(g)
    return g


@router.patch("/{group_id}", response_model=GroupOut)
async def update_group(
    group_id: UUID,
    payload: GroupPatch,
    db: AsyncSession = Depends(get_db),
    p: Principal = Depends(require_permission(P.TENANT_GROUPS_MANAGE)),
) -> ResolverGroup:
    g = await _group(db, p, group_id)
    before = {"name": g.name, "lead_user_id": str(g.lead_user_id) if g.lead_user_id else None, "is_active": g.is_active}
    data = payload.model_dump(exclude_unset=True)
    if g.is_triage and data.get("is_active") is False:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "The triage group cannot be deactivated")
    for k, v in data.items():
        setattr(g, k, v)
    g.updated_by = p.user_id
    try:
        await db.flush()
        await AuditWriter(db).record(
            tenant_id=p.tenant_id, actor_id=p.user_id, entity_type="resolver_group", entity_id=g.group_id,
            action="update", before=before, after={k: (str(v) if isinstance(v, UUID) else v) for k, v in data.items()},
        )
        await db.commit()
    except DBAPIError as e:
        await db.rollback()
        raise translate_db_error(e)
    await db.refresh(g)
    return g


@router.get("/{group_id}/members", response_model=list[GroupMemberOut])
async def list_members(
    group_id: UUID,
    db: AsyncSession = Depends(get_db),
    p: Principal = Depends(require_permission(P.TICKETS_READ_GROUP, P.TENANT_GROUPS_MANAGE, any_of=True)),
) -> list[GroupMemberOut]:
    g = await _group(db, p, group_id)
    if not (p.has(P.TENANT_GROUPS_MANAGE) or g.group_id in p.group_ids):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Group not found")
    rows = await db.execute(
        select(GroupMember.user_id, GroupMember.is_active, AppUser.email)
        .join(AppUser, AppUser.user_id == GroupMember.user_id, isouter=True)
        .where(GroupMember.group_id == g.group_id, GroupMember.tenant_id == p.tenant_id)
    )
    return [GroupMemberOut(user_id=u, is_active=a, email=e) for u, a, e in rows]


@router.put("/{group_id}/members/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def add_member(
    group_id: UUID,
    user_id: UUID,
    db: AsyncSession = Depends(get_db),
    p: Principal = Depends(require_permission(P.TICKETS_READ_GROUP, P.TENANT_GROUPS_MANAGE, any_of=True)),
) -> None:
    g = await _group(db, p, group_id)
    if not _can_manage_members(p, g):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Insufficient permissions")
    row = (
        await db.execute(select(GroupMember).where(GroupMember.group_id == g.group_id, GroupMember.user_id == user_id))
    ).scalar_one_or_none()
    try:
        if row is None:
            db.add(GroupMember(tenant_id=p.tenant_id, group_id=g.group_id, user_id=user_id, created_by=p.user_id))
        else:
            row.is_active = True
        await db.flush()  # staff-membership rule is enforced by a DB trigger
        await AuditWriter(db).record(
            tenant_id=p.tenant_id, actor_id=p.user_id, entity_type="resolver_group", entity_id=g.group_id,
            action="member_add", after={"user_id": str(user_id)},
        )
        await db.commit()
    except DBAPIError as e:
        await db.rollback()
        raise translate_db_error(e)


@router.delete("/{group_id}/members/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_member(
    group_id: UUID,
    user_id: UUID,
    db: AsyncSession = Depends(get_db),
    p: Principal = Depends(require_permission(P.TICKETS_READ_GROUP, P.TENANT_GROUPS_MANAGE, any_of=True)),
) -> None:
    g = await _group(db, p, group_id)
    if not _can_manage_members(p, g):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Insufficient permissions")
    row = (
        await db.execute(
            select(GroupMember).where(
                GroupMember.group_id == g.group_id, GroupMember.user_id == user_id, GroupMember.tenant_id == p.tenant_id
            )
        )
    ).scalar_one_or_none()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Member not found")
    row.is_active = False
    await AuditWriter(db).record(
        tenant_id=p.tenant_id, actor_id=p.user_id, entity_type="resolver_group", entity_id=g.group_id,
        action="member_remove", before={"user_id": str(user_id)},
    )
    await db.commit()
