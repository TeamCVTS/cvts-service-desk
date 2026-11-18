from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class AttachmentOut(BaseModel):
    attachment_id: UUID
    ticket_id: UUID
    activity_id: UUID | None
    file_name: str
    content_type: str | None
    size_bytes: int | None
    created_at: datetime
    download_url: str | None = None  # populated on read

    class Config:
        from_attributes = True