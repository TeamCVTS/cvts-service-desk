from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AuditEvent


class AuditWriter:
    """Append-only audit trail. Call from every mutating route."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def record(
        self,
        *,
        tenant_id: UUID,
        actor_id: UUID | None,
        entity_type: str,
        entity_id: UUID,
        action: str,
        before: dict[str, Any] | None = None,
        after: dict[str, Any] | None = None,
    ) -> None:
        self.db.add(
            AuditEvent(
                tenant_id=tenant_id,
                actor_id=actor_id,
                entity_type=entity_type,
                entity_id=entity_id,
                action=action,
                before_data=before,
                after_data=after,
                # Actions taken under a platform break-glass session are linked to it.
                break_glass_session_id=self.db.info.get("break_glass_session_id"),
            )
        )