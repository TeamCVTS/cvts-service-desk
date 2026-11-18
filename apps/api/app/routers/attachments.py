from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.audit import AuditWriter
from app.auth import CurrentUser, require_tenant
from app.db import get_db
from app.models.attachment import Attachment
from app.models.ticket import Ticket
from app.schemas.attachment import AttachmentOut
from app.services.storage import (
    MAX_SIZE,
    delete_file,
    signed_download_url,
    upload_file,
)

router = APIRouter(prefix="/attachments", tags=["attachments"])

AGENT_ROLES = {"agent", "tenant_admin", "platform_admin", "group_lead"}


def _is_agent(user: CurrentUser) -> bool:
    return bool(set(user.roles).intersection(AGENT_ROLES))


async def _get_attachment_for_user(
    db: AsyncSession, attachment_id: UUID, user: CurrentUser
) -> Attachment:
    result = await db.execute(
        select(Attachment).where(
            Attachment.attachment_id == attachment_id,
            Attachment.tenant_id == user.tenant_id,
        )
    )
    att = result.scalar_one_or_none()
    if att is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Attachment not found")
    # Ensure ticket is accessible (requester sees own only)
    ticket_result = await db.execute(
        select(Ticket).where(
            Ticket.ticket_id == att.ticket_id,
            Ticket.tenant_id == user.tenant_id,
        )
    )
    ticket = ticket_result.scalar_one_or_none()
    if ticket is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Attachment not found")

    if not _is_agent(user):
        from app.services.contacts import get_contact_link
        contact = await get_contact_link(db, user.tenant_id, user.user_id)
        if contact is None or ticket.requester_contact_id != contact["contact_id"]:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Attachment not found")
    return att


@router.post(
    "/tickets/{ticket_id}",
    response_model=AttachmentOut,
    status_code=status.HTTP_201_CREATED,
)
async def upload_attachment(
    ticket_id: UUID,
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_tenant),
) -> AttachmentOut:
    # Verify ticket exists and is accessible
    result = await db.execute(
        select(Ticket).where(
            Ticket.ticket_id == ticket_id,
            Ticket.tenant_id == user.tenant_id,
        )
    )
    ticket = result.scalar_one_or_none()
    if ticket is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Ticket not found")

    if not _is_agent(user):
        from app.services.contacts import get_contact_link
        contact = await get_contact_link(db, user.tenant_id, user.user_id)
        if contact is None or ticket.requester_contact_id != contact["contact_id"]:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Ticket not found")

    # Bound memory use before passing bytes to the storage client.
    content = await file.read(MAX_SIZE + 1)
    if len(content) > MAX_SIZE:
        raise HTTPException(
            status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            f"File exceeds {MAX_SIZE // (1024 * 1024)} MB",
        )
    key = await upload_file(
        tenant_id=user.tenant_id,
        ticket_id=ticket.ticket_id,
        filename=file.filename or "upload",
        content=content,
        content_type=file.content_type,
    )

    att = Attachment(
        tenant_id=user.tenant_id,
        ticket_id=ticket.ticket_id,
        storage_key=key,
        file_name=file.filename or "upload",
        content_type=file.content_type,
        size_bytes=len(content),
        created_by=user.user_id,
    )
    db.add(att)
    await db.flush()

    await AuditWriter(db).record(
        tenant_id=user.tenant_id,
        actor_id=user.user_id,
        entity_type="attachment",
        entity_id=att.attachment_id,
        action="upload",
        after={"ticket_id": str(ticket.ticket_id), "file_name": att.file_name},
    )
    await db.commit()
    await db.refresh(att)

    out = AttachmentOut.model_validate(att)
    try:
        out.download_url = await signed_download_url(att.storage_key, expires_in=3600)
    except Exception:
        out.download_url = None
    return out


@router.get("/tickets/{ticket_id}", response_model=list[AttachmentOut])
async def list_ticket_attachments(
    ticket_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_tenant),
) -> list[AttachmentOut]:
    result = await db.execute(
        select(Ticket).where(
            Ticket.ticket_id == ticket_id,
            Ticket.tenant_id == user.tenant_id,
        )
    )
    ticket = result.scalar_one_or_none()
    if ticket is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Ticket not found")

    if not _is_agent(user):
        from app.services.contacts import get_contact_link
        contact = await get_contact_link(db, user.tenant_id, user.user_id)
        if contact is None or ticket.requester_contact_id != contact["contact_id"]:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Ticket not found")

    rows = await db.execute(
        select(Attachment)
        .where(Attachment.ticket_id == ticket_id)
        .order_by(Attachment.created_at.desc())
    )
    attachments = list(rows.scalars().all())

    out_list = []
    for att in attachments:
        o = AttachmentOut.model_validate(att)
        try:
            o.download_url = await signed_download_url(att.storage_key, expires_in=3600)
        except Exception:
            o.download_url = None
        out_list.append(o)
    return out_list


@router.get("/{attachment_id}/url", response_model=dict)
async def get_download_url(
    attachment_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_tenant),
) -> dict:
    att = await _get_attachment_for_user(db, attachment_id, user)
    url = await signed_download_url(att.storage_key, expires_in=3600)
    return {"url": url, "expires_in": 3600}


@router.delete("/{attachment_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_attachment(
    attachment_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_tenant),
) -> None:
    att = await _get_attachment_for_user(db, attachment_id, user)
    if not _is_agent(user) and att.created_by != user.user_id:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "Only the uploader or an agent can delete",
        )

    await delete_file(att.storage_key)
    await AuditWriter(db).record(
        tenant_id=user.tenant_id,
        actor_id=user.user_id,
        entity_type="attachment",
        entity_id=att.attachment_id,
        action="delete",
        before={"ticket_id": str(att.ticket_id), "file_name": att.file_name},
    )
    await db.delete(att)
    await db.commit()