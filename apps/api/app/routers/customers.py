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
from app.models import CustomerManagerAssignment, CustomerOrganisation, TenantMembership
from app.permissions import require_permission
from app.schemas.customer import CustomerCreate, CustomerOut, CustomerStatusPatch
from app.services.db_errors import translate_db_error

router = APIRouter(prefix="/customers", tags=["customers"])


@router.get("", response_model=list[CustomerOut])
async def list_customers(
    db: AsyncSession = Depends(get_db),
    p: Principal = Depends(get_principal),
) -> list[CustomerOrganisation]:
    """Staff see the tenant's customers. Clients only ever see their own organisation(s):
    a requester's own, a customer_manager's explicitly associated ones."""
    stmt = select(CustomerOrganisation).where(CustomerOrganisation.tenant_id == p.tenant_id)
    if not p.has(P.CUSTOMERS_READ):
        own: set[UUID] = set(p.managed_customer_ids)
        if p.contact_customer_id is not None:
            own.add(p.contact_customer_id)
        if not own:
            return []
        stmt = stmt.where(CustomerOrganisation.customer_id.in_(own))
    return list((await db.execute(stmt.order_by(CustomerOrganisation.name))).scalars().all())


@router.post("", response_model=CustomerOut, status_code=status.HTTP_201_CREATED)
async def create_customer(
    payload: CustomerCreate,
    db: AsyncSession = Depends(get_db),
    p: Principal = Depends(require_permission(P.TENANT_CUSTOMERS_MANAGE)),
) -> CustomerOrganisation:
    exists = await db.execute(
        select(CustomerOrganisation.customer_id).where(
            CustomerOrganisation.tenant_id == p.tenant_id, CustomerOrganisation.code == payload.code
        )
    )
    if exists.scalar_one_or_none():
        raise HTTPException(status.HTTP_409_CONFLICT, f"Customer code '{payload.code}' already exists")

    customer = CustomerOrganisation(
        tenant_id=p.tenant_id, code=payload.code, name=payload.name, status="active",
        notes=payload.notes, created_by=p.user_id, updated_by=p.user_id,
    )
    db.add(customer)
    await db.flush()
    await AuditWriter(db).record(
        tenant_id=p.tenant_id, actor_id=p.user_id, entity_type="customer_organisation",
        entity_id=customer.customer_id, action="create",
        after={"code": customer.code, "name": customer.name, "status": customer.status},
    )
    await db.commit()
    await db.refresh(customer)
    return customer


@router.patch("/{customer_id}/status", response_model=CustomerOut)
async def update_status(
    customer_id: UUID,
    payload: CustomerStatusPatch,
    db: AsyncSession = Depends(get_db),
    p: Principal = Depends(require_permission(P.TENANT_CUSTOMERS_MANAGE)),
) -> CustomerOrganisation:
    customer = (
        await db.execute(
            select(CustomerOrganisation).where(
                CustomerOrganisation.customer_id == customer_id, CustomerOrganisation.tenant_id == p.tenant_id
            )
        )
    ).scalar_one_or_none()
    if customer is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Customer not found")
    before = {"status": customer.status}
    customer.status = payload.status
    customer.updated_by = p.user_id
    await AuditWriter(db).record(
        tenant_id=p.tenant_id, actor_id=p.user_id, entity_type="customer_organisation",
        entity_id=customer.customer_id, action="status_change", before=before, after={"status": customer.status},
    )
    await db.commit()
    await db.refresh(customer)
    return customer


# ---- customer_manager association (explicit, per customer) ----
async def _customer_in_tenant(db: AsyncSession, p: Principal, customer_id: UUID) -> CustomerOrganisation:
    c = (
        await db.execute(
            select(CustomerOrganisation).where(
                CustomerOrganisation.customer_id == customer_id, CustomerOrganisation.tenant_id == p.tenant_id
            )
        )
    ).scalar_one_or_none()
    if c is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Customer not found")
    return c


@router.put("/{customer_id}/managers/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def assign_customer_manager(
    customer_id: UUID,
    user_id: UUID,
    db: AsyncSession = Depends(get_db),
    p: Principal = Depends(require_permission(P.TENANT_USERS_MANAGE)),
) -> None:
    await _customer_in_tenant(db, p, customer_id)
    is_manager = (
        await db.execute(
            select(TenantMembership.membership_id).where(
                TenantMembership.tenant_id == p.tenant_id, TenantMembership.user_id == user_id,
                TenantMembership.role == "customer_manager", TenantMembership.is_active.is_(True),
            )
        )
    ).first()
    if is_manager is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "User does not hold the customer_manager role in this tenant")
    row = (
        await db.execute(
            select(CustomerManagerAssignment).where(
                CustomerManagerAssignment.user_id == user_id, CustomerManagerAssignment.customer_id == customer_id
            )
        )
    ).scalar_one_or_none()
    try:
        if row is None:
            db.add(CustomerManagerAssignment(tenant_id=p.tenant_id, user_id=user_id, customer_id=customer_id, created_by=p.user_id))
        else:
            row.is_active = True
        await AuditWriter(db).record(
            tenant_id=p.tenant_id, actor_id=p.user_id, entity_type="customer_manager_assignment",
            entity_id=customer_id, action="assign", after={"user_id": str(user_id), "customer_id": str(customer_id)},
        )
        await db.commit()
    except DBAPIError as e:
        await db.rollback()
        raise translate_db_error(e)


@router.delete("/{customer_id}/managers/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_customer_manager(
    customer_id: UUID,
    user_id: UUID,
    db: AsyncSession = Depends(get_db),
    p: Principal = Depends(require_permission(P.TENANT_USERS_MANAGE)),
) -> None:
    await _customer_in_tenant(db, p, customer_id)
    row = (
        await db.execute(
            select(CustomerManagerAssignment).where(
                CustomerManagerAssignment.tenant_id == p.tenant_id,
                CustomerManagerAssignment.user_id == user_id, CustomerManagerAssignment.customer_id == customer_id,
            )
        )
    ).scalar_one_or_none()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Association not found")
    row.is_active = False
    await AuditWriter(db).record(
        tenant_id=p.tenant_id, actor_id=p.user_id, entity_type="customer_manager_assignment",
        entity_id=customer_id, action="unassign", before={"user_id": str(user_id)},
    )
    await db.commit()
