from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class CustomerCreate(BaseModel):
    code: str = Field(min_length=1, max_length=50)
    name: str = Field(min_length=1, max_length=200)
    notes: str | None = None


class CustomerOut(BaseModel):
    customer_id: UUID
    code: str
    name: str
    status: str
    notes: str | None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class CustomerStatusPatch(BaseModel):
    status: str = Field(pattern="^(active|inactive)$")