from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.audit import AuditWriter
from app.auth import CurrentUser, require_tenant
from app.db import get_db
from app.models.knowledge import ArticleFeedback, ArticleVersion, KnowledgeArticle
from app.schemas.knowledge import (
    ArticleCreate,
    ArticleDetailOut,
    ArticleFeedbackCreate,
    ArticleFeedbackOut,
    ArticleOut,
    ArticleUpdate,
    ArticleVersionOut,
)
from app.services.knowledge import (
    InvalidKBTransition,
    get_current_version,
    get_feedback_counts,
    publish_article_version,
    validate_kb_transition,
)

router = APIRouter(prefix="/knowledge", tags=["knowledge"])

AGENT_ROLES = {"agent", "tenant_admin", "platform_admin", "group_lead"}
ADMIN_ROLES = {"tenant_admin", "platform_admin"}


def _is_agent(user: CurrentUser) -> bool:
    return bool(set(user.roles).intersection(AGENT_ROLES))


def _is_admin(user: CurrentUser) -> bool:
    return bool(set(user.roles).intersection(ADMIN_ROLES))


def _can_read_article(article: KnowledgeArticle, user: CurrentUser) -> bool:
    """Internal articles only visible to agents; everyone articles to all;
    customer_specific requires the caller to be in the same tenant AND
    an agent, OR the article's customer matches."""
    if article.status != "published":
        return _is_agent(user)  # drafts only visible to agents
    if article.audience == "internal":
        return _is_agent(user)
    if article.audience == "customer_specific":
        return False  # checked against the requester's customer link in get_article
    return True  # everyone


@router.get("", response_model=list[ArticleOut])
async def list_articles(
    status_filter: str | None = Query(default=None, alias="status"),
    search: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_tenant),
) -> list[KnowledgeArticle]:
    stmt = select(KnowledgeArticle).where(
        KnowledgeArticle.tenant_id == user.tenant_id
    )

    if not _is_agent(user):
        # Requesters never receive draft/review/retired metadata, even if they
        # manually supply a status query parameter.
        if status_filter not in (None, "published"):
            return []
        stmt = stmt.where(KnowledgeArticle.status == "published")
    elif status_filter:
        stmt = stmt.where(KnowledgeArticle.status == status_filter)

    if search:
        like = f"%{search.strip().lower()}%"
        stmt = stmt.where(
            or_(
                KnowledgeArticle.title.ilike(like),
                KnowledgeArticle.summary.ilike(like),
            )
        )

    # Requesters can see public articles and customer-specific articles only
    # for the customer organisation linked to their account.
    if not _is_agent(user):
        from app.services.contacts import get_contact_link
        contact = await get_contact_link(db, user.tenant_id, user.user_id)
        if contact is None:
            stmt = stmt.where(KnowledgeArticle.audience == "everyone")
        else:
            stmt = stmt.where(
                or_(
                    KnowledgeArticle.audience == "everyone",
                    (KnowledgeArticle.audience == "customer_specific")
                    & (KnowledgeArticle.customer_id == contact["customer_id"]),
                )
            )

    stmt = stmt.order_by(KnowledgeArticle.updated_at.desc())
    result = await db.execute(stmt)
    return list(result.scalars().all())


@router.get("/{article_id}", response_model=ArticleDetailOut)
async def get_article(
    article_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_tenant),
) -> ArticleDetailOut:
    result = await db.execute(
        select(KnowledgeArticle).where(
            KnowledgeArticle.article_id == article_id,
            KnowledgeArticle.tenant_id == user.tenant_id,
        )
    )
    article = result.scalar_one_or_none()
    if article is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Article not found")
    if not _can_read_article(article, user):
        if article.status != "published" or article.audience != "customer_specific":
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Article not found")
        from app.services.contacts import get_contact_link
        contact = await get_contact_link(db, user.tenant_id, user.user_id)
        if contact is None or article.customer_id != contact["customer_id"]:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Article not found")

    current = await get_current_version(db, article.article_id)

    # Version history can contain draft and review content. Only staff may
    # inspect that history; customer users receive the published article body
    # without internal draft versions or editorial history.
    versions: list[ArticleVersion] = []
    if _is_agent(user):
        versions_result = await db.execute(
            select(ArticleVersion)
            .where(ArticleVersion.article_id == article.article_id)
            .order_by(ArticleVersion.version_number.desc())
        )
        versions = list(versions_result.scalars().all())

    helpful, not_helpful = await get_feedback_counts(db, article.article_id)

    out = ArticleDetailOut.model_validate(article)
    out.body = current.body if current else None
    out.versions = [ArticleVersionOut.model_validate(v) for v in versions]
    out.feedback_helpful = helpful
    out.feedback_not_helpful = not_helpful
    return out


@router.post("", response_model=ArticleDetailOut, status_code=status.HTTP_201_CREATED)
async def create_article(
    payload: ArticleCreate,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_tenant),
) -> ArticleDetailOut:
    if not _is_agent(user):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Agents only")

    article = KnowledgeArticle(
        tenant_id=user.tenant_id,
        owner_id=user.user_id,
        title=payload.title,
        summary=payload.summary,
        category=payload.category,
        service_id=payload.service_id,
        audience=payload.audience,
        customer_id=payload.customer_id,
        status="draft",
        review_due=payload.review_due,
        current_version=1,
    )
    db.add(article)
    await db.flush()

    # Store first draft as version 1 (not yet published)
    db.add(
        ArticleVersion(
            article_id=article.article_id,
            tenant_id=user.tenant_id,
            version_number=1,
            title=article.title,
            body=payload.body,
            approved_by=None,
        )
    )

    await AuditWriter(db).record(
        tenant_id=user.tenant_id,
        actor_id=user.user_id,
        entity_type="knowledge_article",
        entity_id=article.article_id,
        action="create",
        after={"title": article.title, "status": article.status},
    )
    await db.commit()
    await db.refresh(article)

    current = await get_current_version(db, article.article_id)
    out = ArticleDetailOut.model_validate(article)
    out.body = current.body if current else payload.body
    out.versions = []
    out.feedback_helpful = 0
    out.feedback_not_helpful = 0
    return out


@router.patch("/{article_id}", response_model=ArticleDetailOut)
async def update_article(
    article_id: UUID,
    payload: ArticleUpdate,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_tenant),
) -> ArticleDetailOut:
    if not _is_agent(user):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Agents only")

    result = await db.execute(
        select(KnowledgeArticle).where(
            KnowledgeArticle.article_id == article_id,
            KnowledgeArticle.tenant_id == user.tenant_id,
        )
    )
    article = result.scalar_one_or_none()
    if article is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Article not found")

    # Draft or rejected (in_review → draft) can be edited
    if article.status not in ("draft", "in_review"):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            f"Cannot edit article in status '{article.status}'",
        )

    current = await get_current_version(db, article.article_id)

    if payload.title is not None:
        article.title = payload.title
    if payload.summary is not None:
        article.summary = payload.summary
    if payload.category is not None:
        article.category = payload.category
    if payload.service_id is not None:
        article.service_id = payload.service_id
    if payload.audience is not None:
        article.audience = payload.audience
    if payload.customer_id is not None:
        article.customer_id = payload.customer_id
    if payload.review_due is not None:
        article.review_due = payload.review_due

    if payload.body is not None:
        # Update current draft version's body
        if current is not None and article.status == "draft":
            current.body = payload.body
            current.title = article.title
        else:
            # For in_review, create a new draft version to track the edit
            article.current_version += 1
            db.add(
                ArticleVersion(
                    article_id=article.article_id,
                    tenant_id=user.tenant_id,
                    version_number=article.current_version,
                    title=article.title,
                    body=payload.body,
                )
            )

    article.updated_at = datetime.now(timezone.utc)
    await AuditWriter(db).record(
        tenant_id=user.tenant_id,
        actor_id=user.user_id,
        entity_type="knowledge_article",
        entity_id=article.article_id,
        action="update",
        after={"title": article.title, "status": article.status, "version": article.current_version},
    )
    await db.commit()
    await db.refresh(article)

    current = await get_current_version(db, article.article_id)
    out = ArticleDetailOut.model_validate(article)
    out.body = current.body if current else None
    out.versions = []
    out.feedback_helpful = 0
    out.feedback_not_helpful = 0
    return out


@router.post("/{article_id}/submit-review", response_model=ArticleDetailOut)
async def submit_for_review(
    article_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_tenant),
) -> ArticleDetailOut:
    if not _is_agent(user):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Agents only")
    return await _change_status(db, article_id, "in_review", user)


@router.post("/{article_id}/publish", response_model=ArticleDetailOut)
async def publish(
    article_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_tenant),
) -> ArticleDetailOut:
    if not _is_admin(user):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Admin only")

    result = await db.execute(
        select(KnowledgeArticle).where(
            KnowledgeArticle.article_id == article_id,
            KnowledgeArticle.tenant_id == user.tenant_id,
        )
    )
    article = result.scalar_one_or_none()
    if article is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Article not found")

    if article.status != "in_review":
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            f"Only articles in review can be published (current: {article.status})",
        )

    current = await get_current_version(db, article.article_id)
    if current is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "No content to publish")

    await publish_article_version(db, article, current.body, user.user_id)
    article.updated_at = datetime.now(timezone.utc)

    await AuditWriter(db).record(
        tenant_id=user.tenant_id,
        actor_id=user.user_id,
        entity_type="knowledge_article",
        entity_id=article.article_id,
        action="publish",
        after={"version": article.current_version},
    )
    await db.commit()
    await db.refresh(article)

    current = await get_current_version(db, article.article_id)
    out = ArticleDetailOut.model_validate(article)
    out.body = current.body if current else None
    out.versions = []
    out.feedback_helpful = 0
    out.feedback_not_helpful = 0
    return out


@router.post("/{article_id}/reject", response_model=ArticleDetailOut)
async def reject_review(
    article_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_tenant),
) -> ArticleDetailOut:
    if not _is_agent(user):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Agents only")
    return await _change_status(db, article_id, "draft", user)


@router.post("/{article_id}/retire", response_model=ArticleDetailOut)
async def retire(
    article_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_tenant),
) -> ArticleDetailOut:
    if not _is_admin(user):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Admin only")
    return await _change_status(db, article_id, "retired", user)


@router.post("/{article_id}/feedback", response_model=ArticleFeedbackOut, status_code=status.HTTP_201_CREATED)
async def feedback(
    article_id: UUID,
    payload: ArticleFeedbackCreate,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_tenant),
) -> ArticleFeedback:
    result = await db.execute(
        select(KnowledgeArticle).where(
            KnowledgeArticle.article_id == article_id,
            KnowledgeArticle.tenant_id == user.tenant_id,
        )
    )
    article = result.scalar_one_or_none()
    if article is None or article.status != "published":
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Article not found")
    if not _is_agent(user) and article.audience == "internal":
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Article not found")
    if not _is_agent(user) and article.audience == "customer_specific":
        from app.services.contacts import get_contact_link
        contact = await get_contact_link(db, user.tenant_id, user.user_id)
        if contact is None or article.customer_id != contact["customer_id"]:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Article not found")

    fb = ArticleFeedback(
        article_id=article_id,
        tenant_id=user.tenant_id,
        user_id=user.user_id,
        helpful=payload.helpful,
        comment=payload.comment,
    )
    db.add(fb)
    await db.flush()
    await AuditWriter(db).record(
        tenant_id=user.tenant_id,
        actor_id=user.user_id,
        entity_type="article_feedback",
        entity_id=fb.feedback_id,
        action="create_feedback",
        after={"article_id": str(article_id), "helpful": payload.helpful},
    )
    await db.commit()
    await db.refresh(fb)
    return fb


async def _change_status(
    db: AsyncSession, article_id: UUID, target: str, user: CurrentUser
) -> ArticleDetailOut:
    result = await db.execute(
        select(KnowledgeArticle).where(
            KnowledgeArticle.article_id == article_id,
            KnowledgeArticle.tenant_id == user.tenant_id,
        )
    )
    article = result.scalar_one_or_none()
    if article is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Article not found")

    try:
        validate_kb_transition(article.status, target)
    except InvalidKBTransition as e:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(e))

    before_status = article.status
    article.status = target
    article.updated_at = datetime.now(timezone.utc)
    if target == "retired":
        article.retired_at = datetime.now(timezone.utc)

    await AuditWriter(db).record(
        tenant_id=user.tenant_id,
        actor_id=user.user_id,
        entity_type="knowledge_article",
        entity_id=article.article_id,
        action="status_change",
        before={"status": before_status},
        after={"status": target},
    )
    await db.commit()
    await db.refresh(article)

    current = await get_current_version(db, article.article_id)
    out = ArticleDetailOut.model_validate(article)
    out.body = current.body if current else None
    out.versions = []
    out.feedback_helpful = 0
    out.feedback_not_helpful = 0
    return out