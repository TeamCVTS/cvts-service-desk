"""Business calendars and once-off holidays (tenant administrators).

Seeded public holidays are read-only through the API; authorised tenant admins create, update and
deactivate ONCE-OFF holidays, tenant-wide or for a single service. Every change is audited and the
deadlines of still-running tickets that use the affected calendar are recalculated."""
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession

from app.audit import AuditWriter
from app.authz.principal import Principal
from app.authz.roles import P
from app.db import get_db
from app.models import BusinessCalendar, Holiday
from app.models.sla import SlaPolicy  # noqa: F401
from app.permissions import require_permission
from app.schemas.admin import CalendarOut, HolidayCreate, HolidayOut, HolidayPatch
from app.services import sla_engine
from app.services.db_errors import translate_db_error

router = APIRouter(prefix="/calendars", tags=["calendars"])


async def _calendar(db: AsyncSession, p: Principal, calendar_id: UUID) -> BusinessCalendar:
    c = (await db.execute(select(BusinessCalendar).where(BusinessCalendar.calendar_id == calendar_id, BusinessCalendar.tenant_id == p.tenant_id))).scalar_one_or_none()
    if c is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Calendar not found")
    return c


async def _service_ok(db: AsyncSession, p: Principal, service_id: UUID | None) -> None:
    if service_id is None:
        return
    from sqlalchemy import text
    ok = (await db.execute(text("select 1 from public.service where service_id = :s and tenant_id = :t"),
                           {"s": str(service_id), "t": str(p.tenant_id)})).first()
    if ok is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Service not found")


def _snap(h: Holiday) -> dict:
    return {"date": h.holiday_date.isoformat(), "name": h.name, "service_id": str(h.service_id) if h.service_id else None, "is_active": h.is_active}


def _out(h: Holiday, n: int = 0) -> HolidayOut:
    o = HolidayOut.model_validate(h)
    o.tickets_recalculated = n
    return o


@router.get("", response_model=list[CalendarOut])
async def list_calendars(db: AsyncSession = Depends(get_db), p: Principal = Depends(require_permission(P.TENANT_CONFIG_MANAGE))) -> list[BusinessCalendar]:
    return list((await db.execute(select(BusinessCalendar).where(BusinessCalendar.tenant_id == p.tenant_id).order_by(BusinessCalendar.name))).scalars().all())


@router.get("/{calendar_id}/holidays", response_model=list[HolidayOut])
async def list_holidays(
    calendar_id: UUID, include_inactive: bool = Query(default=False), db: AsyncSession = Depends(get_db),
    p: Principal = Depends(require_permission(P.TENANT_CONFIG_MANAGE)),
) -> list[HolidayOut]:
    await _calendar(db, p, calendar_id)
    stmt = select(Holiday).where(Holiday.calendar_id == calendar_id, Holiday.tenant_id == p.tenant_id)
    if not include_inactive:
        stmt = stmt.where(Holiday.is_active.is_(True))
    return [_out(h) for h in (await db.execute(stmt.order_by(Holiday.holiday_date))).scalars()]


@router.post("/{calendar_id}/holidays", response_model=HolidayOut, status_code=status.HTTP_201_CREATED)
async def create_holiday(
    calendar_id: UUID, payload: HolidayCreate, db: AsyncSession = Depends(get_db),
    p: Principal = Depends(require_permission(P.TENANT_CONFIG_MANAGE)),
) -> HolidayOut:
    cal = await _calendar(db, p, calendar_id)
    await _service_ok(db, p, payload.service_id)
    h = Holiday(tenant_id=p.tenant_id, calendar_id=cal.calendar_id, holiday_date=payload.holiday_date, name=payload.name.strip(),
                service_id=payload.service_id, is_adhoc=True, is_active=True, created_by=p.user_id, updated_by=p.user_id)
    db.add(h)
    try:
        await db.flush()
        n = await sla_engine.recompute_open_tickets(db, p.tenant_id, cal.calendar_id, payload.service_id)
        await AuditWriter(db).record(tenant_id=p.tenant_id, actor_id=p.user_id, entity_type="holiday", entity_id=h.holiday_id,
                                     action="create", after={**_snap(h), "tickets_recalculated": n})
        await db.commit()
    except DBAPIError as e:
        await db.rollback()
        raise translate_db_error(e)          # duplicate active holiday on that date/scope -> 409
    await db.refresh(h)
    return _out(h, n)


@router.patch("/{calendar_id}/holidays/{holiday_id}", response_model=HolidayOut)
async def update_holiday(
    calendar_id: UUID, holiday_id: UUID, payload: HolidayPatch, db: AsyncSession = Depends(get_db),
    p: Principal = Depends(require_permission(P.TENANT_CONFIG_MANAGE)),
) -> HolidayOut:
    cal = await _calendar(db, p, calendar_id)
    h = (await db.execute(select(Holiday).where(Holiday.holiday_id == holiday_id, Holiday.calendar_id == cal.calendar_id,
                                                Holiday.tenant_id == p.tenant_id).with_for_update())).scalar_one_or_none()
    if h is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Holiday not found")
    if not h.is_adhoc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Public holidays cannot be edited; add or change once-off holidays only")
    data = payload.model_dump(exclude_unset=True)
    if "service_id" in data:
        await _service_ok(db, p, data["service_id"])
    before, old_service = _snap(h), h.service_id
    for k, v in data.items():
        setattr(h, k, v)
    h.updated_by = p.user_id
    try:
        await db.flush()
        # moving scope/date can affect tickets of the old and the new scope -> recompute the calendar's open tickets
        scope = None if ("service_id" in data and old_service != h.service_id) or "holiday_date" in data else h.service_id
        n = await sla_engine.recompute_open_tickets(db, p.tenant_id, cal.calendar_id, scope)
        await AuditWriter(db).record(tenant_id=p.tenant_id, actor_id=p.user_id, entity_type="holiday", entity_id=h.holiday_id,
                                     action="update", before=before, after={**_snap(h), "tickets_recalculated": n})
        await db.commit()
    except DBAPIError as e:
        await db.rollback()
        raise translate_db_error(e)
    await db.refresh(h)
    return _out(h, n)


@router.delete("/{calendar_id}/holidays/{holiday_id}", response_model=HolidayOut)
async def deactivate_holiday(
    calendar_id: UUID, holiday_id: UUID, db: AsyncSession = Depends(get_db),
    p: Principal = Depends(require_permission(P.TENANT_CONFIG_MANAGE)),
) -> HolidayOut:
    """Soft delete: the row is kept (history) but no longer applies to SLA calculations."""
    cal = await _calendar(db, p, calendar_id)
    h = (await db.execute(select(Holiday).where(Holiday.holiday_id == holiday_id, Holiday.calendar_id == cal.calendar_id,
                                                Holiday.tenant_id == p.tenant_id).with_for_update())).scalar_one_or_none()
    if h is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Holiday not found")
    if not h.is_adhoc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Public holidays cannot be deactivated; only once-off holidays")
    before = _snap(h)
    h.is_active, h.updated_by = False, p.user_id
    await db.flush()
    n = await sla_engine.recompute_open_tickets(db, p.tenant_id, cal.calendar_id, h.service_id)
    await AuditWriter(db).record(tenant_id=p.tenant_id, actor_id=p.user_id, entity_type="holiday", entity_id=h.holiday_id,
                                 action="deactivate", before=before, after={**_snap(h), "tickets_recalculated": n})
    await db.commit()
    await db.refresh(h)
    return _out(h, n)
