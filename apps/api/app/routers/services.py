from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.audit import AuditWriter
from app.auth import CurrentUser, require_tenant
from app.db import get_db
from app.models import ResolverGroup, Service
from app.permissions import require_admin
from app.schemas.service import ServiceCreate, ServiceOut, ServiceUpdate

router = APIRouter(prefix="/services", tags=["services"])


async def _check_group(db: AsyncSession, tenant_id: UUID, group_id: UUID | None) -> None:
    if group_id is None:
        return
    result = await db.execute(
        select(ResolverGroup.group_id).where(
            ResolverGroup.group_id == group_id,
            ResolverGroup.tenant_id == tenant_id,
            ResolverGroup.is_active.is_(True),
        )
    )
    if result.scalar_one_or_none() is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Unknown or inactive resolver group")


@router.get("", response_model=list[ServiceOut])
async def list_services(
    include_inactive: bool = False,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_tenant),
) -> list[Service]:
    stmt = select(Service).where(Service.tenant_id == user.tenant_id)
    if not (include_inactive and user.is_staff):
        stmt = stmt.where(Service.is_active.is_(True))
    result = await db.execute(stmt.order_by(Service.name))
    return list(result.scalars().all())


@router.post("", response_model=ServiceOut, status_code=status.HTTP_201_CREATED)
async def create_service(
    payload: ServiceCreate,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_admin),
) -> Service:
    await _check_group(db, user.tenant_id, payload.fulfilment_group_id)
    duplicate = await db.execute(
        select(Service.service_id).where(
            Service.tenant_id == user.tenant_id,
            Service.name == payload.name.strip(),
        )
    )
    if duplicate.scalar_one_or_none() is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "A service with this name already exists")

    service = Service(
        tenant_id=user.tenant_id,
        name=payload.name.strip(),
        description=payload.description,
        owner_user_id=user.user_id,
        fulfilment_group_id=payload.fulfilment_group_id,
    )
    db.add(service)
    await db.flush()
    await AuditWriter(db).record(
        tenant_id=user.tenant_id,
        actor_id=user.user_id,
        entity_type="service",
        entity_id=service.service_id,
        action="create",
        after={"name": service.name, "is_active": service.is_active},
    )
    await db.commit()
    await db.refresh(service)
    return service


@router.patch("/{service_id}", response_model=ServiceOut)
async def update_service(
    service_id: UUID,
    payload: ServiceUpdate,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_admin),
) -> Service:
    result = await db.execute(
        select(Service).where(
            Service.service_id == service_id,
            Service.tenant_id == user.tenant_id,
        )
    )
    service = result.scalar_one_or_none()
    if service is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Service not found")

    changes = payload.model_dump(exclude_unset=True)
    if "name" in changes and payload.name is not None:
        duplicate = await db.execute(
            select(Service.service_id).where(
                Service.tenant_id == user.tenant_id,
                Service.name == payload.name.strip(),
                Service.service_id != service_id,
            )
        )
        if duplicate.scalar_one_or_none() is not None:
            raise HTTPException(status.HTTP_409_CONFLICT, "A service with this name already exists")
    if "fulfilment_group_id" in changes:
        await _check_group(db, user.tenant_id, payload.fulfilment_group_id)

    before = {
        "name": service.name,
        "description": service.description,
        "fulfilment_group_id": str(service.fulfilment_group_id) if service.fulfilment_group_id else None,
        "is_active": service.is_active,
    }
    for field, value in changes.items():
        if field == "name" and value is not None:
            value = value.strip()
        setattr(service, field, value)
    after = {
        "name": service.name,
        "description": service.description,
        "fulfilment_group_id": str(service.fulfilment_group_id) if service.fulfilment_group_id else None,
        "is_active": service.is_active,
    }
    await AuditWriter(db).record(
        tenant_id=user.tenant_id,
        actor_id=user.user_id,
        entity_type="service",
        entity_id=service.service_id,
        action="update",
        before=before,
        after=after,
    )
    await db.commit()
    await db.refresh(service)
    return service
