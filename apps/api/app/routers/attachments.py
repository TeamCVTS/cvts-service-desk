from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.audit import AuditWriter
from app.auth import get_principal
from app.authz import access
from app.authz.principal import Principal
from app.authz.roles import P
from app.db import get_db
from app.models import Attachment, Ticket
from app.schemas.ticket import AttachmentOut
from app.services.storage import resolve_path
from app.services.ticket_access import facts_of, fetch_ticket

router = APIRouter(tags=["attachments"])


@router.get("/tickets/{ticket_id}/attachments", response_model=list[AttachmentOut])
async def list_attachments(
    ticket_id: UUID,
    db: AsyncSession = Depends(get_db),
    p: Principal = Depends(get_principal),
) -> list[Attachment]:
    await fetch_ticket(db, p, ticket_id)  # 404 unless the ticket is in scope
    stmt = select(Attachment).where(Attachment.ticket_id == ticket_id, Attachment.tenant_id == p.tenant_id)
    if not p.has(P.ATTACHMENTS_READ_INTERNAL):
        stmt = stmt.where(Attachment.is_internal.is_(False))
    return list((await db.execute(stmt.order_by(Attachment.created_at))).scalars().all())


@router.get("/attachments/{attachment_id}/download")
async def download_attachment(
    attachment_id: UUID,
    db: AsyncSession = Depends(get_db),
    p: Principal = Depends(get_principal),
):
    """Authorise against the PARENT TICKET and the attachment's visibility before any
    byte is served. Unknown, cross-tenant, out-of-scope and internal-for-client are all 404."""
    att = (
        await db.execute(
            select(Attachment).where(Attachment.attachment_id == attachment_id, Attachment.tenant_id == p.tenant_id)
        )
    ).scalar_one_or_none()
    ticket = None
    if att is not None:
        ticket = (
            await db.execute(select(Ticket).where(Ticket.ticket_id == att.ticket_id, Ticket.tenant_id == p.tenant_id))
        ).scalar_one_or_none()
    if att is None or ticket is None or not access.can_download_attachment(p, facts_of(ticket), att.is_internal):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Attachment not found")

    path = resolve_path(att.storage_key)
    await AuditWriter(db).record(
        tenant_id=p.tenant_id, actor_id=p.user_id, entity_type="attachment", entity_id=att.attachment_id,
        action="download", after={"ticket_id": str(att.ticket_id), "internal": att.is_internal},
    )
    await db.commit()
    return FileResponse(
        path, media_type=att.content_type or "application/octet-stream", filename=att.file_name,
        headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"},
    )
