from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.audit import AuditWriter
from app.auth import CurrentUser
from app.db import get_db
from app.models import GroupMember, ResolverGroup, TenantMembership
from app.permissions import STAFF_ROLES, require_admin, require_staff
from app.schemas.admin import GroupCreate, GroupMembersPut, GroupOut, GroupUpdate

router = APIRouter(prefix="/groups", tags=["groups"])


async def _staff_ids(db: AsyncSession, tenant_id: UUID, ids: list[UUID]) -> set[UUID]:
    rows = await db.execute(
        select(TenantMembership.user_id).where(
            TenantMembership.tenant_id == tenant_id,
            TenantMembership.is_active.is_(True),
            TenantMembership.role.in_(STAFF_ROLES),
            TenantMembership.user_id.in_(ids),
        )
    )
    return set(rows.scalars().all())


async def _out(db: AsyncSession, tenant_id: UUID, groups: list[ResolverGroup]) -> list[GroupOut]:
    if not groups:
        return []
    members: dict[UUID, list[UUID]] = {}
    for gm in (
        await db.execute(
            select(GroupMember).where(
                GroupMember.tenant_id == tenant_id,
                GroupMember.group_id.in_([g.group_id for g in groups]),
            )
        )
    ).scalars():
        members.setdefault(gm.group_id, []).append(gm.user_id)
    out = []
    for g in groups:
        o = GroupOut.model_validate(g)
        o.member_ids = members.get(g.group_id, [])
        out.append(o)
    return out


async def _get(db: AsyncSession, tenant_id: UUID, group_id: UUID) -> ResolverGroup:
    g = (
        await db.execute(
            select(ResolverGroup).where(
                ResolverGroup.group_id == group_id, ResolverGroup.tenant_id == tenant_id
            )
        )
    ).scalar_one_or_none()
    if g is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Group not found")
    return g


@router.get("", response_model=list[GroupOut])
async def list_groups(
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_staff),
) -> list[GroupOut]:
    rows = await db.execute(
        select(ResolverGroup)
        .where(ResolverGroup.tenant_id == user.tenant_id)
        .order_by(ResolverGroup.name)
    )
    return await _out(db, user.tenant_id, list(rows.scalars().all()))


@router.post("", response_model=GroupOut, status_code=status.HTTP_201_CREATED)
async def create_group(
    payload: GroupCreate,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_admin),
) -> GroupOut:
    name = payload.name.strip()
    dup = (
        await db.execute(
            select(ResolverGroup.group_id).where(
                ResolverGroup.tenant_id == user.tenant_id, ResolverGroup.name == name
            )
        )
    ).first()
    if dup:
        raise HTTPException(status.HTTP_409_CONFLICT, "A group with this name already exists")
    if payload.lead_user_id and payload.lead_user_id not in await _staff_ids(
        db, user.tenant_id, [payload.lead_user_id]
    ):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Lead must be an active staff member")
    g = ResolverGroup(
        tenant_id=user.tenant_id, name=name,
        description=payload.description, lead_user_id=payload.lead_user_id,
    )
    db.add(g)
    await db.flush()
    await AuditWriter(db).record(
        tenant_id=user.tenant_id, actor_id=user.user_id,
        entity_type="resolver_group", entity_id=g.group_id, action="create", after={"name": name},
    )
    await db.commit()
    await db.refresh(g)
    return (await _out(db, user.tenant_id, [g]))[0]


@router.patch("/{group_id}", response_model=GroupOut)
async def update_group(
    group_id: UUID,
    payload: GroupUpdate,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_admin),
) -> GroupOut:
    g = await _get(db, user.tenant_id, group_id)
    sent = payload.model_fields_set
    if "name" in sent and payload.name:
        g.name = payload.name.strip()
    if "description" in sent:
        g.description = payload.description
    if "lead_user_id" in sent:
        if payload.lead_user_id and payload.lead_user_id not in await _staff_ids(
            db, user.tenant_id, [payload.lead_user_id]
        ):
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Lead must be an active staff member")
        g.lead_user_id = payload.lead_user_id
    if "is_active" in sent and payload.is_active is not None:
        g.is_active = payload.is_active
    await AuditWriter(db).record(
        tenant_id=user.tenant_id, actor_id=user.user_id,
        entity_type="resolver_group", entity_id=g.group_id, action="update",
        after=payload.model_dump(exclude_unset=True, mode="json"),
    )
    await db.commit()
    await db.refresh(g)
    return (await _out(db, user.tenant_id, [g]))[0]


@router.put("/{group_id}/members", response_model=GroupOut)
async def set_members(
    group_id: UUID,
    payload: GroupMembersPut,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_admin),
) -> GroupOut:
    g = await _get(db, user.tenant_id, group_id)
    wanted = set(payload.user_ids)
    if wanted and wanted != await _staff_ids(db, user.tenant_id, list(wanted)):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Members must be active staff")
    await db.execute(
        delete(GroupMember).where(
            GroupMember.group_id == group_id, GroupMember.tenant_id == user.tenant_id
        )
    )
    for uid in wanted:
        db.add(GroupMember(group_id=group_id, user_id=uid, tenant_id=user.tenant_id))
    await AuditWriter(db).record(
        tenant_id=user.tenant_id, actor_id=user.user_id,
        entity_type="resolver_group", entity_id=g.group_id, action="members_set",
        after={"members": sorted(str(u) for u in wanted)},
    )
    await db.commit()
    return (await _out(db, user.tenant_id, [g]))[0]
