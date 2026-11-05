"""Tenant-administrator endpoints: explicit permission grants (incl. the legacy-role mappings),
tenant settings (reopen window, automatic closure), and visibility of break-glass sessions."""
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.audit import AuditWriter
from app.authz.principal import Principal
from app.authz.roles import CLIENT_ROLES, GRANTABLE_PERMISSIONS, LEGACY_GRANTABLE, LEGACY_ROLE_PERMISSIONS, P, STAFF_ROLES
from app.db import get_db
from app.models import BreakGlassAction, BreakGlassSession, PermissionGrant, Tenant, TenantMembership
from app.permissions import require_permission
from app.schemas.admin import BreakGlassActionOut, BreakGlassOut, PermissionGrantOut, SettingsPatch

router = APIRouter(prefix="/admin", tags=["admin"])

ASSIGNABLE = GRANTABLE_PERMISSIONS | LEGACY_GRANTABLE


async def _roles_of(db: AsyncSession, p: Principal, user_id: UUID) -> set[str]:
    rows = await db.execute(
        select(TenantMembership.role).where(
            TenantMembership.tenant_id == p.tenant_id, TenantMembership.user_id == user_id, TenantMembership.is_active.is_(True)
        )
    )
    return set(rows.scalars().all())


def _check_assignable(permission: str, roles: set[str]) -> None:
    if permission not in ASSIGNABLE:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Permission cannot be granted individually")
    if permission in LEGACY_GRANTABLE:
        needed = next(r for r, perm in LEGACY_ROLE_PERMISSIONS.items() if perm == permission)
        if needed not in roles:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, f"User must hold the '{needed}' role for this permission")
    elif not roles & (STAFF_ROLES | CLIENT_ROLES):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "User holds no supported role in this tenant")


@router.get("/users/{user_id}/permissions", response_model=list[PermissionGrantOut])
async def list_grants(
    user_id: UUID, db: AsyncSession = Depends(get_db),
    p: Principal = Depends(require_permission(P.TENANT_USERS_MANAGE)),
) -> list[PermissionGrantOut]:
    rows = await db.execute(select(PermissionGrant).where(PermissionGrant.tenant_id == p.tenant_id, PermissionGrant.user_id == user_id))
    return [PermissionGrantOut(permission=g.permission, is_active=g.is_active) for g in rows.scalars()]


@router.put("/users/{user_id}/permissions/{permission}", status_code=status.HTTP_204_NO_CONTENT)
async def grant_permission(
    user_id: UUID, permission: str, db: AsyncSession = Depends(get_db),
    p: Principal = Depends(require_permission(P.TENANT_USERS_MANAGE)),
) -> None:
    roles = await _roles_of(db, p, user_id)
    if not roles:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found in this tenant")
    _check_assignable(permission, roles)
    row = (
        await db.execute(select(PermissionGrant).where(
            PermissionGrant.tenant_id == p.tenant_id, PermissionGrant.user_id == user_id, PermissionGrant.permission == permission))
    ).scalar_one_or_none()
    if row is None:
        db.add(PermissionGrant(tenant_id=p.tenant_id, user_id=user_id, permission=permission, granted_by=p.user_id))
    else:
        row.is_active, row.granted_by = True, p.user_id
    await AuditWriter(db).record(
        tenant_id=p.tenant_id, actor_id=p.user_id, entity_type="permission_grant", entity_id=user_id,
        action="grant", after={"permission": permission},
    )
    await db.commit()


@router.delete("/users/{user_id}/permissions/{permission}", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_permission(
    user_id: UUID, permission: str, db: AsyncSession = Depends(get_db),
    p: Principal = Depends(require_permission(P.TENANT_USERS_MANAGE)),
) -> None:
    row = (
        await db.execute(select(PermissionGrant).where(
            PermissionGrant.tenant_id == p.tenant_id, PermissionGrant.user_id == user_id, PermissionGrant.permission == permission))
    ).scalar_one_or_none()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Grant not found")
    row.is_active = False
    await AuditWriter(db).record(
        tenant_id=p.tenant_id, actor_id=p.user_id, entity_type="permission_grant", entity_id=user_id,
        action="revoke", before={"permission": permission},
    )
    await db.commit()


@router.get("/settings")
async def get_settings_(
    db: AsyncSession = Depends(get_db), p: Principal = Depends(require_permission(P.TENANT_CONFIG_MANAGE)),
) -> dict:
    return (await db.execute(select(Tenant.settings).where(Tenant.tenant_id == p.tenant_id))).scalar_one()


@router.patch("/settings")
async def patch_settings(
    payload: SettingsPatch, db: AsyncSession = Depends(get_db),
    p: Principal = Depends(require_permission(P.TENANT_CONFIG_MANAGE)),
) -> dict:
    changes = payload.model_dump(exclude_unset=True, exclude_none=True)
    if not changes:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "No settings supplied")
    tenant = (await db.execute(select(Tenant).where(Tenant.tenant_id == p.tenant_id).with_for_update())).scalar_one()
    before = dict(tenant.settings or {})
    merged = {**before, **changes}
    days, warn = merged.get("auto_close_days", 7), merged.get("auto_close_warning_hours", 24)
    if days > 0 and warn >= days * 24:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "auto_close_warning_hours must be shorter than the closure period")
    tenant.settings = merged   # new dict object so the JSONB change is detected
    await AuditWriter(db).record(
        tenant_id=p.tenant_id, actor_id=p.user_id, entity_type="tenant_settings", entity_id=p.tenant_id,
        action="update", before={k: before.get(k) for k in changes}, after=changes,
    )
    await db.commit()
    return merged


@router.get("/break-glass", response_model=list[BreakGlassOut])
async def tenant_break_glass_sessions(
    db: AsyncSession = Depends(get_db), p: Principal = Depends(require_permission(P.AUDIT_READ)),
) -> list[BreakGlassSession]:
    """Transparency: a tenant can see every time a platform admin accessed it, and why."""
    rows = await db.execute(
        select(BreakGlassSession).where(BreakGlassSession.tenant_id == p.tenant_id)
        .order_by(BreakGlassSession.started_at.desc()).limit(200)
    )
    return list(rows.scalars().all())


@router.get("/break-glass/{session_id}/actions", response_model=list[BreakGlassActionOut])
async def tenant_break_glass_actions(
    session_id: UUID, db: AsyncSession = Depends(get_db), p: Principal = Depends(require_permission(P.AUDIT_READ)),
) -> list[BreakGlassAction]:
    exists = (await db.execute(select(func.count()).select_from(BreakGlassSession).where(
        BreakGlassSession.session_id == session_id, BreakGlassSession.tenant_id == p.tenant_id))).scalar_one()
    if not exists:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Session not found")
    rows = await db.execute(select(BreakGlassAction).where(
        BreakGlassAction.session_id == session_id, BreakGlassAction.tenant_id == p.tenant_id).order_by(BreakGlassAction.occurred_at))
    return list(rows.scalars().all())
