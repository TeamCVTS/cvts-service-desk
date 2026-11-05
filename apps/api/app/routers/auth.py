from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import get_principal
from app.authz.principal import Principal
from app.db import get_db
from app.schemas.ticket import ContactLinkOut, MeOut
from app.services.contacts import get_contact_link

router = APIRouter(prefix="/me", tags=["auth"])


@router.get("", response_model=MeOut)
async def me(
    db: AsyncSession = Depends(get_db),
    p: Principal = Depends(get_principal),
) -> MeOut:
    """Identity as verified against the database for THIS request."""
    contact = await get_contact_link(db, p.tenant_id, p.user_id) if p.contact_id else None
    return MeOut(
        user_id=str(p.user_id),
        tenant_id=str(p.tenant_id),
        email=p.email,
        roles=sorted(p.roles),
        permissions=sorted(p.permissions),
        group_ids=sorted(str(g) for g in p.group_ids),
        managed_customer_ids=sorted(str(c) for c in p.managed_customer_ids),
        break_glass_session_id=str(p.break_glass_session_id) if p.break_glass_session_id else None,
        contact=ContactLinkOut(**contact) if contact else None,
    )
