from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, Field


class BreakGlassOpen(BaseModel):
    tenant_id: UUID
    reason: str = Field(min_length=1, max_length=2000)  # real minimum enforced in the rules (15 chars)
    duration_minutes: int | None = None
    access_level: str | None = None


class BreakGlassOut(BaseModel):
    session_id: UUID
    admin_user_id: UUID
    tenant_id: UUID
    reason: str
    access_level: str
    started_at: datetime
    expires_at: datetime
    ended_at: datetime | None
    end_reason: str | None

    class Config:
        from_attributes = True


class BreakGlassActionOut(BaseModel):
    occurred_at: datetime
    method: str
    path: str
    query: str | None
    status_code: int | None

    class Config:
        from_attributes = True


class PermissionGrantOut(BaseModel):
    permission: str
    is_active: bool


class SettingsPatch(BaseModel):
    reopen_window_days: int | None = Field(default=None, ge=0, le=365)
    auto_close_days: int | None = Field(default=None, ge=0, le=365)      # 0 disables automatic closure
    auto_close_warning_hours: int | None = Field(default=None, ge=1, le=8760)


class CalendarOut(BaseModel):
    calendar_id: UUID
    name: str
    time_zone: str
    is_24x7: bool
    is_default: bool

    class Config:
        from_attributes = True


class HolidayCreate(BaseModel):
    holiday_date: date
    name: str = Field(min_length=1, max_length=200)
    service_id: UUID | None = None   # None = tenant-wide; set = that service only


class HolidayPatch(BaseModel):
    holiday_date: date | None = None
    name: str | None = Field(default=None, min_length=1, max_length=200)
    service_id: UUID | None = None
    is_active: bool | None = None


class HolidayOut(BaseModel):
    holiday_id: UUID
    calendar_id: UUID
    holiday_date: date
    name: str
    service_id: UUID | None
    is_active: bool
    is_adhoc: bool
    tickets_recalculated: int = 0

    class Config:
        from_attributes = True
