"""Role model.

Three areas, enforced on the server (not just by hiding screens):

  admin     tenant_admin, platform_admin   - users, customers, groups, catalogue, SLA, audit
  agent     agent, group_lead              - work tickets and service requests
  customer  requester, customer_manager    - portal: own tickets/requests only

A user holding roles from several areas gets the highest area
(admin > agent > customer). Roles themselves live in tenant_membership.
"""

from fastapi import Depends, HTTPException, status

from app.auth import CurrentUser, require_tenant

ADMIN_ROLES = frozenset({"tenant_admin", "platform_admin"})
AGENT_ROLES = frozenset({"agent", "group_lead"})
STAFF_ROLES = ADMIN_ROLES | AGENT_ROLES
CUSTOMER_ROLES = frozenset({"requester", "customer_manager"})
APPROVER_ROLES = frozenset({"tenant_admin", "platform_admin", "group_lead"})

# Roles an admin may hand out from the Users screen.
ASSIGNABLE_ROLES = frozenset(
    {"tenant_admin", "agent", "group_lead", "requester", "customer_manager"}
)

# Kept for backwards compatibility with earlier routers.
WRITE_ROLES = ADMIN_ROLES


def area_for(roles) -> str | None:
    r = set(roles)
    if r & ADMIN_ROLES:
        return "admin"
    if r & AGENT_ROLES:
        return "agent"
    if r & CUSTOMER_ROLES:
        return "customer"
    return None


def require_role(*allowed: str):
    async def _dep(user: CurrentUser = Depends(require_tenant)) -> CurrentUser:
        if not set(allowed).intersection(user.roles):
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                f"Requires one of roles: {sorted(allowed)}",
            )
        return user

    return _dep


async def require_admin(user: CurrentUser = Depends(require_tenant)) -> CurrentUser:
    if not user.is_admin:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Administrator access required")
    return user


async def require_staff(user: CurrentUser = Depends(require_tenant)) -> CurrentUser:
    if not user.is_staff:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Staff access required")
    return user
