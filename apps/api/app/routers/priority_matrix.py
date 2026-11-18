from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.audit import AuditWriter
from app.auth import CurrentUser, require_tenant
from app.db import get_db
from app.schemas.priority_matrix import MatrixCellOut, MatrixUpsert
from app.services.priority_matrix import get_matrix, upsert_matrix

router = APIRouter(prefix="/priority-matrix", tags=["configuration"])

ADMIN_ROLES = {"tenant_admin", "platform_admin"}


def _is_admin(user: CurrentUser) -> bool:
    return bool(set(user.roles).intersection(ADMIN_ROLES))


@router.get("", response_model=list[MatrixCellOut])
async def list_matrix(
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_tenant),
) -> list[MatrixCellOut]:
    rows = await get_matrix(db, user.tenant_id)
    return [MatrixCellOut.model_validate(r) for r in rows]


@router.put("", response_model=list[MatrixCellOut])
async def update_matrix(
    payload: MatrixUpsert,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_tenant),
) -> list[MatrixCellOut]:
    if not _is_admin(user):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Admin only")

    if len(payload.rows) != 9:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "Matrix must contain exactly 9 cells (3 impacts × 3 urgencies)",
        )

    seen = {(r.impact, r.urgency) for r in payload.rows}
    if len(seen) != 9:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "Matrix must cover every impact × urgency combination exactly once",
        )

    await upsert_matrix(
        db,
        user.tenant_id,
        [
            {"impact": r.impact, "urgency": r.urgency, "priority": r.priority}
            for r in payload.rows
        ],
    )

    await AuditWriter(db).record(
        tenant_id=user.tenant_id,
        actor_id=user.user_id,
        entity_type="priority_matrix",
        entity_id=user.tenant_id,  # use tenant as the entity for matrix config
        action="update",
        after={"cells": len(payload.rows)},
    )
    await db.commit()

    rows = await get_matrix(db, user.tenant_id)
    return [MatrixCellOut.model_validate(r) for r in rows]