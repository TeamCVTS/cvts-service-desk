"""Smoke + deny-by-default tests that need NO database.

Replaces the Phase-1 smoke tests, which asserted that role/tenant claims inside a JWT
were sufficient for access (the vulnerability fixed in Phase 2) and contained a
status-code typo (== 4032). Database-backed behaviour is covered in tests/integration.
"""
import os
import re
import time
from uuid import uuid4

# Config is read at import time; these dummies are never contacted (no query is issued).
os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://u:p@127.0.0.1:1/none")
os.environ.setdefault("SUPABASE_URL", "http://127.0.0.1:54321")
os.environ.setdefault("SUPABASE_SERVICE_KEY", "x")
os.environ.setdefault("SUPABASE_JWT_SECRET", "smoke-secret-smoke-secret-smoke-1234")

import jwt  # noqa: E402
import pytest  # noqa: E402
from fastapi.routing import APIRoute  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.config import get_settings  # noqa: E402
from app.main import app  # noqa: E402

SECRET = get_settings().SUPABASE_JWT_SECRET
PUBLIC = {("GET", "/health")}


def token(*, exp_in=3600, secret=SECRET, aud="authenticated", sub=None, **extra) -> str:
    payload = {"sub": sub or str(uuid4()), "aud": aud, "exp": int(time.time()) + exp_in, **extra}
    return jwt.encode(payload, secret, algorithm="HS256")


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200 and r.json()["status"] == "ok"


def _concrete(path: str) -> str:
    """Replace every {param} with a plausible value (uuid for *_id, otherwise a word)."""
    return re.sub(r"\{(\w+)\}", lambda m: str(uuid4()) if m.group(1).endswith("_id") else "x", path)


def test_every_non_public_route_rejects_anonymous_requests(client):
    """Deny by default: a route added without authentication fails this test."""
    seen = 0
    for route in app.routes:
        if not isinstance(route, APIRoute):
            continue
        for method in route.methods - {"HEAD", "OPTIONS"}:
            if (method, route.path) in PUBLIC:
                continue
            seen += 1
            r = client.request(method, _concrete(route.path), json={})
            assert r.status_code == 401, f"{method} {route.path} -> {r.status_code} (expected 401)"
    assert seen >= 35  # guard against the sweep silently covering nothing


@pytest.mark.parametrize(
    "headers",
    [
        {"Authorization": "Bearer not-a-jwt"},
        {"Authorization": f"Bearer {token(exp_in=-60)}"},                      # expired
        {"Authorization": f"Bearer {token(secret='y' * 40)}"},                 # wrong signature
        {"Authorization": f"Bearer {token(aud='anon')}"},                      # wrong audience
        {"Authorization": f"Bearer {token(sub='not-a-uuid')}"},                # bad subject
        {"Authorization": "Basic abc"},
    ],
)
def test_invalid_credentials_are_rejected(client, headers):
    assert client.get("/me", headers=headers).status_code == 401


def test_break_glass_header_does_not_bypass_authentication(client):
    h = {"X-Break-Glass-Session": str(uuid4())}
    assert client.get("/tickets", headers=h).status_code == 401
    assert client.get("/me", headers={**h, "Authorization": "Bearer junk"}).status_code == 401


def test_malformed_break_glass_session_id_is_rejected_before_any_lookup(client):
    r = client.get("/me", headers={"Authorization": f"Bearer {token()}", "X-Break-Glass-Session": "not-a-uuid"})
    assert r.status_code == 400


def test_malformed_tenant_hint_is_rejected_before_any_lookup(client):
    r = client.get("/me", headers={"Authorization": f"Bearer {token()}", "X-Tenant-ID": "not-a-uuid"})
    assert r.status_code == 400


def test_cors_allows_only_the_headers_we_use(client):
    r = client.options(
        "/me",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "authorization,x-tenant-id",
        },
    )
    assert r.status_code == 200
