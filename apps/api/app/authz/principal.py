"""Identity facts -> Principal. Pure: all database lookups happen in the caller.

Every authenticated request rebuilds the Principal from the database, so revoking
a user, membership, role, group membership or manager association takes effect on
the very next request regardless of JWT expiry.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from uuid import UUID

from app.authz.roles import (
    CLIENT_ROLES,
    GRANTABLE_PERMISSIONS,
    LEGACY_ROLE_PERMISSIONS,
    LEGACY_ROLES,
    STAFF_ROLES,
    SUPPORTED_ROLES,
    permissions_for_roles,
)


class AuthzDenied(Exception):
    def __init__(self, status_code: int, detail: str):
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


@dataclass(frozen=True)
class MembershipFact:
    tenant_id: UUID
    role: str
    is_active: bool


@dataclass(frozen=True)
class IdentityFacts:
    """Everything the loader read from the database for one request."""

    user_id: UUID
    email: str | None
    user_exists: bool
    user_active: bool
    memberships: tuple[MembershipFact, ...]  # ALL memberships of this user
    tenant_status: dict[UUID, str] = field(default_factory=dict)
    # Facts below are only meaningful for the resolved tenant; the loader may
    # pass them for every tenant and the builder filters.
    active_group_ids: dict[UUID, frozenset[UUID]] = field(default_factory=dict)
    managed_customer_ids: dict[UUID, frozenset[UUID]] = field(default_factory=dict)
    explicit_grants: dict[UUID, frozenset[str]] = field(default_factory=dict)
    contact: dict[UUID, tuple[UUID, UUID]] = field(default_factory=dict)  # tenant -> (contact_id, customer_id)


@dataclass(frozen=True)
class Principal:
    user_id: UUID
    tenant_id: UUID
    email: str | None
    roles: frozenset[str]
    permissions: frozenset[str]
    group_ids: frozenset[UUID]
    managed_customer_ids: frozenset[UUID]
    contact_id: UUID | None
    contact_customer_id: UUID | None
    break_glass_session_id: UUID | None = None  # set only for an active, audited break-glass session

    def has(self, permission: str) -> bool:
        return permission in self.permissions

    @property
    def is_staff(self) -> bool:
        return bool(self.roles & STAFF_ROLES)


def build_principal(
    facts: IdentityFacts,
    *,
    tenant_hint: UUID | None = None,
    requested_role: str | None = None,
) -> Principal:
    """Resolve and verify a principal. Raises AuthzDenied on any failed check.

    tenant_hint and requested_role come from the client (header / JWT claim) and are
    treated as REQUESTS that must be confirmed by database facts, never as authority.
    """
    if not facts.user_exists:
        raise AuthzDenied(403, "Unknown user")
    if not facts.user_active:
        raise AuthzDenied(403, "User is deactivated")

    active = [m for m in facts.memberships if m.is_active]
    if not active:
        raise AuthzDenied(403, "No active tenant membership")

    tenants = {m.tenant_id for m in active}
    if tenant_hint is not None:
        if tenant_hint not in tenants:
            # Same answer whether the tenant exists or not (no tenant enumeration).
            raise AuthzDenied(403, "No active membership in the requested tenant")
        tenant_id = tenant_hint
    elif len(tenants) == 1:
        tenant_id = next(iter(tenants))
    else:
        raise AuthzDenied(400, "Multiple tenants: specify X-Tenant-ID")

    if facts.tenant_status.get(tenant_id, "inactive") != "active":
        raise AuthzDenied(403, "Tenant is not active")

    db_roles = {m.role for m in active if m.tenant_id == tenant_id}
    supported = db_roles & SUPPORTED_ROLES
    legacy = db_roles & LEGACY_ROLES
    if not supported and not legacy:
        raise AuthzDenied(403, "No supported role assigned")

    if requested_role is not None:
        if requested_role not in (supported | legacy):
            raise AuthzDenied(403, "Requested role is not assigned to this user")
        supported, legacy = supported & {requested_role}, legacy & {requested_role}
    roles = frozenset(supported | legacy)

    perms = set(permissions_for_roles(supported))
    grants = facts.explicit_grants.get(tenant_id, frozenset())
    # General grants add only whitelisted permissions, and only for users holding a real role.
    if supported & (STAFF_ROLES | CLIENT_ROLES):
        perms |= {g for g in grants if g in GRANTABLE_PERMISSIONS}
    # Legacy roles grant NOTHING by themselves; each maps to one permission that must have
    # been explicitly granted by an administrator.
    for role in legacy:
        mapped = LEGACY_ROLE_PERMISSIONS[role]
        if mapped in grants:
            perms.add(mapped)
    if not perms:
        # e.g. a legacy role nobody has assigned permissions to: no access at all
        raise AuthzDenied(403, "No permissions assigned")

    groups = (
        facts.active_group_ids.get(tenant_id, frozenset()) if supported & STAFF_ROLES else frozenset()
    )
    customers = (
        facts.managed_customer_ids.get(tenant_id, frozenset())
        if "customer_manager" in supported
        else frozenset()
    )
    contact_id = customer_id = None
    if supported & CLIENT_ROLES and tenant_id in facts.contact:
        contact_id, customer_id = facts.contact[tenant_id]

    return Principal(
        user_id=facts.user_id,
        tenant_id=tenant_id,
        email=facts.email,
        roles=roles,
        permissions=frozenset(perms),
        group_ids=frozenset(groups),
        managed_customer_ids=frozenset(customers),
        contact_id=contact_id,
        contact_customer_id=customer_id,
    )
