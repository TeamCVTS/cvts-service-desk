"""Machine-to-machine endpoint: a scheduler (e.g. cron-job.org) calls it every few minutes."""
import hmac
import logging

from fastapi import APIRouter, Header, HTTPException, status

from app.config import get_settings
from app.services.email_intake import IntakeError, poll_mailbox

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/intake", tags=["intake"])


@router.post("/email/poll")
async def poll_email(
    dry_run: bool = False,
    x_intake_token: str | None = Header(default=None),
) -> dict:
    """Fetch new support-mailbox mail and create tickets. Disabled unless INTAKE_SECRET is set."""
    secret = get_settings().INTAKE_SECRET
    if not secret:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not found")
    if not x_intake_token or not hmac.compare_digest(x_intake_token.encode(), secret.encode()):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid token")
    try:
        return await poll_mailbox(dry_run=dry_run)
    except IntakeError as exc:
        logger.warning("Email intake not run: %s", exc)
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(exc)) from exc
