from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ServiceCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str | None = None
    fulfilment_group_id: UUID | None = None


class ServiceUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    fulfilment_group_id: UUID | None = None
    is_active: bool | None = None


class ServiceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    service_id: UUID
    name: str
    description: str | None
    owner_user_id: UUID | None
    fulfilment_group_id: UUID | None
    is_active: bool
    created_at: datetime
    updated_at: datetime
