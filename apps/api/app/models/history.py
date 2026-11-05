from datetime import date, datetime, time
from uuid import UUID

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, SmallInteger, String, Text, Time, func
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base

_uuid_pk = dict(primary_key=True, server_default="uuid_generate_v4()")
_ts = lambda **kw: mapped_column(DateTime(timezone=True), **kw)  # noqa: E731


class BusinessCalendar(Base):
    __tablename__ = "business_calendar"

    calendar_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), **_uuid_pk)
    tenant_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("tenant.tenant_id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(Text, nullable=False)
    time_zone: Mapped[str] = mapped_column(String, nullable=False, default="Africa/Johannesburg")
    is_24x7: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_default: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = _ts(server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = _ts(server_default=func.now(), nullable=False)


class BusinessCalendarHours(Base):
    __tablename__ = "business_calendar_hours"

    calendar_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True)
    weekday: Mapped[int] = mapped_column(SmallInteger, primary_key=True)
    start_time: Mapped[time] = mapped_column(Time, primary_key=True)
    tenant_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    end_time: Mapped[time] = mapped_column(Time, nullable=False)


class Holiday(Base):
    __tablename__ = "holiday"

    holiday_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), **_uuid_pk)
    tenant_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    calendar_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    holiday_date: Mapped[date] = mapped_column(Date, nullable=False)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    service_id: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_adhoc: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_by: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True), nullable=True)
    updated_by: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True), nullable=True)
    updated_at: Mapped[datetime] = _ts(server_default=func.now(), onupdate=func.now(), nullable=False)


class SlaPause(Base):
    __tablename__ = "sla_pause"

    pause_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), **_uuid_pk)
    tenant_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    ticket_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    status: Mapped[str] = mapped_column(String, nullable=False)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = _ts(nullable=False)
    ended_at: Mapped[datetime | None] = _ts(nullable=True)
    created_at: Mapped[datetime] = _ts(server_default=func.now(), nullable=False)


class TicketResolutionHistory(Base):
    __tablename__ = "ticket_resolution_history"

    history_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), **_uuid_pk)
    tenant_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    ticket_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    cycle_no: Mapped[int] = mapped_column(Integer, nullable=False)
    opened_at: Mapped[datetime] = _ts(nullable=False)
    opened_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    opened_by: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True), nullable=True)
    resolved_at: Mapped[datetime | None] = _ts(nullable=True)
    resolved_by: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True), nullable=True)
    resolution_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    closed_at: Mapped[datetime | None] = _ts(nullable=True)
    closed_by: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True), nullable=True)
    reopened_at: Mapped[datetime | None] = _ts(nullable=True)
    reopened_by: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True), nullable=True)
    reopen_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    resolution_due_at: Mapped[datetime | None] = _ts(nullable=True)
    sla_result: Mapped[str | None] = mapped_column(String, nullable=True)
    auto_close_warned_at: Mapped[datetime | None] = _ts(nullable=True)
    closed_reason: Mapped[str | None] = mapped_column(String, nullable=True)
    created_at: Mapped[datetime] = _ts(server_default=func.now(), nullable=False)


class TicketGroupHistory(Base):
    __tablename__ = "ticket_group_history"

    history_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), **_uuid_pk)
    tenant_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    ticket_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    from_group_id: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True), nullable=True)
    to_group_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    transferred_by: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True), nullable=True)
    transferred_at: Mapped[datetime] = _ts(server_default=func.now(), nullable=False)


class BreakGlassSession(Base):
    __tablename__ = "break_glass_session"

    session_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), **_uuid_pk)
    admin_user_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    tenant_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    access_level: Mapped[str] = mapped_column(String, nullable=False, default="read")
    started_at: Mapped[datetime] = _ts(server_default=func.now(), nullable=False)
    expires_at: Mapped[datetime] = _ts(nullable=False)
    ended_at: Mapped[datetime | None] = _ts(nullable=True)
    ended_by: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True), nullable=True)
    end_reason: Mapped[str | None] = mapped_column(String, nullable=True)
    created_at: Mapped[datetime] = _ts(server_default=func.now(), nullable=False)


class BreakGlassAction(Base):
    __tablename__ = "break_glass_action"

    action_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), **_uuid_pk)
    session_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    tenant_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    admin_user_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    occurred_at: Mapped[datetime] = _ts(server_default=func.now(), nullable=False)
    method: Mapped[str] = mapped_column(String, nullable=False)
    path: Mapped[str] = mapped_column(Text, nullable=False)
    query: Mapped[str | None] = mapped_column(Text, nullable=True)
    status_code: Mapped[int | None] = mapped_column(Integer, nullable=True)
