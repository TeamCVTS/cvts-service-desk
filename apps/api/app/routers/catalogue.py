import re
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.audit import AuditWriter
from app.auth import CurrentUser, require_tenant
from app.db import get_db
from app.models import CatalogueItem, ResolverGroup
from app.permissions import require_admin
from app.schemas.admin import CatalogueCreate, CatalogueOut, CatalogueUpdate

router = APIRouter(prefix="/catalogue", tags=["catalogue"])


def _slugify(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_") or "item"


def _validate_definition(fields: list[dict], title_field: str | None) -> None:
    keys = [f["key"] for f in fields]
    if len(keys) != len(set(keys)):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Field keys must be unique")
    for f in fields:
        if f["kind"] == "select" and not f.get("options"):
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_ENTITY, f"Choice field '{f['label']}' needs options"
            )
    if title_field and title_field not in keys:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY, "Title field must be one of the form fields"
        )


async def _check_group(db: AsyncSession, tenant_id: UUID, group_id: UUID | None) -> None:
    if group_id is None:
        return
    ok = (
        await db.execute(
            select(ResolverGroup.group_id).where(
                ResolverGroup.group_id == group_id, ResolverGroup.tenant_id == tenant_id
            )
        )
    ).first()
    if ok is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Unknown routing group")


@router.get("", response_model=list[CatalogueOut])
async def list_items(
    all: bool = Query(default=False, description="Admins only: include drafts and retired items"),
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_tenant),
) -> list[CatalogueItem]:
    stmt = select(CatalogueItem).where(CatalogueItem.tenant_id == user.tenant_id)
    if not (all and user.is_admin):
        stmt = stmt.where(CatalogueItem.status == "published")
    rows = await db.execute(stmt.order_by(CatalogueItem.name))
    return list(rows.scalars().all())


@router.post("", response_model=CatalogueOut, status_code=status.HTTP_201_CREATED)
async def create_item(
    payload: CatalogueCreate,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_admin),
) -> CatalogueItem:
    fields = [f.model_dump() for f in payload.fields]
    _validate_definition(fields, payload.title_field)
    await _check_group(db, user.tenant_id, payload.routing_group_id)

    base = _slugify(payload.name)
    slug, n = base, 1
    taken = set(
        (
            await db.execute(
                select(CatalogueItem.slug).where(CatalogueItem.tenant_id == user.tenant_id)
            )
        ).scalars()
    )
    while slug in taken:
        n += 1
        slug = f"{base}_{n}"

    item = CatalogueItem(
        tenant_id=user.tenant_id,
        slug=slug,
        name=payload.name.strip(),
        blurb=payload.blurb.strip(),
        needs_approval=payload.needs_approval,
        title_field=payload.title_field,
        fields=fields,
        tasks=[t.strip() for t in payload.tasks if t.strip()],
        routing_group_id=payload.routing_group_id,
        status=payload.status,
    )
    db.add(item)
    await db.flush()
    await AuditWriter(db).record(
        tenant_id=user.tenant_id, actor_id=user.user_id,
        entity_type="catalogue_item", entity_id=item.item_id, action="create",
        after={"name": item.name, "status": item.status},
    )
    await db.commit()
    await db.refresh(item)
    return item


@router.patch("/{item_id}", response_model=CatalogueOut)
async def update_item(
    item_id: UUID,
    payload: CatalogueUpdate,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_admin),
) -> CatalogueItem:
    item = (
        await db.execute(
            select(CatalogueItem).where(
                CatalogueItem.item_id == item_id, CatalogueItem.tenant_id == user.tenant_id
            )
        )
    ).scalar_one_or_none()
    if item is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Catalogue item not found")

    sent = payload.model_fields_set
    new_fields = [f.model_dump() for f in payload.fields] if "fields" in sent and payload.fields is not None else item.fields
    new_title = payload.title_field if "title_field" in sent else item.title_field
    _validate_definition(new_fields, new_title)
    if "routing_group_id" in sent:
        await _check_group(db, user.tenant_id, payload.routing_group_id)

    changed_definition = False
    if "name" in sent and payload.name:
        item.name = payload.name.strip()
    if "blurb" in sent and payload.blurb is not None:
        item.blurb = payload.blurb.strip()
    if "needs_approval" in sent and payload.needs_approval is not None:
        changed_definition |= payload.needs_approval != item.needs_approval
        item.needs_approval = payload.needs_approval
    if "fields" in sent and payload.fields is not None:
        changed_definition |= new_fields != item.fields
        item.fields = new_fields
    if "title_field" in sent:
        item.title_field = new_title
    if "tasks" in sent and payload.tasks is not None:
        tasks = [t.strip() for t in payload.tasks if t.strip()]
        changed_definition |= tasks != item.tasks
        item.tasks = tasks
    if "routing_group_id" in sent:
        item.routing_group_id = payload.routing_group_id
    if "status" in sent and payload.status:
        item.status = payload.status
    if changed_definition:
        item.version += 1  # old requests keep their frozen copy of the answers

    await AuditWriter(db).record(
        tenant_id=user.tenant_id, actor_id=user.user_id,
        entity_type="catalogue_item", entity_id=item.item_id, action="update",
        after=payload.model_dump(exclude_unset=True, mode="json"),
    )
    await db.commit()
    await db.refresh(item)
    return item
