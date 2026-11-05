"""Attachment storage. Local-disk backend (path-traversal safe); the interface is
small so a Supabase Storage backend can replace it without touching routers."""
from pathlib import Path

from fastapi import HTTPException, status

from app.config import get_settings


def resolve_path(storage_key: str) -> Path:
    root = Path(get_settings().ATTACHMENT_ROOT).resolve()
    candidate = (root / storage_key).resolve()
    if root != candidate and root not in candidate.parents:
        # A stored key escaping the root is data corruption or tampering: never serve it.
        raise HTTPException(status.HTTP_404_NOT_FOUND, "File not found")
    if not candidate.is_file():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "File not found")
    return candidate
