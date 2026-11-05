from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import PyJWKClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.authz.break_glass import break_glass_principal
from app.authz.principal import AuthzDenied, Principal, build_principal
from app.config import get_settings
from app.db import get_db
from app.services import break_glass as bg_service
from app.services.identity import load_identity_facts

_bearer = HTTPBearer(auto_error=False)
_settings = get_settings()

# Cache JWKS client per Supabase URL (local dev only uses one URL)
_jwks_client = PyJWKClient(f"{_settings.SUPABASE_URL}/auth/v1/.well-known/jwks.json")


@dataclass(frozen=True)
class CurrentUser:
    """Verified TOKEN identity only (signature, expiry, audience).

    tenant_hint is merely a REQUEST ("I want to act in this tenant"); it carries no
    authority. Roles and permissions are never read from the token - see get_principal.
    """

    user_id: UUID
    email: str | None
    tenant_hint: UUID | None

def _decode_token(token: str) -> dict[str, Any]:
    header = jwt.get_unverified_header(token)
    alg = header.get("alg", "HS256")

    try:
        if alg == "ES256":
            signing_key = _jwks_client.get_signing_key_from_jwt(token)
            return jwt.decode(
                token,
                signing_key.key,
                algorithms=["ES256"],
                audience="authenticated",
            )
        return jwt.decode(
            token,
            _settings.SUPABASE_JWT_SECRET,
            algorithms=["HS256"],
            audience="authenticated",
        )
    except jwt.ExpiredSignatureError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Token expired")
    except jwt.InvalidTokenError as e:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, f"Invalid token: {e}")


def _parse_uuid(value: Any, what: str) -> UUID | None:
    if value in (None, ""):
        return None
    try:
        return UUID(str(value))
    except ValueError:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"Invalid {what}")


async def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
) -> CurrentUser:
    if credentials is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Missing bearer token")
    claims = _decode_token(credentials.credentials)
    try:
        user_id = UUID(claims["sub"])
    except (KeyError, ValueError):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid subject")

    app_meta = claims.get("app_metadata") or {}
    # Header wins over the (possibly stale) token claim. Either is only a hint.
    hint = _parse_uuid(
        request.headers.get("x-tenant-id") or app_meta.get("tenant_id") or claims.get("tenant_id"),
        "tenant id",
    )
    return CurrentUser(user_id=user_id, email=claims.get("email"), tenant_hint=hint)


async def get_principal(
    request: Request,
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Principal:
    """Authoritative identity for the request, rebuilt from the database every time.

    Verifies: user exists + active, tenant active, active tenant membership matching the
    requested tenant, requested role actually assigned, supported roles only.
    """
    cached = getattr(request.state, "principal", None)
    if cached is not None and cached.user_id == user.user_id:
        return cached
    # Validate cheap client input BEFORE touching the database.
    bg_header = request.headers.get("x-break-glass-session")
    sid = _parse_uuid(bg_header, "break-glass session id") if bg_header else None

    facts = await load_identity_facts(db, user.user_id, user.email)

    if sid is not None:
        # Break-glass: the session id is only a request; the database decides every time.
        session_row = await bg_service.load_session(db, sid)
        tenant_active = bool(session_row) and await bg_service.tenant_is_active(db, session_row.tenant_id)
        try:
            principal = break_glass_principal(
                facts,
                bg_service.facts_of(session_row) if session_row else None,
                datetime.now(timezone.utc),
                tenant_active=tenant_active,
            )
        except AuthzDenied as e:
            raise HTTPException(e.status_code, e.detail)
        # Only an EXPLICIT header is compared: the token's own tenant claim is the admin's home
        # tenant and is irrelevant while a session is in use.
        explicit = _parse_uuid(request.headers.get("x-tenant-id"), "tenant id")
        if explicit is not None and explicit != principal.tenant_id:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "X-Tenant-ID does not match the break-glass session")
        db.info["break_glass_session_id"] = principal.break_glass_session_id
        # record the attempt (own transaction); the outcome is filled in by the middleware
        request.state.break_glass_action_id = await bg_service.record_action_start(
            principal.break_glass_session_id, principal.tenant_id, principal.user_id,
            request.method, request.url.path, request.url.query,
        )
        request.state.principal = principal
        return principal

    try:
        principal = build_principal(
            facts,
            tenant_hint=user.tenant_hint,
            requested_role=request.headers.get("x-active-role") or None,
        )
    except AuthzDenied as e:
        raise HTTPException(e.status_code, e.detail)
    request.state.principal = principal
    return principal
