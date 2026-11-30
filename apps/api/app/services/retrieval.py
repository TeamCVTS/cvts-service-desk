"""Context gathering for AI ticket-assist suggestions.

Everything here is tenant-scoped and reuses the same visibility rules as the
knowledge router. Retrieval never mutates state; the suggest endpoint only
reads. If a ticket has no related knowledge or resolved history, the
returned lists are simply empty — the LLM still gets the ticket itself.
"""

from __future__ import annotations

import logging
import re
from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import CurrentUser
from app.models.knowledge import ArticleVersion, KnowledgeArticle
from app.models.ticket import Ticket, TicketActivity

logger = logging.getLogger(__name__)

# Cap what we feed the LLM so prompts stay bounded and cheap.
_MAX_KB = 5
_MAX_SIMILAR = 5
_MAX_ACTIVITIES = 10
_MAX_BODY_CHARS = 1500  # per KB article / resolution summary

_STOPWORDS = {
    "the", "a", "an", "and", "or", "but", "of", "to", "in", "on", "for", "with",
    "is", "are", "was", "were", "be", "been", "being", "it", "this", "that",
    "these", "those", "at", "by", "from", "as", "we", "you", "i", "my", "our",
    "can", "cannot", "cant", "wont", "not", "no", "yes", "please", "help",
}


def _keywords(text: str | None) -> list[str]:
    """Very small keyword extractor for FTS-style matching.

    Postgres FTS would be better (`to_tsvector`), but using ilike keeps the
    query portable and avoids adding an index migration for this first pass.
    Swap to tsvector once volume warrants it.
    """
    if not text:
        return []
    words = re.findall(r"[a-zA-Z0-9_-]+", text.lower())
    seen: list[str] = []
    for w in words:
        if len(w) < 3 or w in _STOPWORDS:
            continue
        if w not in seen:
            seen.append(w)
        if len(seen) >= 8:
            break
    return seen


def _trim(text: str | None, limit: int = _MAX_BODY_CHARS) -> str | None:
    if not text:
        return None
    text = text.strip()
    return text if len(text) <= limit else text[: limit - 1] + "…"


async def _current_article_body(db: AsyncSession, article_id: UUID) -> str | None:
    """Fetch the latest version's body, matching the knowledge router's approach."""
    row = (
        await db.execute(
            select(ArticleVersion.body)
            .where(ArticleVersion.article_id == article_id)
            .order_by(ArticleVersion.version_number.desc())
            .limit(1)
        )
    ).first()
    return row[0] if row else None


async def find_kb_articles(
    db: AsyncSession,
    tenant_id: UUID,
    ticket: Ticket,
    limit: int = _MAX_KB,
) -> list[dict]:
    """Published knowledge relevant to this ticket, respecting audience rules.

    The caller is staff (require_staff), so:
      - 'everyone'         → include
      - 'internal'         → include (agents see internal articles)
      - 'customer_specific'→ include only if it belongs to the ticket's customer
      - non-published      → exclude (drafts/in_review/retired are not suggestions)
    """
    keywords = _keywords(f"{ticket.title} {ticket.description or ''}")
    stmt = select(KnowledgeArticle).where(
        KnowledgeArticle.tenant_id == tenant_id,
        KnowledgeArticle.status == "published",
        KnowledgeArticle.audience.in_(["everyone", "internal"]),
    )

    if ticket.customer_id:
        stmt = stmt.where(
            or_(
                KnowledgeArticle.audience != "customer_specific",
                (
                    (KnowledgeArticle.audience == "customer_specific")
                    & (KnowledgeArticle.customer_id == ticket.customer_id)
                ),
            )
        )
    else:
        stmt = stmt.where(KnowledgeArticle.audience != "customer_specific")

    if keywords:
        like_clauses = []
        for kw in keywords:
            pat = f"%{kw}%"
            like_clauses.append(KnowledgeArticle.title.ilike(pat))
            like_clauses.append(KnowledgeArticle.summary.ilike(pat))
        stmt = stmt.where(or_(*like_clauses))

    stmt = stmt.order_by(KnowledgeArticle.updated_at.desc()).limit(limit)
    rows = (await db.execute(stmt)).scalars().all()

    results: list[dict] = []
    for art in rows:
        body = await _current_article_body(db, art.article_id)
        results.append(
            {
                "article_id": art.article_id,
                "title": art.title,
                "summary": art.summary,
                "body": _trim(body),
                "audience": art.audience,
            }
        )
    return results


async def find_similar_tickets(
    db: AsyncSession,
    tenant_id: UUID,
    ticket: Ticket,
    limit: int = _MAX_SIMILAR,
) -> list[dict]:
    """Resolved tickets in this tenant that look similar — same group first.

    Used as a historical-pattern signal for the LLM: "how did we fix things
    like this before?" Never returns the current ticket.
    """
    keywords = _keywords(ticket.title)
    stmt = select(Ticket).where(
        Ticket.tenant_id == tenant_id,
        Ticket.status == "resolved",
        Ticket.ticket_id != ticket.ticket_id,
    )

    if ticket.group_id:
        # Prefer same-group tickets, but don't exclude others.
        stmt = stmt.order_by(Ticket.group_id == ticket.group_id)
    if keywords:
        like_clauses = []
        for kw in keywords:
            pat = f"%{kw}%"
            like_clauses.append(Ticket.title.ilike(pat))
            like_clauses.append(Ticket.description.ilike(pat))
        stmt = stmt.where(or_(*like_clauses))

    stmt = stmt.order_by(Ticket.resolved_at.desc().nullslast()).limit(limit)
    rows = (await db.execute(stmt)).scalars().all()

    return [
        {
            "ticket_id": t.ticket_id,
            "reference": t.reference,
            "title": t.title,
            "resolution_summary": _trim(t.resolution_summary),
            "resolved_at": t.resolved_at.isoformat() if t.resolved_at else None,
        }
        for t in rows
    ]


async def find_recent_activities(
    db: AsyncSession,
    tenant_id: UUID,
    ticket_id: UUID,
    limit: int = _MAX_ACTIVITIES,
) -> list[dict]:
    """Recent activity on the ticket. Staff caller → internal notes included.

    This is what's *already been tried*; feeding it to the LLM avoids
    suggesting steps the agent just performed.
    """
    stmt = (
        select(TicketActivity)
        .where(
            TicketActivity.tenant_id == tenant_id,
            TicketActivity.ticket_id == ticket_id,
        )
        .order_by(TicketActivity.created_at.desc())
        .limit(limit)
    )
    rows = (await db.execute(stmt)).scalars().all()
    # Return oldest-first for readability in the prompt.
    rows = list(reversed(rows))
    return [
        {
            "kind": a.kind,
            "author_name": a.author_name,
            "body": _trim(a.body, 500),
            "created_at": a.created_at.isoformat() if a.created_at else None,
        }
        for a in rows
    ]


async def gather_ticket_context(
    db: AsyncSession,
    ticket: Ticket,
    user: CurrentUser,
) -> dict:
    """Assemble everything the assistant needs for one ticket.

    NOTE: `user` is passed for future per-user filtering (e.g. group-scoped
    assistants) but is not used to widen or narrow results today — the ticket
    has already been vetted by `_get_ticket_for_user` in the route.
    """
    kb, similar, activities = (
        await find_kb_articles(db, ticket.tenant_id, ticket),
        await find_similar_tickets(db, ticket.tenant_id, ticket),
        await find_recent_activities(db, ticket.tenant_id, ticket.ticket_id),
    )
    return {
        "ticket": {
            "ticket_id": str(ticket.ticket_id),
            "reference": ticket.reference,
            "title": ticket.title,
            "description": _trim(ticket.description, 2000),
            "type": ticket.type,
            "status": ticket.status,
            "priority": ticket.priority,
            "impact": ticket.impact,
            "urgency": ticket.urgency,
            "requester_name": ticket.requester_name,
            "group_id": str(ticket.group_id) if ticket.group_id else None,
            "customer_id": str(ticket.customer_id) if ticket.customer_id else None,
        },
        "activities": activities,
        "kb_articles": kb,
        "similar_tickets": similar,
        "agent": {
            "user_id": str(user.user_id),
            "display_name": user.display_name,
        },
    }