from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.customer import CustomerContact, CustomerOrganisation


async def get_contact_link(
    db: AsyncSession, tenant_id: UUID, user_id: UUID
) -> dict | None:
    """Return linked contact + customer info for a customer-side user, or None."""
    result = await db.execute(
        select(CustomerContact, CustomerOrganisation)
        .join(
            CustomerOrganisation,
            CustomerContact.customer_id == CustomerOrganisation.customer_id,
        )
        .where(
            CustomerContact.tenant_id == tenant_id,
            CustomerContact.user_id == user_id,
            CustomerContact.is_active.is_(True),
        )
    )
    row = result.first()
    if row is None:
        return None
    contact, customer = row
    return {
        "contact_id": contact.contact_id,
        "name": contact.name,
        "email": contact.email,
        "customer_id": customer.customer_id,
        "customer_name": customer.name,
        "customer_code": customer.code,
    }
