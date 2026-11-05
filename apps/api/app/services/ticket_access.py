"""SQL side of the access rules in app.authz.access (same TicketScope drives both)."""
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import and_, false, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.authz.access import TicketFacts, TicketScope, ticket_scope
from app.authz.principal import Principal
from app.models import Ticket


def scope_clause(scope: TicketScope):
    if scope.is_empty:
        return false()
    tenant = Ticket.tenant_id == scope.tenant_id
    if scope.all_in_tenant:
        return tenant
    ors = []
    if scope.group_ids:
        ors.append(Ticket.group_id.in_(scope.group_ids))
    if scope.customer_ids:
        ors.append(Ticket.customer_id.in_(scope.customer_ids))
    if scope.contact_id is not None:
        ors.append(Ticket.requester_contact_id == scope.contact_id)
    return and_(tenant, or_(*ors))


def facts_of(t: Ticket) -> TicketFacts:
    return TicketFacts(
        tenant_id=t.tenant_id,
        customer_id=t.customer_id,
        requester_contact_id=t.requester_contact_id,
        group_id=t.group_id,
        assignee_user_id=t.assignee_user_id,
    )


async def fetch_ticket(
    db: AsyncSession, p: Principal, ticket_id: UUID, *, for_update: bool = False
) -> Ticket:
    """Load a ticket ONLY if inside the principal's scope.

    Missing, other-tenant and out-of-scope tickets are indistinguishable (404), so
    knowing an id reveals nothing."""
    stmt = select(Ticket).where(Ticket.ticket_id == ticket_id, scope_clause(ticket_scope(p)))
    if for_update:
        stmt = stmt.with_for_update()
    t = (await db.execute(stmt)).scalar_one_or_none()
    if t is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Ticket not found")
    return t
