from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.knowledge import ArticleFeedback, ArticleVersion, KnowledgeArticle

KB_ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    "draft": {"in_review", "retired"},
    "in_review": {"published", "draft"},
    "published": {"retired"},
    "retired": set(),
}


class InvalidKBTransition(Exception):
    def __init__(self, current: str, target: str):
        super().__init__(f"Cannot transition article from '{current}' to '{target}'")
        self.current = current
        self.target = target


def validate_kb_transition(current: str, target: str) -> None:
    allowed = KB_ALLOWED_TRANSITIONS.get(current, set())
    if target not in allowed:
        raise InvalidKBTransition(current, target)


async def get_current_version(
    db: AsyncSession, article_id: UUID
) -> ArticleVersion | None:
    result = await db.execute(
        select(ArticleVersion)
        .where(ArticleVersion.article_id == article_id)
        .order_by(ArticleVersion.version_number.desc())
        .limit(1)
    )
    return result.scalar_one_or_none()


async def publish_article_version(
    db: AsyncSession,
    article: KnowledgeArticle,
    body: str,
    approved_by: UUID | None,
) -> ArticleVersion:
    article.current_version += 1
    article.published_at = datetime.now(timezone.utc)
    article.status = "published"

    version = ArticleVersion(
        article_id=article.article_id,
        tenant_id=article.tenant_id,
        version_number=article.current_version,
        title=article.title,
        body=body,
        approved_by=approved_by,
    )
    db.add(version)
    return version


async def get_feedback_counts(
    db: AsyncSession, article_id: UUID
) -> tuple[int, int]:
    helpful_result = await db.execute(
        select(func.count(ArticleFeedback.feedback_id)).where(
            ArticleFeedback.article_id == article_id,
            ArticleFeedback.helpful.is_(True),
        )
    )
    not_helpful_result = await db.execute(
        select(func.count(ArticleFeedback.feedback_id)).where(
            ArticleFeedback.article_id == article_id,
            ArticleFeedback.helpful.is_(False),
        )
    )
    return (
        int(helpful_result.scalar_one() or 0),
        int(not_helpful_result.scalar_one() or 0),
    )
