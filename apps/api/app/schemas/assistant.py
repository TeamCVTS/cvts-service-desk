"""Response models for AI ticket-assist suggestions."""

from uuid import UUID

from pydantic import BaseModel, Field


class KBArticleRef(BaseModel):
    article_id: UUID
    title: str


class SimilarTicketRef(BaseModel):
    ticket_id: UUID
    reference: str
    title: str
    resolution_summary: str | None = None


class TicketSuggestion(BaseModel):
    """Structured troubleshooting suggestion returned to the agent.

    Read-only: this model is never persisted back to the ticket. The
    endpoint only audits that a suggestion was requested.
    """

    summary: str = Field(..., max_length=1000)
    likely_cause: str | None = Field(default=None, max_length=1000)
    steps: list[str] = Field(default_factory=list, max_length=20)
    kb_articles: list[KBArticleRef] = Field(default_factory=list)
    similar_tickets: list[SimilarTicketRef] = Field(default_factory=list)
    draft_reply: str | None = Field(default=None, max_length=4000)
    provider: str
    model: str | None = None