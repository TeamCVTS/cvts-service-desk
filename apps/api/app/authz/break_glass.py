"""Break-glass: audited, temporary, reason-bound platform-administrator access to ONE tenant.

PURE (no framework). Persistence/HTTP live in services/break_glass.py and routers/platform.py.

Design
------
* A platform_admin has NO standing access to tenant data. To look inside a tenant they must
  open a session: target tenant + written reason + bounded duration + access level.
* The session is checked against the database on EVERY request (expiry, revocation, the
  admin's own account and platform_admin membership). It expires automatically: no cron
  is needed because validity is `now < expires_at AND ended_at IS NULL`.
* While a session is active the admin acts with a fixed, deliberately small permission set
  (never user/role/config administration), and every request is recorded.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from app.authz.principal import AuthzDenied, IdentityFacts, Principal
from app.authz.roles import P

MIN_REASON_CHARS = 15
MIN_MINUTES = 5
DEFAULT_MINUTES = 30
DEFAULT_MAX_MINUTES = 120
HARD_MAX_MINUTES = 480  # also enforced by a database CHECK
ACCESS_LEVELS = ("read", "write")

READ_PERMISSIONS: frozenset[str] = frozenset({
    P.CUSTOMERS_READ,
    P.TICKETS_READ_ALL,
    P.TICKETS_INTERNAL_READ,
    P.ATTACHMENTS_READ_INTERNAL,
    P.AUDIT_READ,
})
WRITE_PERMISSIONS: frozenset[str] = READ_PERMISSIONS | frozenset({
    P.TICKETS_UPDATE,
    P.TICKETS_RESOLVE,
    P.TICKETS_ASSIGN_OTHERS,
    P.TICKETS_TRANSFER,
    P.TICKETS_REPLY_PUBLIC,
    P.TICKETS_INTERNAL_WRITE,
    P.TICKETS_REOPEN,
    P.TICKETS_REOPEN_OVERRIDE,
})
# Never available through break-glass, whatever the level.
NEVER: frozenset[str] = frozenset({
    P.TENANT_USERS_MANAGE, P.TENANT_CONFIG_MANAGE, P.TENANT_GROUPS_MANAGE,
    P.TENANT_CUSTOMERS_MANAGE, P.PLATFORM_TENANTS_MANAGE, P.PLATFORM_BREAK_GLASS, P.APPROVALS_DECIDE,
})
assert not (WRITE_PERMISSIONS & NEVER)


class BreakGlassError(Exception):
    def __init__(self, status_code: int, detail: str):
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


@dataclass(frozen=True)
class SessionFacts:
    session_id: UUID
    admin_user_id: UUID
    tenant_id: UUID
    access_level: str
    started_at: datetime
    expires_at: datetime
    ended_at: datetime | None


def validate_request(reason: str | None, minutes: int | None, access_level: str | None, *, max_minutes: int = DEFAULT_MAX_MINUTES) -> tuple[str, int, str]:
    """Return (clean_reason, minutes, access_level) or raise BreakGlassError(422)."""
    clean = (reason or "").strip()
    if len(clean) < MIN_REASON_CHARS:
        raise BreakGlassError(422, f"A written reason of at least {MIN_REASON_CHARS} characters is required")
    cap = min(max_minutes, HARD_MAX_MINUTES)
    m = DEFAULT_MINUTES if minutes is None else minutes
    if not (MIN_MINUTES <= m <= cap):
        raise BreakGlassError(422, f"Duration must be between {MIN_MINUTES} and {cap} minutes")
    level = access_level or "read"
    if level not in ACCESS_LEVELS:
        raise BreakGlassError(422, "access_level must be 'read' or 'write'")
    return clean, m, level


def session_is_active(s: SessionFacts | None, now: datetime) -> bool:
    return s is not None and s.ended_at is None and now < s.expires_at


def break_glass_principal(
    facts: IdentityFacts, session: SessionFacts | None, now: datetime, *, tenant_active: bool
) -> Principal:
    """Principal for a request made under a break-glass session, or AuthzDenied.

    Every failure returns the same message so a caller learns nothing about other
    admins' sessions or about tenants."""
    deny = AuthzDenied(403, "Break-glass session is not active")
    if not (facts.user_exists and facts.user_active):
        raise deny
    if not any(m.is_active and m.role == "platform_admin" for m in facts.memberships):
        raise deny  # demoted/revoked platform admins lose break-glass immediately
    if session is None or session.admin_user_id != facts.user_id:
        raise deny  # someone else's session is indistinguishable from a missing one
    if not session_is_active(session, now) or not tenant_active:
        raise deny
    perms = WRITE_PERMISSIONS if session.access_level == "write" else READ_PERMISSIONS
    return Principal(
        user_id=facts.user_id,
        tenant_id=session.tenant_id,
        email=facts.email,
        roles=frozenset({"platform_admin"}),
        permissions=perms,
        group_ids=frozenset(),
        managed_customer_ids=frozenset(),
        contact_id=None,
        contact_customer_id=None,
        break_glass_session_id=session.session_id,
    )
