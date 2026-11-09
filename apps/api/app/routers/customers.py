from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.audit import AuditWriter
from app.auth import CurrentUser
from app.db import get_db
from app.models import CustomerContact, CustomerOrganisation, CustomerSite
from app.permissions import require_admin, require_staff
from app.schemas.customer import (
    ContactCreate,
    ContactOut,
    ContactUpdate,
    CustomerCreate,
    CustomerOut,
    CustomerStatusPatch,
    CustomerUpdate,
    SiteCreate,
    SiteOut,
)

router = APIRouter(tags=["customers"])


async def _get_customer(db: AsyncSession, tenant_id: UUID, customer_id: UUID) -> CustomerOrganisation:
    c = (
        await db.execute(
            select(CustomerOrganisation).where(
                CustomerOrganisation.customer_id == customer_id,
                CustomerOrganisation.tenant_id == tenant_id,
            )
        )
    ).scalar_one_or_none()
    if c is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Customer not found")
    return c


# ------------------------------------------------------------ organisations
@router.get("/customers", response_model=list[CustomerOut])
async def list_customers(
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_staff),
) -> list[CustomerOrganisation]:
    result = await db.execute(
        select(CustomerOrganisation)
        .where(CustomerOrganisation.tenant_id == user.tenant_id)
        .order_by(CustomerOrganisation.name)
    )
    return list(result.scalars().all())


@router.post("/customers", response_model=CustomerOut, status_code=status.HTTP_201_CREATED)
async def create_customer(
    payload: CustomerCreate,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_admin),
) -> CustomerOrganisation:
    exists = await db.execute(
        select(CustomerOrganisation.customer_id).where(
            CustomerOrganisation.tenant_id == user.tenant_id,
            CustomerOrganisation.code == payload.code,
        )
    )
    if exists.scalar_one_or_none():
        raise HTTPException(status.HTTP_409_CONFLICT, f"Customer code '{payload.code}' already exists")

    customer = CustomerOrganisation(
        tenant_id=user.tenant_id,
        code=payload.code.strip(),
        name=payload.name.strip(),
        status="active",
        notes=payload.notes,
        created_by=user.user_id,
        updated_by=user.user_id,
    )
    db.add(customer)
    await db.flush()
    await AuditWriter(db).record(
        tenant_id=user.tenant_id,
        actor_id=user.user_id,
        entity_type="customer_organisation",
        entity_id=customer.customer_id,
        action="create",
        after={"code": customer.code, "name": customer.name, "status": customer.status},
    )
    await db.commit()
    await db.refresh(customer)
    return customer


@router.patch("/customers/{customer_id}", response_model=CustomerOut)
async def update_customer(
    customer_id: UUID,
    payload: CustomerUpdate,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_admin),
) -> CustomerOrganisation:
    c = await _get_customer(db, user.tenant_id, customer_id)
    before = {"name": c.name, "notes": c.notes, "primary_contact_id": str(c.primary_contact_id) if c.primary_contact_id else None}
    sent = payload.model_fields_set
    if "name" in sent and payload.name:
        c.name = payload.name.strip()
    if "notes" in sent:
        c.notes = payload.notes
    if "primary_contact_id" in sent:
        if payload.primary_contact_id is not None:
            ok = (
                await db.execute(
                    select(CustomerContact.contact_id).where(
                        CustomerContact.contact_id == payload.primary_contact_id,
                        CustomerContact.customer_id == customer_id,
                        CustomerContact.tenant_id == user.tenant_id,
                    )
                )
            ).first()
            if ok is None:
                raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Contact is not part of this customer")
        c.primary_contact_id = payload.primary_contact_id
    c.updated_by = user.user_id
    await AuditWriter(db).record(
        tenant_id=user.tenant_id, actor_id=user.user_id,
        entity_type="customer_organisation", entity_id=c.customer_id, action="update",
        before=before,
        after={"name": c.name, "notes": c.notes, "primary_contact_id": str(c.primary_contact_id) if c.primary_contact_id else None},
    )
    await db.commit()
    await db.refresh(c)
    return c


@router.patch("/customers/{customer_id}/status", response_model=CustomerOut)
async def update_status(
    customer_id: UUID,
    payload: CustomerStatusPatch,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_admin),
) -> CustomerOrganisation:
    customer = await _get_customer(db, user.tenant_id, customer_id)
    before = {"status": customer.status}
    customer.status = payload.status
    customer.updated_by = user.user_id
    await AuditWriter(db).record(
        tenant_id=user.tenant_id,
        actor_id=user.user_id,
        entity_type="customer_organisation",
        entity_id=customer.customer_id,
        action="status_change",
        before=before,
        after={"status": customer.status},
    )
    await db.commit()
    await db.refresh(customer)
    return customer


# ------------------------------------------------------------ contacts
def _contact_out(c: CustomerContact, customer_name: str | None = None) -> ContactOut:
    out = ContactOut.model_validate(c)
    out.customer_name = customer_name
    return out


@router.get("/contacts", response_model=list[ContactOut])
async def list_all_contacts(
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_staff),
) -> list[ContactOut]:
    rows = await db.execute(
        select(CustomerContact, CustomerOrganisation.name)
        .join(CustomerOrganisation, CustomerOrganisation.customer_id == CustomerContact.customer_id)
        .where(CustomerContact.tenant_id == user.tenant_id, CustomerContact.is_active.is_(True))
        .order_by(CustomerOrganisation.name, CustomerContact.name)
    )
    return [_contact_out(c, n) for c, n in rows.all()]


@router.get("/customers/{customer_id}/contacts", response_model=list[ContactOut])
async def list_contacts(
    customer_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_staff),
) -> list[ContactOut]:
    cust = await _get_customer(db, user.tenant_id, customer_id)
    rows = await db.execute(
        select(CustomerContact)
        .where(CustomerContact.customer_id == customer_id, CustomerContact.tenant_id == user.tenant_id)
        .order_by(CustomerContact.name)
    )
    return [_contact_out(c, cust.name) for c in rows.scalars().all()]


@router.post(
    "/customers/{customer_id}/contacts",
    response_model=ContactOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_contact(
    customer_id: UUID,
    payload: ContactCreate,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_admin),
) -> ContactOut:
    cust = await _get_customer(db, user.tenant_id, customer_id)
    if payload.site_id is not None:
        await _check_site(db, user.tenant_id, customer_id, payload.site_id)
    contact = CustomerContact(
        tenant_id=user.tenant_id,
        customer_id=customer_id,
        site_id=payload.site_id,
        name=payload.name.strip(),
        email=payload.email.strip().lower(),
        phone=payload.phone,
        role=payload.role,
    )
    db.add(contact)
    await db.flush()
    await AuditWriter(db).record(
        tenant_id=user.tenant_id, actor_id=user.user_id,
        entity_type="customer_contact", entity_id=contact.contact_id, action="create",
        after={"customer": cust.code, "name": contact.name, "email": contact.email},
    )
    await db.commit()
    await db.refresh(contact)
    return _contact_out(contact, cust.name)


@router.patch("/contacts/{contact_id}", response_model=ContactOut)
async def update_contact(
    contact_id: UUID,
    payload: ContactUpdate,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_admin),
) -> ContactOut:
    c = (
        await db.execute(
            select(CustomerContact).where(
                CustomerContact.contact_id == contact_id,
                CustomerContact.tenant_id == user.tenant_id,
            )
        )
    ).scalar_one_or_none()
    if c is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Contact not found")
    sent = payload.model_fields_set
    if "site_id" in sent and payload.site_id is not None:
        await _check_site(db, user.tenant_id, c.customer_id, payload.site_id)
    # name / email / is_active can't be null; phone / role / site_id can be cleared
    for field in ("name", "email", "is_active"):
        value = getattr(payload, field)
        if field in sent and value is not None:
            setattr(c, field, value.strip().lower() if field == "email" else (value.strip() if isinstance(value, str) else value))
    for field in ("phone", "role", "site_id"):
        if field in sent:
            setattr(c, field, getattr(payload, field))
    await AuditWriter(db).record(
        tenant_id=user.tenant_id, actor_id=user.user_id,
        entity_type="customer_contact", entity_id=c.contact_id, action="update",
        after=payload.model_dump(exclude_unset=True, mode="json"),
    )
    await db.commit()
    await db.refresh(c)
    cust = await _get_customer(db, user.tenant_id, c.customer_id)
    return _contact_out(c, cust.name)


async def _check_site(db: AsyncSession, tenant_id: UUID, customer_id: UUID, site_id: UUID) -> None:
    ok = (
        await db.execute(
            select(CustomerSite.site_id).where(
                CustomerSite.site_id == site_id,
                CustomerSite.customer_id == customer_id,
                CustomerSite.tenant_id == tenant_id,
            )
        )
    ).first()
    if ok is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Site is not part of this customer")


# ------------------------------------------------------------ sites
@router.get("/customers/{customer_id}/sites", response_model=list[SiteOut])
async def list_sites(
    customer_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_staff),
) -> list[CustomerSite]:
    await _get_customer(db, user.tenant_id, customer_id)
    rows = await db.execute(
        select(CustomerSite)
        .where(CustomerSite.customer_id == customer_id, CustomerSite.tenant_id == user.tenant_id)
        .order_by(CustomerSite.name)
    )
    return list(rows.scalars().all())


@router.post(
    "/customers/{customer_id}/sites",
    response_model=SiteOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_site(
    customer_id: UUID,
    payload: SiteCreate,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_admin),
) -> CustomerSite:
    await _get_customer(db, user.tenant_id, customer_id)
    site = CustomerSite(
        tenant_id=user.tenant_id,
        customer_id=customer_id,
        name=payload.name.strip(),
        address=payload.address,
        time_zone=payload.time_zone,
    )
    db.add(site)
    await db.flush()
    await AuditWriter(db).record(
        tenant_id=user.tenant_id, actor_id=user.user_id,
        entity_type="customer_site", entity_id=site.site_id, action="create",
        after={"name": site.name},
    )
    await db.commit()
    await db.refresh(site)
    return site
