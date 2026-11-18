import mimetypes
import secrets
from pathlib import Path
from uuid import UUID

import httpx
from fastapi import HTTPException, status

from app.config import get_settings

_settings = get_settings()

BUCKET = "attachments"
MAX_SIZE = 10 * 1024 * 1024  # 10 MB
ALLOWED_MIME = {
    "application/pdf",
    "image/png",
    "image/jpeg",
    "application/msword",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "text/plain",
    "text/csv",
    "application/zip",
}


def _storage_url(path: str = "") -> str:
    return f"{_settings.SUPABASE_URL}/storage/v1{path}"


def _headers() -> dict:
    return {
        "Authorization": f"Bearer {_settings.SUPABASE_SERVICE_KEY}",
        "apikey": _settings.SUPABASE_SERVICE_KEY,
    }


async def upload_file(
    tenant_id: UUID,
    ticket_id: UUID,
    filename: str,
    content: bytes,
    content_type: str | None,
) -> str:
    """Upload bytes to storage. Returns the storage_key."""
    if len(content) > MAX_SIZE:
        raise HTTPException(
            status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            f"File exceeds {MAX_SIZE // (1024*1024)} MB",
        )

    mime = content_type or mimetypes.guess_type(filename)[0] or "application/octet-stream"
    if mime not in ALLOWED_MIME:
        raise HTTPException(
            status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            f"File type '{mime}' is not allowed",
        )

    # Storage key: tenant/ticket/randomname.ext
    ext = Path(filename).suffix.lower()
    token = secrets.token_hex(8)
    key = f"{tenant_id}/{ticket_id}/{token}{ext}"

    url = _storage_url(f"/object/{BUCKET}/{key}")
    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.post(
            url,
            headers={**_headers(), "Content-Type": mime, "x-upsert": "false"},
            content=content,
        )
    if resp.status_code not in (200, 201):
        raise HTTPException(
            status.HTTP_502_BAD_GATEWAY,
            f"Storage upload failed: {resp.text[:200]}",
        )
    return key


async def signed_download_url(storage_key: str, expires_in: int = 300) -> str:
    """Create a signed URL for a private object (5 min default)."""
    url = _storage_url(f"/object/sign/{BUCKET}/{storage_key}")
    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.post(
            url,
            headers=_headers(),
            json={"expiresIn": expires_in},
        )
    if resp.status_code != 200:
        raise HTTPException(
            status.HTTP_502_BAD_GATEWAY,
            f"Storage sign failed: {resp.text[:200]}",
        )
    payload = resp.json()
    signed = payload["signedURL"]
    if signed.startswith("http"):
        return signed
    if signed.startswith("/storage/v1"):
        return f"{_settings.SUPABASE_URL}{signed}"
    return f"{_settings.SUPABASE_URL}/storage/v1{signed}"


async def delete_file(storage_key: str) -> None:
    url = _storage_url(f"/object/{BUCKET}/{storage_key}")
    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.delete(url, headers=_headers())
    if resp.status_code not in (200, 204):
        raise HTTPException(
            status.HTTP_502_BAD_GATEWAY,
            f"Storage delete failed: {resp.text[:200]}",
        )