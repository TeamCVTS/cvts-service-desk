from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class ChangeCreate(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    description: str = Field(min_length=1)
    reason: str = Field(min_length=1)
    affected_service_id: UUID | None = None
    priority: str = Field(default="normal", pattern="^(low|normal|high|urgent)$")
    planned_window_start: datetime | None = None
    planned_window_end: datetime | None = None
    risk: str | None = Field(default=None, pattern="^(low|medium|high)$")
    impact: str | None = Field(default=None, pattern="^(low|medium|high)$")
    implementation_plan: str | None = None
    backout_plan: str | None = None


class ChangeUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=300)
    description: str | None = None
    reason: str | None = None
    affected_service_id: UUID | None = None
    priority: str | None = Field(default=None, pattern="^(low|normal|high|urgent)$")
    planned_window_start: datetime | None = None
    planned_window_end: datetime | None = None
    risk: str | None = Field(default=None, pattern="^(low|medium|high)$")
    impact: str | None = Field(default=None, pattern="^(low|medium|high)$")
    implementation_plan: str | None = None
    backout_plan: str | None = None


class ChangeStatusPatch(BaseModel):
    status: str
    outcome: str | None = None
    status_reason: str | None = None


class ChangeDetailOut(BaseModel):
    change_id: UUID
    ticket_id: UUID
    reason: str
    affected_service_id: UUID | None
    planned_window_start: datetime | None
    planned_window_end: datetime | None
    risk: str | None
    impact: str | None
    implementation_plan: str | None
    backout_plan: str | None
    outcome: str | None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class ChangeOut(BaseModel):
    ticket_id: UUID
    reference: int
    title: str
    description: str
    status: str
    priority: str
    type: str
    group_id: UUID | None
    group_name: str | None = None
    assignee_user_id: UUID | None
    status_reason: str | None
    created_at: datetime
    updated_at: datetime
    change_detail: ChangeDetailOut | None = None

    class Config:
        from_attributes = True