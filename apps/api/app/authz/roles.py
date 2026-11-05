"""Role and permission registry. Pure Python (no framework imports).

Deny-by-default: a role not listed in ROLE_PERMISSIONS grants NOTHING, and the
database may contain legacy role values (process_owner, knowledge_author,
knowledge_approver) that are intentionally unsupported until explicit
permissions are defined for them.
"""
from __future__ import annotations

from enum import Enum


class Role(str, Enum):
    PLATFORM_ADMIN = "platform_admin"
    TENANT_ADMIN = "tenant_admin"
    GROUP_LEAD = "group_lead"
    AGENT = "agent"
    REQUESTER = "requester"
    CUSTOMER_MANAGER = "customer_manager"


SUPPORTED_ROLES: frozenset[str] = frozenset(r.value for r in Role)

# Legacy role values still allowed by the database CHECK constraint. They carry NO base
# permissions: they only map to specific permissions that an authorised administrator
# explicitly grants (see LEGACY_ROLE_PERMISSIONS). Until then they grant no access.
LEGACY_ROLES: frozenset[str] = frozenset({"process_owner", "knowledge_author", "knowledge_approver"})
STAFF_ROLES: frozenset[str] = frozenset({"agent", "group_lead", "tenant_admin"})
CLIENT_ROLES: frozenset[str] = frozenset({"requester", "customer_manager"})


class P:
    """Permission names."""

    # platform (tenant provisioning + audited break-glass; NO standing access to tenant data)
    PLATFORM_TENANTS_MANAGE = "platform.tenants.manage"
    PLATFORM_BREAK_GLASS = "platform.break_glass"
    # tenant administration
    TENANT_USERS_MANAGE = "tenant.users.manage"
    TENANT_GROUPS_MANAGE = "tenant.groups.manage"
    TENANT_CUSTOMERS_MANAGE = "tenant.customers.manage"
    TENANT_CONFIG_MANAGE = "tenant.config.manage"  # SLA, calendars, settings
    AUDIT_READ = "audit.read"
    # customers
    CUSTOMERS_READ = "customers.read"
    # tickets: scope
    TICKETS_READ_OWN = "tickets.read_own"
    TICKETS_READ_CUSTOMER = "tickets.read_customer"
    TICKETS_READ_GROUP = "tickets.read_group"
    TICKETS_READ_ALL = "tickets.read_all"
    # tickets: actions
    TICKETS_CREATE_OWN = "tickets.create_own"
    TICKETS_CREATE_FOR_CUSTOMER = "tickets.create_for_customer"
    TICKETS_REPLY_PUBLIC = "tickets.reply_public"
    TICKETS_INTERNAL_READ = "tickets.internal_notes.read"
    TICKETS_INTERNAL_WRITE = "tickets.internal_notes.write"
    TICKETS_UPDATE = "tickets.update"  # status/priority by staff
    TICKETS_RESOLVE = "tickets.resolve"
    TICKETS_ASSIGN_SELF = "tickets.assign_self"
    TICKETS_ASSIGN_OTHERS = "tickets.assign_others"
    TICKETS_TRANSFER = "tickets.transfer"
    TICKETS_CONFIRM_RESOLUTION = "tickets.confirm_resolution"
    TICKETS_REOPEN = "tickets.reopen"
    TICKETS_REOPEN_OVERRIDE = "tickets.reopen_override"  # ignore the reopen window
    ATTACHMENTS_READ_INTERNAL = "attachments.read_internal"
    # approvals / knowledge (used by later phases)
    APPROVALS_DECIDE = "approvals.decide"
    KB_READ_INTERNAL = "kb.read_internal"
    KB_MANAGE = "kb.manage"
    # legacy-role mapped permissions (effective only with the matching legacy role AND an explicit grant)
    CATALOGUE_MANAGE_OWNED = "catalogue.manage_owned"
    KB_AUTHOR = "kb.author"
    KB_APPROVE = "kb.approve"


ALL_PERMISSIONS: frozenset[str] = frozenset(
    v for k, v in vars(P).items() if not k.startswith("_") and isinstance(v, str)
)

_CLIENT_COMMON = {
    P.TICKETS_REPLY_PUBLIC,
    P.TICKETS_CONFIRM_RESOLUTION,
    P.TICKETS_REOPEN,
}

_AGENT = {
    P.CUSTOMERS_READ,
    P.TICKETS_READ_GROUP,
    P.TICKETS_CREATE_FOR_CUSTOMER,
    P.TICKETS_REPLY_PUBLIC,
    P.TICKETS_INTERNAL_READ,
    P.TICKETS_INTERNAL_WRITE,
    P.TICKETS_UPDATE,
    P.TICKETS_RESOLVE,
    P.TICKETS_ASSIGN_SELF,
    P.TICKETS_TRANSFER,
    P.TICKETS_REOPEN,
    P.ATTACHMENTS_READ_INTERNAL,
    P.KB_READ_INTERNAL,
}

ROLE_PERMISSIONS: dict[str, frozenset[str]] = {
    Role.PLATFORM_ADMIN.value: frozenset({P.PLATFORM_TENANTS_MANAGE, P.PLATFORM_BREAK_GLASS}),
    Role.TENANT_ADMIN.value: frozenset(
        _AGENT
        | {
            P.TICKETS_READ_ALL,
            P.TICKETS_ASSIGN_OTHERS,
            P.TICKETS_REOPEN_OVERRIDE,
            P.TENANT_USERS_MANAGE,
            P.TENANT_GROUPS_MANAGE,
            P.TENANT_CUSTOMERS_MANAGE,
            P.TENANT_CONFIG_MANAGE,
            P.AUDIT_READ,
            P.APPROVALS_DECIDE,
            P.KB_MANAGE,
        }
    ),
    Role.GROUP_LEAD.value: frozenset(
        _AGENT | {P.TICKETS_ASSIGN_OTHERS, P.TICKETS_REOPEN_OVERRIDE}
    ),
    Role.AGENT.value: frozenset(_AGENT),
    Role.REQUESTER.value: frozenset(
        _CLIENT_COMMON | {P.TICKETS_READ_OWN, P.TICKETS_CREATE_OWN}
    ),
    Role.CUSTOMER_MANAGER.value: frozenset(
        _CLIENT_COMMON
        | {P.TICKETS_READ_CUSTOMER, P.TICKETS_READ_OWN, P.TICKETS_CREATE_OWN, P.APPROVALS_DECIDE}
    ),
}


def permissions_for_roles(roles) -> frozenset[str]:
    """Union of permissions for SUPPORTED roles; unknown roles contribute nothing."""
    out: set[str] = set()
    for r in roles:
        out |= ROLE_PERMISSIONS.get(r, frozenset())
    return frozenset(out)


# Permissions that may be granted individually through permission_grant to users holding a
# supported role.
GRANTABLE_PERMISSIONS: frozenset[str] = frozenset(
    {P.TICKETS_READ_ALL, P.APPROVALS_DECIDE, P.TICKETS_ASSIGN_OTHERS, P.KB_MANAGE, P.AUDIT_READ}
)

# Legacy role -> the single permission it maps to. Effective ONLY when the user holds the
# legacy role AND an administrator has explicitly granted that permission.
LEGACY_ROLE_PERMISSIONS: dict[str, str] = {
    "process_owner": P.CATALOGUE_MANAGE_OWNED,
    "knowledge_author": P.KB_AUTHOR,
    "knowledge_approver": P.KB_APPROVE,
}
LEGACY_GRANTABLE: frozenset[str] = frozenset(LEGACY_ROLE_PERMISSIONS.values())
