from dataclasses import dataclass
from typing import Any
from uuid import UUID

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import PyJWKClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db import get_db
from app.models.profile import UserProfile
from app.models.tenant import TenantMembership

_bearer = HTTPBearer(auto_error=False)
_settings = get_settings()

# Supabase signs with ES256 (asymmetric) on newer projects and HS256 on older ones.
_jwks_client = PyJWKClient(f"{_settings.SUPABASE_URL}/auth/v1/.well-known/jwks.json")

_ADMIN = frozenset({"tenant_admin", "platform_admin"})
_AGENT = frozenset({"agent", "group_lead"})
_CUSTOMER = frozenset({"requester", "customer_manager"})


@dataclass(frozen=True)
class CurrentUser:
    user_id: UUID
    tenant_id: UUID | None
    email: str | None
    roles: tuple[str, ...]
    full_name: str | None = None
    raw_claims: dict[str, Any] | None = None

    @property
    def is_admin(self) -> bool:
        return bool(_ADMIN.intersection(self.roles))

    @property
    def is_agent(self) -> bool:
        return bool(_AGENT.intersection(self.roles))

    @property
    def is_staff(self) -> bool:
        return self.is_admin or self.is_agent

    @property
    def is_customer(self) -> bool:
        """Customer-side user with no staff role."""
        return not self.is_staff and bool(_CUSTOMER.intersection(self.roles))

    @property
    def display_name(self) -> str:
        return self.full_name or self.email or str(self.user_id)


def _decode_token(token: str) -> dict[str, Any]:
    try:
        header = jwt.get_unverified_header(token)
        alg = header.get("alg", "HS256")
        if alg == "ES256":
            signing_key = _jwks_client.get_signing_key_from_jwt(token)
            return jwt.decode(
                token, signing_key.key, algorithms=["ES256"], audience="authenticated"
            )
        return jwt.decode(
            token,
            _settings.SUPABASE_JWT_SECRET,
            algorithms=["HS256"],
            audience="authenticated",
        )
    except jwt.ExpiredSignatureError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Token expired")
    except jwt.PyJWTError as e:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, f"Invalid token: {e}")


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: AsyncSession = Depends(get_db),
) -> CurrentUser:
    """Verify the Supabase JWT, then load tenant + roles from the database.

    tenant_membership is the single source of truth for access, so an admin
    changing someone's roles (or deactivating them) takes effect immediately
    instead of waiting for the token to be reissued.
    """
    if credentials is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Missing bearer token")
    claims = _decode_token(credentials.credentials)

    try:
        user_id = UUID(claims["sub"])
    except (KeyError, ValueError):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid subject")

    rows = (
        (
            await db.execute(
                select(TenantMembership)
                .where(
                    TenantMembership.user_id == user_id,
                    TenantMembership.is_active.is_(True),
                )
                .order_by(TenantMembership.created_at)
            )
        )
        .scalars()
        .all()
    )
    if not rows:
        return CurrentUser(
            user_id=user_id,
            tenant_id=None,
            email=claims.get("email"),
            roles=(),
            raw_claims=claims,
        )

    tenant_id = rows[0].tenant_id
    roles = tuple(sorted({r.role for r in rows if r.tenant_id == tenant_id}))
    profile = (
        await db.execute(select(UserProfile).where(UserProfile.user_id == user_id))
    ).scalar_one_or_none()
    if profile is not None and not profile.is_active:
        return CurrentUser(
            user_id=user_id, tenant_id=None, email=claims.get("email"), roles=()
        )

    return CurrentUser(
        user_id=user_id,
        tenant_id=tenant_id,
        email=(profile.email if profile else claims.get("email")),
        roles=roles,
        full_name=profile.full_name if profile else None,
        raw_claims=claims,
    )


async def require_tenant(
    user: CurrentUser = Depends(get_current_user),
) -> CurrentUser:
    if user.tenant_id is None:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "No active access for this account. Ask an administrator to add you.",
        )
    return user
