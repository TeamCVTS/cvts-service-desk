from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class TicketCreate(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    description: str = Field(min_length=1)
    type: str = Field(default="incident", pattern="^(incident|service_request)$")
    priority: str = Field(default="normal", pattern="^(low|normal|high|urgent)$")
    customer_id: UUID | None = None
    requester_contact_id: UUID | None = None
    # Staff only: route straight to a group the creator may use (default: triage group)
    group_id: UUID | None = None


class TicketOut(BaseModel):
    ticket_id: UUID
    reference: int
    type: str
    title: str
    description: str
    status: str
    priority: str
    channel: str
    customer_id: UUID | None
    requester_contact_id: UUID | None
    requester_name: str | None
    requester_email: str | None
    requester_phone: str | None
    group_id: UUID | None = None
    assignee_user_id: UUID | None
    resolution_summary: str | None
    status_reason: str | None
    first_response_at: datetime | None
    resolved_at: datetime | None
    closed_at: datetime | None
    reopened_count: int
    first_resolved_at: datetime | None = None
    created_at: datetime
    updated_at: datetime

    response_due_at: datetime | None = None
    resolution_due_at: datetime | None = None
    response_result: str | None = None
    resolution_result: str | None = None

    class Config:
        from_attributes = True


class TicketStatusPatch(BaseModel):
    status: str = Field(pattern="^(new|triage|in_progress|waiting_on_requester|waiting_on_third_party|resolved|closed|cancelled)$")
    resolution_summary: str | None = None
    status_reason: str | None = None


class TicketAssignPatch(BaseModel):
    assignee_user_id: UUID | None = None


class TicketTransfer(BaseModel):
    group_id: UUID
    reason: str = Field(min_length=1, max_length=1000)


class ResolutionCycleOut(BaseModel):
    cycle_no: int
    opened_at: datetime
    opened_reason: str | None
    resolved_at: datetime | None
    resolution_summary: str | None
    closed_at: datetime | None
    reopened_at: datetime | None
    reopen_reason: str | None
    resolution_due_at: datetime | None
    sla_result: str | None

    class Config:
        from_attributes = True


class AttachmentOut(BaseModel):
    attachment_id: UUID
    file_name: str
    content_type: str | None
    size_bytes: int | None
    is_internal: bool
    created_at: datetime

    class Config:
        from_attributes = True


class ActivityCreate(BaseModel):
    kind: str = Field(pattern="^(public|internal)$")
    body: str = Field(min_length=1)


class ActivityOut(BaseModel):
    activity_id: UUID
    kind: str
    author_id: UUID | None
    author_name: str | None
    body: str | None
    before_value: str | None
    after_value: str | None
    created_at: datetime

    class Config:
        from_attributes = True


class ContactLinkOut(BaseModel):
    contact_id: UUID
    name: str
    email: str
    customer_id: UUID
    customer_name: str
    customer_code: str


class MeOut(BaseModel):
    user_id: str
    tenant_id: str
    email: str | None
    roles: list[str]  # verified against the database on this request, not copied from the token
    permissions: list[str] = []
    group_ids: list[str] = []
    managed_customer_ids: list[str] = []
    break_glass_session_id: str | None = None  # set only while acting under an audited break-glass session
    contact: ContactLinkOut | None = None