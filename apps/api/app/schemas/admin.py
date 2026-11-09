from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


# ---------------- users ----------------
class UserCreate(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    full_name: str = Field(min_length=1, max_length=200)
    password: str = Field(min_length=8, max_length=72)
    roles: list[str] = Field(min_length=1)
    customer_id: UUID | None = None  # required when a customer role is given
    phone: str | None = None
    group_ids: list[UUID] = []


class UserUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=200)
    roles: list[str] | None = None
    customer_id: UUID | None = None
    is_active: bool | None = None
    group_ids: list[UUID] | None = None


class PasswordReset(BaseModel):
    password: str = Field(min_length=8, max_length=72)


class UserOut(BaseModel):
    user_id: UUID
    email: str
    full_name: str
    is_active: bool
    roles: list[str]
    area: str | None
    customer_id: UUID | None = None
    customer_name: str | None = None
    group_ids: list[UUID] = []
    created_at: datetime


class StaffOut(BaseModel):
    user_id: UUID
    full_name: str
    email: str
    roles: list[str]
    group_ids: list[UUID] = []


# ---------------- groups ----------------
class GroupCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str | None = None
    lead_user_id: UUID | None = None


class GroupUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = None
    lead_user_id: UUID | None = None
    is_active: bool | None = None


class GroupMembersPut(BaseModel):
    user_ids: list[UUID]


class GroupOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    group_id: UUID
    name: str
    description: str | None
    lead_user_id: UUID | None
    is_active: bool
    member_ids: list[UUID] = []


# ---------------- SLA ----------------
class SlaPolicyCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    customer_id: UUID | None = None
    ticket_type: str | None = Field(default=None, pattern="^(incident|service_request|change)$")
    priority: str | None = Field(default=None, pattern="^(low|normal|high|urgent)$")
    response_minutes: int = Field(gt=0, le=60 * 24 * 365)
    resolution_minutes: int = Field(gt=0, le=60 * 24 * 365)


class SlaPolicyUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    response_minutes: int | None = Field(default=None, gt=0, le=60 * 24 * 365)
    resolution_minutes: int | None = Field(default=None, gt=0, le=60 * 24 * 365)
    is_active: bool | None = None


class SlaPolicyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    policy_id: UUID
    name: str
    customer_id: UUID | None
    customer_name: str | None = None
    ticket_type: str | None
    priority: str | None
    response_minutes: int
    resolution_minutes: int
    is_active: bool


# ---------------- catalogue ----------------
class CatalogueField(BaseModel):
    key: str = Field(min_length=1, max_length=60, pattern="^[A-Za-z][A-Za-z0-9_]*$")
    label: str = Field(min_length=1, max_length=200)
    kind: str = Field(pattern="^(text|longtext|select|date|number)$")
    required: bool = False
    options: list[str] = []
    placeholder: str | None = None


class CatalogueCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    blurb: str = ""
    needs_approval: bool = True
    title_field: str | None = None
    fields: list[CatalogueField] = []
    tasks: list[str] = []
    routing_group_id: UUID | None = None
    status: str = Field(default="published", pattern="^(draft|published|retired)$")


class CatalogueUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    blurb: str | None = None
    needs_approval: bool | None = None
    title_field: str | None = None
    fields: list[CatalogueField] | None = None
    tasks: list[str] | None = None
    routing_group_id: UUID | None = None
    status: str | None = Field(default=None, pattern="^(draft|published|retired)$")


class CatalogueOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    item_id: UUID
    slug: str
    name: str
    blurb: str
    needs_approval: bool
    title_field: str | None
    fields: list[dict]
    tasks: list[str]
    routing_group_id: UUID | None
    status: str
    version: int


# ---------------- audit ----------------
class AuditOut(BaseModel):
    audit_id: UUID
    actor_id: UUID | None
    actor_name: str | None
    entity_type: str
    entity_id: UUID
    action: str
    before_data: dict | None
    after_data: dict | None
    occurred_at: datetime
