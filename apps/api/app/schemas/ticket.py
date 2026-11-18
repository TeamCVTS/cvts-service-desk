from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

PRIORITY_PATTERN = "^(low|normal|high|urgent)$"
LEVEL_PATTERN = "^(low|medium|high)$"


class TicketCreate(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    description: str = Field(min_length=1)
    type: str = Field(default="incident", pattern="^(incident|service_request|change)$")
    priority: str = Field(default="normal", pattern=PRIORITY_PATTERN)
    impact: str | None = Field(default=None, pattern=LEVEL_PATTERN)
    urgency: str | None = Field(default=None, pattern=LEVEL_PATTERN)
    customer_id: UUID | None = None
    requester_contact_id: UUID | None = None
    group_id: UUID | None = None
    service_id: UUID | None = None


class TicketOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    ticket_id: UUID
    reference: int
    type: str
    title: str
    description: str
    status: str
    priority: str
    impact: str | None = None
    urgency: str | None = None
    channel: str
    customer_id: UUID | None
    customer_name: str | None = None
    requester_contact_id: UUID | None
    requester_name: str | None
    requester_email: str | None
    requester_phone: str | None
    group_id: UUID | None = None
    group_name: str | None = None
    service_id: UUID | None = None
    assignee_user_id: UUID | None
    assignee_name: str | None = None
    resolution_summary: str | None
    status_reason: str | None
    first_response_at: datetime | None
    resolved_at: datetime | None
    closed_at: datetime | None
    reopened_count: int
    created_at: datetime
    updated_at: datetime

    response_due_at: datetime | None = None
    resolution_due_at: datetime | None = None
    response_result: str | None = None
    resolution_result: str | None = None

    # statuses the *current user* may move this ticket to
    allowed_next: list[str] = []


class TicketStatusPatch(BaseModel):
    status: str
    resolution_summary: str | None = None
    status_reason: str | None = None


class TicketAssignPatch(BaseModel):
    assignee_user_id: UUID | None = None


class TicketPatch(BaseModel):
    """Triage fields, staff only. Omitted fields are left unchanged."""

    priority: str | None = Field(default=None, pattern=PRIORITY_PATTERN)
    impact: str | None = Field(default=None, pattern=LEVEL_PATTERN)
    urgency: str | None = Field(default=None, pattern=LEVEL_PATTERN)
    group_id: UUID | None = None
    clear_group: bool = False
    group_reason: str | None = None
    service_id: UUID | None = None


class ActivityCreate(BaseModel):
    kind: str = Field(pattern="^(public|internal)$")
    body: str = Field(min_length=1)


class ActivityOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    activity_id: UUID
    kind: str
    author_id: UUID | None
    author_name: str | None
    body: str | None
    before_value: str | None
    after_value: str | None
    created_at: datetime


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
    full_name: str | None = None
    roles: list[str]
    area: str | None = None
    contact: ContactLinkOut | None = None
