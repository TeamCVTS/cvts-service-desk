from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.priority_matrix import PriorityMatrix

# Built-in fallback if tenant hasn't configured anything
DEFAULT_MATRIX = {
    ("high", "high"): "urgent",
    ("high", "medium"): "high",
    ("high", "low"): "normal",
    ("medium", "high"): "high",
    ("medium", "medium"): "normal",
    ("medium", "low"): "low",
    ("low", "high"): "normal",
    ("low", "medium"): "low",
    ("low", "low"): "low",
}


async def get_matrix(db: AsyncSession, tenant_id: UUID) -> list[PriorityMatrix]:
    result = await db.execute(
        select(PriorityMatrix)
        .where(PriorityMatrix.tenant_id == tenant_id)
        .order_by(PriorityMatrix.impact, PriorityMatrix.urgency)
    )
    return list(result.scalars().all())


async def resolve_priority(
    db: AsyncSession, tenant_id: UUID, impact: str | None, urgency: str | None
) -> str | None:
    """Resolve a complete impact × urgency pair, preserving the baseline rule
    that priority is not recalculated until both values are selected.
    """
    if impact not in {"low", "medium", "high"} or urgency not in {"low", "medium", "high"}:
        return None
    result = await db.execute(
        select(PriorityMatrix.priority).where(
            PriorityMatrix.tenant_id == tenant_id,
            PriorityMatrix.impact == impact,
            PriorityMatrix.urgency == urgency,
        )
    )
    value = result.scalar_one_or_none()
    if value:
        return value
    return DEFAULT_MATRIX.get((impact, urgency), "normal")


async def upsert_matrix(
    db: AsyncSession, tenant_id: UUID, rows: list[dict]
) -> None:
    """Replace the whole matrix for this tenant."""
    for row in rows:
        impact = row["impact"]
        urgency = row["urgency"]
        priority = row["priority"]
        existing = await db.execute(
            select(PriorityMatrix).where(
                PriorityMatrix.tenant_id == tenant_id,
                PriorityMatrix.impact == impact,
                PriorityMatrix.urgency == urgency,
            )
        )
        obj = existing.scalar_one_or_none()
        if obj:
            obj.priority = priority
        else:
            db.add(
                PriorityMatrix(
                    tenant_id=tenant_id,
                    impact=impact,
                    urgency=urgency,
                    priority=priority,
                )
            )