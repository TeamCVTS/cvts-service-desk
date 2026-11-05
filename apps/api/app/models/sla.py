from datetime import datetime
from uuid import UUID

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class SlaPolicy(Base):
    __tablename__ = "sla_policy"

    policy_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), primary_key=True, server_default="uuid_generate_v4()"
    )
    tenant_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("tenant.tenant_id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(Text, nullable=False)
    customer_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("customer_organisation.customer_id", ondelete="CASCADE"),
        nullable=True,
    )
    service_id: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True), nullable=True)
    ticket_type: Mapped[str | None] = mapped_column(String, nullable=True)
    priority: Mapped[str | None] = mapped_column(String, nullable=True)
    response_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    resolution_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    calendar_id: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True), nullable=True)
    warning_percent: Mapped[int] = mapped_column(Integer, nullable=False, default=80)
    pause_statuses: Mapped[list[str]] = mapped_column(ARRAY(String), nullable=False, default=list)
    reopen_resolution_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class TicketSla(Base):
    __tablename__ = "ticket_sla"

    ticket_sla_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), primary_key=True, server_default="uuid_generate_v4()"
    )
    ticket_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("ticket.ticket_id", ondelete="CASCADE"),
        nullable=False, unique=True,
    )
    tenant_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("tenant.tenant_id", ondelete="CASCADE"), nullable=False
    )
    policy_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("sla_policy.policy_id"), nullable=False
    )
    response_due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    resolution_due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    response_result: Mapped[str] = mapped_column(String, nullable=False, default="running")
    resolution_result: Mapped[str] = mapped_column(String, nullable=False, default="running")
    calendar_id: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True), nullable=True)
    response_warning_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    resolution_warning_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    response_breached_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    resolution_breached_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )