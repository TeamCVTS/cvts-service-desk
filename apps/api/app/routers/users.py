from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.audit import AuditWriter
from app.auth import CurrentUser
from app.db import get_db
from app.models import (
    CustomerContact,
    CustomerOrganisation,
    GroupMember,
    ResolverGroup,
    TenantMembership,
    UserProfile,
)
from app.permissions import (
    ADMIN_ROLES,
    ASSIGNABLE_ROLES,
    CUSTOMER_ROLES,
    STAFF_ROLES,
    area_for,
    require_admin,
    require_staff,
)
from app.schemas.admin import PasswordReset, StaffOut, UserCreate, UserOut, UserUpdate
from app.services.supabase_admin import SupabaseAdmin, get_supabase_admin

router = APIRouter(tags=["users"])


# ------------------------------------------------------------------ helpers
def _validate_roles(roles: list[str]) -> list[str]:
    roles = sorted(set(roles))
    bad = [r for r in roles if r not in ASSIGNABLE_ROLES]
    if bad:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, f"Unknown role(s): {bad}")
    has_staff = any(r in STAFF_ROLES for r in roles)
    has_customer = any(r in CUSTOMER_ROLES for r in roles)
    if has_staff and has_customer:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "A user is either staff (admin/agent) or a customer, not both",
        )
    return roles


async def _check_customer(db: AsyncSession, tenant_id: UUID, customer_id: UUID | None) -> CustomerOrganisation:
    if customer_id is None:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY, "Customer users must belong to a customer organisation"
        )
    c = (
        await db.execute(
            select(CustomerOrganisation).where(
                CustomerOrganisation.customer_id == customer_id,
                CustomerOrganisation.tenant_id == tenant_id,
            )
        )
    ).scalar_one_or_none()
    if c is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Unknown customer")
    return c


async def _link_contact(
    db: AsyncSession, tenant_id: UUID, customer_id: UUID, user_id: UUID, email: str, name: str
) -> None:
    """Attach the sign-in account to a contact of the customer (creating it if needed)."""
    # release any previous link for this user
    await db.execute(
        CustomerContact.__table__.update()
        .where(CustomerContact.user_id == user_id, CustomerContact.tenant_id == tenant_id)
        .values(user_id=None)
    )
    contact = (
        await db.execute(
            select(CustomerContact).where(
                CustomerContact.tenant_id == tenant_id,
                CustomerContact.customer_id == customer_id,
                func.lower(CustomerContact.email) == email.lower(),
            )
        )
    ).scalar_one_or_none()
    if contact is None:
        db.add(
            CustomerContact(
                tenant_id=tenant_id,
                customer_id=customer_id,
                name=name,
                email=email.lower(),
                user_id=user_id,
            )
        )
    else:
        if contact.user_id is not None and contact.user_id != user_id:
            raise HTTPException(
                status.HTTP_409_CONFLICT, "That contact already has a sign-in account"
            )
        contact.user_id = user_id
        contact.is_active = True


async def _set_groups(
    db: AsyncSession, tenant_id: UUID, user_id: UUID, group_ids: list[UUID]
) -> None:
    if group_ids:
        found = (
            await db.execute(
                select(ResolverGroup.group_id).where(
                    ResolverGroup.tenant_id == tenant_id, ResolverGroup.group_id.in_(group_ids)
                )
            )
        ).scalars().all()
        if set(found) != set(group_ids):
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Unknown group")
    await db.execute(
        delete(GroupMember).where(GroupMember.tenant_id == tenant_id, GroupMember.user_id == user_id)
    )
    for gid in group_ids:
        db.add(GroupMember(group_id=gid, user_id=user_id, tenant_id=tenant_id))


async def _active_admin_count(db: AsyncSession, tenant_id: UUID, excluding: UUID | None = None) -> int:
    stmt = select(func.count(func.distinct(TenantMembership.user_id))).where(
        TenantMembership.tenant_id == tenant_id,
        TenantMembership.is_active.is_(True),
        TenantMembership.role.in_(ADMIN_ROLES),
    )
    if excluding is not None:
        stmt = stmt.where(TenantMembership.user_id != excluding)
    return int((await db.execute(stmt)).scalar_one())


async def _load_users(
    db: AsyncSession, tenant_id: UUID, only: list[UUID] | None = None
) -> list[UserOut]:
    stmt = select(UserProfile).where(UserProfile.tenant_id == tenant_id)
    if only is not None:
        stmt = stmt.where(UserProfile.user_id.in_(only))
    profiles = list((await db.execute(stmt.order_by(UserProfile.full_name))).scalars().all())
    if not profiles:
        return []
    ids = [p.user_id for p in profiles]

    roles: dict[UUID, list[str]] = {}
    for m in (
        await db.execute(
            select(TenantMembership).where(
                TenantMembership.tenant_id == tenant_id, TenantMembership.user_id.in_(ids)
            )
        )
    ).scalars():
        roles.setdefault(m.user_id, []).append(m.role)

    contacts = {
        c.user_id: c
        for c in (
            await db.execute(
                select(CustomerContact).where(
                    CustomerContact.tenant_id == tenant_id, CustomerContact.user_id.in_(ids)
                )
            )
        ).scalars()
    }
    cust_ids = {c.customer_id for c in contacts.values()}
    cust_names = {}
    if cust_ids:
        cust_names = {
            cid: n
            for cid, n in (
                await db.execute(
                    select(CustomerOrganisation.customer_id, CustomerOrganisation.name).where(
                        CustomerOrganisation.customer_id.in_(cust_ids)
                    )
                )
            ).all()
        }
    groups: dict[UUID, list[UUID]] = {}
    for gm in (
        await db.execute(
            select(GroupMember).where(GroupMember.tenant_id == tenant_id, GroupMember.user_id.in_(ids))
        )
    ).scalars():
        groups.setdefault(gm.user_id, []).append(gm.group_id)

    out = []
    for p in profiles:
        r = sorted(roles.get(p.user_id, []))
        c = contacts.get(p.user_id)
        out.append(
            UserOut(
                user_id=p.user_id,
                email=p.email,
                full_name=p.full_name,
                is_active=p.is_active,
                roles=r,
                area=area_for(r),
                customer_id=c.customer_id if c else None,
                customer_name=cust_names.get(c.customer_id) if c else None,
                group_ids=groups.get(p.user_id, []),
                created_at=p.created_at,
            )
        )
    return out


# ------------------------------------------------------------------ endpoints
@router.get("/users", response_model=list[UserOut])
async def list_users(
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_admin),
) -> list[UserOut]:
    return await _load_users(db, user.tenant_id)


@router.get("/staff", response_model=list[StaffOut])
async def list_staff(
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_staff),
) -> list[StaffOut]:
    """Active staff members, for assignment dropdowns."""
    users = await _load_users(db, user.tenant_id)
    return [
        StaffOut(
            user_id=u.user_id, full_name=u.full_name, email=u.email,
            roles=u.roles, group_ids=u.group_ids,
        )
        for u in users
        if u.is_active and u.area in ("admin", "agent")
    ]


@router.post("/users", response_model=UserOut, status_code=status.HTTP_201_CREATED)
async def create_user(
    payload: UserCreate,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_admin),
    sb: SupabaseAdmin = Depends(get_supabase_admin),
) -> UserOut:
    roles = _validate_roles(payload.roles)
    email = payload.email.strip().lower()
    customer = None
    if any(r in CUSTOMER_ROLES for r in roles):
        customer = await _check_customer(db, user.tenant_id, payload.customer_id)

    dup = (
        await db.execute(
            select(UserProfile.user_id).where(
                UserProfile.tenant_id == user.tenant_id,
                func.lower(UserProfile.email) == email,
            )
        )
    ).first()
    if dup:
        raise HTTPException(status.HTTP_409_CONFLICT, "A user with this email already exists")

    new_id = await sb.create_user(email, payload.password, payload.full_name.strip())

    db.add(
        UserProfile(
            user_id=new_id, tenant_id=user.tenant_id, email=email,
            full_name=payload.full_name.strip(),
        )
    )
    await db.flush()
    for role in roles:
        db.add(TenantMembership(user_id=new_id, tenant_id=user.tenant_id, role=role))
    if customer is not None:
        await _link_contact(db, user.tenant_id, customer.customer_id, new_id, email, payload.full_name.strip())
    if payload.group_ids and any(r in STAFF_ROLES for r in roles):
        await _set_groups(db, user.tenant_id, new_id, payload.group_ids)

    await AuditWriter(db).record(
        tenant_id=user.tenant_id, actor_id=user.user_id,
        entity_type="user", entity_id=new_id, action="create",
        after={"email": email, "roles": roles},
    )
    await db.commit()
    return (await _load_users(db, user.tenant_id, [new_id]))[0]


@router.patch("/users/{user_id}", response_model=UserOut)
async def update_user(
    user_id: UUID,
    payload: UserUpdate,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_admin),
) -> UserOut:
    profile = (
        await db.execute(
            select(UserProfile).where(
                UserProfile.user_id == user_id, UserProfile.tenant_id == user.tenant_id
            )
        )
    ).scalar_one_or_none()
    if profile is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")

    sent = payload.model_fields_set
    current = (await _load_users(db, user.tenant_id, [user_id]))[0]
    before = {"roles": current.roles, "is_active": current.is_active, "full_name": current.full_name}

    new_roles = _validate_roles(payload.roles) if "roles" in sent and payload.roles is not None else current.roles
    if not new_roles:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "A user needs at least one role")
    new_active = payload.is_active if "is_active" in sent and payload.is_active is not None else current.is_active

    was_admin = bool(set(current.roles) & ADMIN_ROLES) and current.is_active
    will_be_admin = bool(set(new_roles) & ADMIN_ROLES) and new_active
    if user_id == user.user_id and (not will_be_admin):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "You can't remove your own administrator access or deactivate yourself",
        )
    if was_admin and not will_be_admin and await _active_admin_count(db, user.tenant_id, user_id) == 0:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY, "The tenant must keep at least one active administrator"
        )

    if "full_name" in sent and payload.full_name:
        profile.full_name = payload.full_name.strip()

    if "roles" in sent and payload.roles is not None:
        await db.execute(
            delete(TenantMembership).where(
                TenantMembership.tenant_id == user.tenant_id, TenantMembership.user_id == user_id
            )
        )
        for role in new_roles:
            db.add(TenantMembership(user_id=user_id, tenant_id=user.tenant_id, role=role, is_active=new_active))
    elif "is_active" in sent:
        await db.execute(
            TenantMembership.__table__.update()
            .where(TenantMembership.tenant_id == user.tenant_id, TenantMembership.user_id == user_id)
            .values(is_active=new_active)
        )
    if "is_active" in sent and payload.is_active is not None:
        profile.is_active = new_active
        if "roles" in sent:
            await db.execute(
                TenantMembership.__table__.update()
                .where(TenantMembership.tenant_id == user.tenant_id, TenantMembership.user_id == user_id)
                .values(is_active=new_active)
            )

    if any(r in CUSTOMER_ROLES for r in new_roles):
        cust_id = payload.customer_id if "customer_id" in sent and payload.customer_id else current.customer_id
        cust = await _check_customer(db, user.tenant_id, cust_id)
        if cust_id != current.customer_id or "roles" in sent:
            await _link_contact(db, user.tenant_id, cust.customer_id, user_id, profile.email, profile.full_name)
    if "group_ids" in sent and payload.group_ids is not None:
        await _set_groups(db, user.tenant_id, user_id, payload.group_ids)

    await AuditWriter(db).record(
        tenant_id=user.tenant_id, actor_id=user.user_id,
        entity_type="user", entity_id=user_id, action="update",
        before=before, after={"roles": new_roles, "is_active": new_active, "full_name": profile.full_name},
    )
    await db.commit()
    return (await _load_users(db, user.tenant_id, [user_id]))[0]


@router.post("/users/{user_id}/password", status_code=status.HTTP_204_NO_CONTENT)
async def reset_password(
    user_id: UUID,
    payload: PasswordReset,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_admin),
    sb: SupabaseAdmin = Depends(get_supabase_admin),
) -> None:
    exists = (
        await db.execute(
            select(UserProfile.user_id).where(
                UserProfile.user_id == user_id, UserProfile.tenant_id == user.tenant_id
            )
        )
    ).first()
    if exists is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")
    await sb.set_password(user_id, payload.password)
    await AuditWriter(db).record(
        tenant_id=user.tenant_id, actor_id=user.user_id,
        entity_type="user", entity_id=user_id, action="password_reset",
    )
    await db.commit()
