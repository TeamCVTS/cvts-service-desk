from fastapi import HTTPException, status
from sqlalchemy.exc import DBAPIError, IntegrityError


def _sqlstate(e: DBAPIError) -> str | None:
    orig = getattr(e, "orig", None)
    for obj in (orig, getattr(orig, "__cause__", None)):
        code = getattr(obj, "sqlstate", None) or getattr(obj, "pgcode", None)
        if code:
            return code
    return None


def translate_db_error(e: DBAPIError) -> HTTPException:
    """Map database constraint failures to client errors (never leak SQL)."""
    code = _sqlstate(e)
    if code == "23505":
        return HTTPException(status.HTTP_409_CONFLICT, "Duplicate record")
    if code in ("23503", "23514", "23502"):
        return HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Rejected by data integrity rules")
    if code == "42501":
        return HTTPException(status.HTTP_409_CONFLICT, "Protected record cannot be changed")
    return HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR, "Database error")


__all__ = ["translate_db_error", "DBAPIError", "IntegrityError"]
