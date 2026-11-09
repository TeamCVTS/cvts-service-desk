"""Thin wrapper over the Supabase Auth admin API (service-role key).

Used by the admin Users screen to create sign-in accounts. Injected as a
FastAPI dependency so tests can swap it for a fake.
"""

from uuid import UUID

import httpx
from fastapi import HTTPException, status

from app.config import get_settings


class SupabaseAdmin:
    def __init__(self, url: str, service_key: str):
        self._url = url.rstrip("/")
        self._headers = {
            "apikey": service_key,
            "Authorization": f"Bearer {service_key}",
            "Content-Type": "application/json",
        }

    async def create_user(self, email: str, password: str, full_name: str) -> UUID:
        async with httpx.AsyncClient(timeout=15) as client:
            res = await client.post(
                f"{self._url}/auth/v1/admin/users",
                headers=self._headers,
                json={
                    "email": email,
                    "password": password,
                    "email_confirm": True,
                    "user_metadata": {"full_name": full_name},
                },
            )
        if res.status_code in (409, 422):
            detail = _detail(res)
            raise HTTPException(
                status.HTTP_409_CONFLICT, detail or "A user with this email already exists"
            )
        if res.status_code >= 400:
            raise HTTPException(
                status.HTTP_502_BAD_GATEWAY,
                f"Could not create sign-in account: {_detail(res) or res.status_code}",
            )
        return UUID(res.json()["id"])

    async def set_password(self, user_id: UUID, password: str) -> None:
        async with httpx.AsyncClient(timeout=15) as client:
            res = await client.put(
                f"{self._url}/auth/v1/admin/users/{user_id}",
                headers=self._headers,
                json={"password": password},
            )
        if res.status_code >= 400:
            raise HTTPException(
                status.HTTP_502_BAD_GATEWAY,
                f"Could not update password: {_detail(res) or res.status_code}",
            )

    async def find_user_id_by_email(self, email: str) -> UUID | None:
        """Used by the seed script to stay idempotent."""
        async with httpx.AsyncClient(timeout=15) as client:
            page = 1
            while True:
                res = await client.get(
                    f"{self._url}/auth/v1/admin/users",
                    headers=self._headers,
                    params={"page": page, "per_page": 200},
                )
                if res.status_code >= 400:
                    return None
                users = res.json().get("users", [])
                for u in users:
                    if (u.get("email") or "").lower() == email.lower():
                        return UUID(u["id"])
                if len(users) < 200:
                    return None
                page += 1


def _detail(res: httpx.Response) -> str:
    try:
        body = res.json()
        return body.get("msg") or body.get("message") or body.get("error_description") or ""
    except Exception:
        return ""


def get_supabase_admin() -> SupabaseAdmin:
    s = get_settings()
    return SupabaseAdmin(s.SUPABASE_URL, s.SUPABASE_SERVICE_KEY)
