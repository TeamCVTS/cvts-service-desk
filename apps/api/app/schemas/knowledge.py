from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, Field


class ArticleCreate(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    summary: str | None = None
    body: str = Field(min_length=1)
    category: str | None = None
    service_id: UUID | None = None
    audience: str = Field(default="everyone", pattern="^(everyone|internal|customer_specific)$")
    customer_id: UUID | None = None
    review_due: date | None = None


class ArticleUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=300)
    summary: str | None = None
    body: str | None = None
    category: str | None = None
    service_id: UUID | None = None
    audience: str | None = Field(default=None, pattern="^(everyone|internal|customer_specific)$")
    customer_id: UUID | None = None
    review_due: date | None = None


class ArticleOut(BaseModel):
    article_id: UUID
    title: str
    summary: str | None
    category: str | None
    service_id: UUID | None
    audience: str
    customer_id: UUID | None
    status: str
    review_due: date | None
    current_version: int
    published_at: datetime | None
    retired_at: datetime | None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class ArticleDetailOut(ArticleOut):
    body: str | None = None  # from current version
    versions: list["ArticleVersionOut"] = []
    feedback_helpful: int = 0
    feedback_not_helpful: int = 0


class ArticleVersionOut(BaseModel):
    version_id: UUID
    version_number: int
    title: str
    body: str
    approved_by: UUID | None
    published_at: datetime

    class Config:
        from_attributes = True


class ArticleFeedbackCreate(BaseModel):
    helpful: bool
    comment: str | None = None


class ArticleFeedbackOut(BaseModel):
    feedback_id: UUID
    article_id: UUID
    user_id: UUID
    helpful: bool
    comment: str | None
    created_at: datetime

    class Config:
        from_attributes = True


ArticleDetailOut.model_rebuild()