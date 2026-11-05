"""Record-level access rules. Pure: one definition drives both the in-memory
predicates (used for single-record checks and tests) and the SQL scope filter
(used for list queries), so they cannot drift apart."""
from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from app.authz.principal import Principal
from app.authz.roles import P


@dataclass(frozen=True)
class TicketFacts:
    tenant_id: UUID
    customer_id: UUID | None
    requester_contact_id: UUID | None
    group_id: UUID | None
    assignee_user_id: UUID | None = None


@dataclass(frozen=True)
class TicketScope:
    """Which tickets (within the principal's tenant) a principal may read."""

    tenant_id: UUID
    all_in_tenant: bool = False
    group_ids: frozenset[UUID] = frozenset()
    customer_ids: frozenset[UUID] = frozenset()
    contact_id: UUID | None = None

    @property
    def is_empty(self) -> bool:
        return not (self.all_in_tenant or self.group_ids or self.customer_ids or self.contact_id)


def ticket_scope(p: Principal) -> TicketScope:
    return TicketScope(
        tenant_id=p.tenant_id,
        all_in_tenant=p.has(P.TICKETS_READ_ALL),
        group_ids=p.group_ids if p.has(P.TICKETS_READ_GROUP) else frozenset(),
        customer_ids=p.managed_customer_ids if p.has(P.TICKETS_READ_CUSTOMER) else frozenset(),
        contact_id=p.contact_id if p.has(P.TICKETS_READ_OWN) else None,
    )


def scope_allows(scope: TicketScope, t: TicketFacts) -> bool:
    if t.tenant_id != scope.tenant_id:
        return False  # cross-tenant: always denied, even for known ids
    if scope.all_in_tenant:
        return True
    if t.group_id is not None and t.group_id in scope.group_ids:
        return True
    if t.customer_id is not None and t.customer_id in scope.customer_ids:
        return True
    if scope.contact_id is not None and t.requester_contact_id == scope.contact_id:
        return True
    return False


def can_read_ticket(p: Principal, t: TicketFacts) -> bool:
    return scope_allows(ticket_scope(p), t)


def can_read_internal(p: Principal, t: TicketFacts) -> bool:
    return can_read_ticket(p, t) and p.has(P.TICKETS_INTERNAL_READ)


def can_write_internal(p: Principal, t: TicketFacts) -> bool:
    return can_read_ticket(p, t) and p.has(P.TICKETS_INTERNAL_WRITE)


def can_reply_public(p: Principal, t: TicketFacts) -> bool:
    return can_read_ticket(p, t) and p.has(P.TICKETS_REPLY_PUBLIC)


def can_update_ticket(p: Principal, t: TicketFacts) -> bool:
    return can_read_ticket(p, t) and p.has(P.TICKETS_UPDATE)


def can_assign(p: Principal, t: TicketFacts, assignee_user_id: UUID | None) -> bool:
    """Assign/unassign. Group-scoped: assigning to someone else needs assign_others."""
    if not can_read_ticket(p, t):
        return False
    if p.has(P.TICKETS_ASSIGN_OTHERS):
        return True
    if p.has(P.TICKETS_ASSIGN_SELF):
        # may claim for self, or release a ticket currently assigned to self
        return assignee_user_id == p.user_id or (
            assignee_user_id is None and t.assignee_user_id == p.user_id
        )
    return False


def can_transfer(p: Principal, t: TicketFacts) -> bool:
    return can_read_ticket(p, t) and p.has(P.TICKETS_TRANSFER)


def can_download_attachment(p: Principal, t: TicketFacts, attachment_is_internal: bool) -> bool:
    if not can_read_ticket(p, t):
        return False
    return (not attachment_is_internal) or p.has(P.ATTACHMENTS_READ_INTERNAL)


def visible_activity_kinds(p: Principal, t: TicketFacts) -> frozenset[str]:
    """Timeline kinds the principal may see on this ticket (empty = none)."""
    if not can_read_ticket(p, t):
        return frozenset()
    return frozenset({"system", "public", "internal"} if p.has(P.TICKETS_INTERNAL_READ) else {"system", "public"})
