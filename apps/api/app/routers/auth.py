from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import CurrentUser, require_tenant
from app.db import get_db
from app.permissions import area_for
from app.schemas.ticket import ContactLinkOut, MeOut
from app.services.contacts import get_contact_link

router = APIRouter(prefix="/me", tags=["auth"])


@router.get("", response_model=MeOut)
async def me(
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_tenant),
) -> MeOut:
    contact = await get_contact_link(db, user.tenant_id, user.user_id)
    return MeOut(
        user_id=str(user.user_id),
        tenant_id=str(user.tenant_id),
        email=user.email,
        full_name=user.full_name,
        roles=list(user.roles),
        area=area_for(user.roles),
        contact=ContactLinkOut(**contact) if contact else None,
    )
