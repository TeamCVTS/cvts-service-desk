from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class CustomerCreate(BaseModel):
    code: str = Field(min_length=1, max_length=50)
    name: str = Field(min_length=1, max_length=200)
    notes: str | None = None


class CustomerUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    notes: str | None = None
    primary_contact_id: UUID | None = None


class CustomerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    customer_id: UUID
    code: str
    name: str
    status: str
    notes: str | None
    primary_contact_id: UUID | None = None
    created_at: datetime
    updated_at: datetime


class CustomerStatusPatch(BaseModel):
    status: str = Field(pattern="^(active|inactive)$")


class ContactCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    email: str = Field(min_length=3, max_length=320)
    phone: str | None = None
    role: str | None = None
    site_id: UUID | None = None


class ContactUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    email: str | None = Field(default=None, min_length=3, max_length=320)
    phone: str | None = None
    role: str | None = None
    site_id: UUID | None = None
    is_active: bool | None = None


class ContactOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    contact_id: UUID
    customer_id: UUID
    customer_name: str | None = None
    site_id: UUID | None
    name: str
    email: str
    phone: str | None
    role: str | None
    user_id: UUID | None
    is_active: bool


class SiteCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    address: str | None = None
    time_zone: str | None = None


class SiteOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    site_id: UUID
    customer_id: UUID
    name: str
    address: str | None
    time_zone: str | None
    is_active: bool
