"""Break-glass persistence. The decision rules are pure and tested in app/authz/break_glass.py."""
from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app import db as dbmod
from app.audit import AuditWriter
from app.authz.break_glass import BreakGlassError, SessionFacts, validate_request
from app.config import get_settings
from app.models import BreakGlassAction, BreakGlassSession, Tenant

UTC = timezone.utc


def facts_of(s: BreakGlassSession) -> SessionFacts:
    return SessionFacts(
        session_id=s.session_id, admin_user_id=s.admin_user_id, tenant_id=s.tenant_id,
        access_level=s.access_level, started_at=s.started_at.astimezone(UTC),
        expires_at=s.expires_at.astimezone(UTC), ended_at=s.ended_at.astimezone(UTC) if s.ended_at else None,
    )


async def load_session(db: AsyncSession, session_id: UUID) -> BreakGlassSession | None:
    return (await db.execute(select(BreakGlassSession).where(BreakGlassSession.session_id == session_id))).scalar_one_or_none()


async def tenant_is_active(db: AsyncSession, tenant_id: UUID) -> bool:
    return (await db.execute(select(Tenant.status).where(Tenant.tenant_id == tenant_id))).scalar_one_or_none() == "active"


async def open_session(
    db: AsyncSession, admin_id: UUID, tenant_id: UUID, reason: str | None, minutes: int | None, level: str | None
) -> BreakGlassSession:
    try:
        clean, mins, lvl = validate_request(reason, minutes, level, max_minutes=get_settings().BREAK_GLASS_MAX_MINUTES)
    except BreakGlassError as e:
        raise HTTPException(e.status_code, e.detail)
    if not await tenant_is_active(db, tenant_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Tenant not found")
    # one live session per admin per tenant: reuse is not allowed, end it first
    live = (
        await db.execute(
            select(BreakGlassSession.session_id).where(
                BreakGlassSession.admin_user_id == admin_id, BreakGlassSession.tenant_id == tenant_id,
                BreakGlassSession.ended_at.is_(None), BreakGlassSession.expires_at > datetime.now(UTC),
            )
        )
    ).first()
    if live is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "An active break-glass session for this tenant already exists")
    now = datetime.now(UTC)
    s = BreakGlassSession(
        admin_user_id=admin_id, tenant_id=tenant_id, reason=clean, access_level=lvl,
        started_at=now, expires_at=now + timedelta(minutes=mins),
    )
    db.add(s)
    await db.flush()
    # The OPENING is itself written to the target tenant's audit trail.
    db.info["break_glass_session_id"] = s.session_id
    await AuditWriter(db).record(
        tenant_id=tenant_id, actor_id=admin_id, entity_type="break_glass_session", entity_id=s.session_id,
        action="break_glass_open",
        after={"reason": clean, "access_level": lvl, "expires_at": s.expires_at.isoformat()},
    )
    return s


async def end_session(db: AsyncSession, s: BreakGlassSession, by: UUID | None, why: str) -> None:
    if s.ended_at is not None:
        return
    now = datetime.now(UTC)
    s.ended_at, s.ended_by, s.end_reason = now, by, why
    await AuditWriter(db).record(
        tenant_id=s.tenant_id, actor_id=by or s.admin_user_id, entity_type="break_glass_session",
        entity_id=s.session_id, action="break_glass_end", after={"end_reason": why},
    )


async def close_expired_sessions(db: AsyncSession) -> int:
    """Stamp sessions whose time ran out. Purely bookkeeping: access already stops at expires_at."""
    now = datetime.now(UTC)
    rows = (
        await db.execute(
            select(BreakGlassSession).where(BreakGlassSession.ended_at.is_(None), BreakGlassSession.expires_at <= now)
        )
    ).scalars().all()
    for s in rows:
        s.ended_at, s.end_reason = s.expires_at, "expired"
        await AuditWriter(db).record(
            tenant_id=s.tenant_id, actor_id=s.admin_user_id, entity_type="break_glass_session",
            entity_id=s.session_id, action="break_glass_expired", after={"expired_at": s.expires_at.isoformat()},
        )
    return len(rows)


async def record_action_start(session_id: UUID, tenant_id: UUID, admin_id: UUID, method: str, path: str, query: str | None) -> UUID:
    """Committed immediately in its OWN transaction, so the attempt is recorded even if the
    request later fails or rolls back."""
    async with dbmod.SessionLocal() as s:
        a = BreakGlassAction(session_id=session_id, tenant_id=tenant_id, admin_user_id=admin_id,
                             method=method, path=path, query=query or None)
        s.add(a)
        await s.commit()
        return a.action_id


async def record_action_outcome(action_id: UUID, status_code: int) -> None:
    async with dbmod.SessionLocal() as s:
        await s.execute(
            update(BreakGlassAction).where(BreakGlassAction.action_id == action_id, BreakGlassAction.status_code.is_(None))
            .values(status_code=status_code)
        )
        await s.commit()
