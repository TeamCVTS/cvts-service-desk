from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

PRIORITY_PATTERN = "^(low|normal|high|urgent)$"


class SrCreate(BaseModel):
    item_id: UUID
    answers: dict[str, str] = {}
    priority: str = Field(default="normal", pattern=PRIORITY_PATTERN)
    notes: str | None = None
    # staff may log a request on behalf of a customer contact
    requester_contact_id: UUID | None = None


class SrTransition(BaseModel):
    to: str
    reason: str | None = None


class SrDecision(BaseModel):
    decision: str = Field(pattern="^(approved|rejected)$")
    reason: str | None = None


class SrTaskPatch(BaseModel):
    done: bool


class SrAssign(BaseModel):
    assignee_user_id: UUID | None = None


class SrNote(BaseModel):
    kind: str = Field(pattern="^(public|internal)$")
    body: str = Field(min_length=1)


class SrDetail(BaseModel):
    label: str
    value: str


class SrTaskOut(BaseModel):
    task_id: UUID
    label: str
    done: bool
    position: int


class SrActivityOut(BaseModel):
    activity_id: UUID
    kind: str
    to_status: str | None
    author_name: str | None
    body: str | None
    created_at: datetime


class SrApprovalOut(BaseModel):
    by: str | None
    decision: str
    reason: str | None
    at: datetime | None


class SrOut(BaseModel):
    request_id: UUID
    reference: int
    item_id: UUID | None
    item_name: str
    title: str
    status: str
    priority: str
    needs_approval: bool
    requester_name: str
    requester_email: str | None
    requester_user_id: UUID | None
    customer_id: UUID | None
    customer_name: str | None = None
    assignee_user_id: UUID | None
    assignee_name: str | None
    group_id: UUID | None
    group_name: str | None = None
    created_at: datetime
    updated_at: datetime
    details: list[SrDetail]
    tasks: list[SrTaskOut]
    approval: SrApprovalOut | None
    activities: list[SrActivityOut]
    # statuses the current user may move this request to; approvable = may decide now
    allowed_next: list[str] = []
    can_decide: bool = False
