"""Platform-administrator endpoints. A platform_admin has NO standing access to tenant data:
these endpoints open, list and end audited, time-boxed break-glass sessions."""
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession

from app.authz.principal import Principal
from app.authz.roles import P
from app.db import get_db
from app.models import BreakGlassAction, BreakGlassSession
from app.permissions import require_permission
from app.schemas.admin import BreakGlassActionOut, BreakGlassOpen, BreakGlassOut
from app.services import break_glass as svc
from app.services.db_errors import translate_db_error

router = APIRouter(prefix="/platform/break-glass", tags=["platform"])


@router.post("", response_model=BreakGlassOut, status_code=status.HTTP_201_CREATED)
async def open_session(
    payload: BreakGlassOpen,
    db: AsyncSession = Depends(get_db),
    p: Principal = Depends(require_permission(P.PLATFORM_BREAK_GLASS)),
) -> BreakGlassSession:
    """Open a time-boxed session for ONE tenant. Use it by sending `X-Break-Glass-Session: <id>`."""
    try:
        s = await svc.open_session(db, p.user_id, payload.tenant_id, payload.reason, payload.duration_minutes, payload.access_level)
        await db.commit()
    except DBAPIError as e:
        await db.rollback()
        raise translate_db_error(e)
    except HTTPException:
        await db.rollback()
        raise
    await db.refresh(s)
    return s


@router.get("", response_model=list[BreakGlassOut])
async def my_sessions(
    db: AsyncSession = Depends(get_db),
    p: Principal = Depends(require_permission(P.PLATFORM_BREAK_GLASS)),
) -> list[BreakGlassSession]:
    rows = await db.execute(
        select(BreakGlassSession).where(BreakGlassSession.admin_user_id == p.user_id)
        .order_by(BreakGlassSession.started_at.desc()).limit(100)
    )
    return list(rows.scalars().all())


async def _own(db: AsyncSession, p: Principal, session_id: UUID) -> BreakGlassSession:
    s = await svc.load_session(db, session_id)
    if s is None or s.admin_user_id != p.user_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Session not found")
    return s


@router.get("/{session_id}/actions", response_model=list[BreakGlassActionOut])
async def my_session_actions(
    session_id: UUID,
    db: AsyncSession = Depends(get_db),
    p: Principal = Depends(require_permission(P.PLATFORM_BREAK_GLASS)),
) -> list[BreakGlassAction]:
    s = await _own(db, p, session_id)
    rows = await db.execute(select(BreakGlassAction).where(BreakGlassAction.session_id == s.session_id).order_by(BreakGlassAction.occurred_at))
    return list(rows.scalars().all())


@router.delete("/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
async def end_session(
    session_id: UUID,
    db: AsyncSession = Depends(get_db),
    p: Principal = Depends(require_permission(P.PLATFORM_BREAK_GLASS)),
) -> None:
    s = await _own(db, p, session_id)
    await svc.end_session(db, s, p.user_id, "manual")
    await db.commit()
