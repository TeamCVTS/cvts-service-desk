from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class GroupCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str | None = None
    lead_user_id: UUID | None = None


class GroupPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = None
    lead_user_id: UUID | None = None
    is_active: bool | None = None


class GroupOut(BaseModel):
    group_id: UUID
    name: str
    description: str | None
    lead_user_id: UUID | None
    is_triage: bool
    is_active: bool
    created_at: datetime

    class Config:
        from_attributes = True


class GroupMemberOut(BaseModel):
    user_id: UUID
    is_active: bool
    email: str | None = None
