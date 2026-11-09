from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import CurrentUser
from app.db import get_db
from app.models import AuditEvent
from app.permissions import require_admin
from app.schemas.admin import AuditOut
from app.services.people import user_names

router = APIRouter(prefix="/audit", tags=["audit"])


@router.get("", response_model=list[AuditOut])
async def list_audit(
    entity_type: str | None = None,
    limit: int = Query(default=100, le=500),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_admin),
) -> list[AuditOut]:
    stmt = select(AuditEvent).where(AuditEvent.tenant_id == user.tenant_id)
    if entity_type:
        stmt = stmt.where(AuditEvent.entity_type == entity_type)
    rows = list(
        (
            await db.execute(
                stmt.order_by(AuditEvent.occurred_at.desc()).limit(limit).offset(offset)
            )
        ).scalars()
    )
    names = await user_names(db, user.tenant_id, [r.actor_id for r in rows])
    return [
        AuditOut(
            audit_id=r.audit_id, actor_id=r.actor_id, actor_name=names.get(r.actor_id),
            entity_type=r.entity_type, entity_id=r.entity_id, action=r.action,
            before_data=r.before_data, after_data=r.after_data, occurred_at=r.occurred_at,
        )
        for r in rows
    ]
