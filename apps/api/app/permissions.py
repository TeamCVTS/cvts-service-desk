"""FastAPI permission dependencies (deny by default).

The decision logic lives in app.authz (framework-free, unit tested). Hiding a button
in the UI is never sufficient: every route declares the permission it needs here.
"""
from fastapi import Depends, HTTPException, status

from app.auth import get_principal
from app.authz.principal import Principal


def require_permission(*required: str, any_of: bool = False):
    """Dependency factory. By default ALL listed permissions are required."""

    async def _dep(p: Principal = Depends(get_principal)) -> Principal:
        have = (any(p.has(r) for r in required) if any_of else all(p.has(r) for r in required))
        if not required or not have:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Insufficient permissions")
        return p

    return _dep
