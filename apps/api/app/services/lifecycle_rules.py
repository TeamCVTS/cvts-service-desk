"""Ticket lifecycle rules (reopen window, who may do what, cycles). PURE (stdlib only)."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

CLIENT_ALLOWED_TRANSITIONS = {("resolved", "closed"), ("resolved", "in_progress"), ("closed", "in_progress")}
DEFAULT_REOPEN_WINDOW_DAYS = 7


class LifecycleError(Exception):
    def __init__(self, status_code: int, detail: str):
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


def reopen_window_days(tenant_settings: dict | None) -> int:
    v = (tenant_settings or {}).get("reopen_window_days", DEFAULT_REOPEN_WINDOW_DAYS)
    try:
        v = int(v)
    except (TypeError, ValueError):
        return DEFAULT_REOPEN_WINDOW_DAYS
    return v if v >= 0 else DEFAULT_REOPEN_WINDOW_DAYS


def check_reopen(
    *,
    status: str,
    last_resolved_at: datetime | None,
    now: datetime,
    window_days: int,
    reason: str | None,
    can_override_window: bool,
) -> None:
    """Raise LifecycleError unless a reopen is allowed. Calendar days, per default policy."""
    if status not in ("resolved", "closed"):
        raise LifecycleError(422, "Only resolved or closed tickets can be reopened")
    if not reason or not reason.strip():
        raise LifecycleError(422, "A reason is required when reopening")
    if last_resolved_at is None:
        raise LifecycleError(409, "Ticket has no recorded resolution to reopen")
    if not can_override_window and now > last_resolved_at + timedelta(days=window_days):
        raise LifecycleError(403, f"The {window_days}-day reopening window has expired")


def check_client_transition(current: str, target: str) -> None:
    if (current, target) not in CLIENT_ALLOWED_TRANSITIONS:
        raise LifecycleError(403, "Clients may only confirm or reopen a resolved ticket")


def check_resolve(summary: str | None) -> None:
    if not summary or not summary.strip():
        raise LifecycleError(422, "Resolution summary required when resolving")


def next_cycle_no(existing: list[int]) -> int:
    return (max(existing) + 1) if existing else 1


# ---------------- automatic closure of resolved tickets ----------------
DEFAULT_AUTO_CLOSE_DAYS = 7
DEFAULT_AUTO_CLOSE_WARNING_HOURS = 24


@dataclass(frozen=True)
class AutoCloseConfig:
    days: int                  # 0 = automatic closure disabled
    warning_hours: int         # notice period before closure

    @property
    def enabled(self) -> bool:
        return self.days > 0


def _int(v, default: int, lo: int, hi: int) -> int:
    try:
        n = int(v)
    except (TypeError, ValueError):
        return default
    return n if lo <= n <= hi else default


def auto_close_config(tenant_settings: dict | None) -> AutoCloseConfig:
    """Tenant settings `auto_close_days` (default 7, 0 disables) and `auto_close_warning_hours`
    (default 24). The notice period is clamped so it always fits inside the closure period."""
    st = tenant_settings or {}
    days = _int(st.get("auto_close_days", DEFAULT_AUTO_CLOSE_DAYS), DEFAULT_AUTO_CLOSE_DAYS, 0, 365)
    warn = _int(st.get("auto_close_warning_hours", DEFAULT_AUTO_CLOSE_WARNING_HOURS), DEFAULT_AUTO_CLOSE_WARNING_HOURS, 1, 24 * 365)
    if days > 0:
        warn = min(warn, days * 24 - 1) if days * 24 > 1 else warn
    return AutoCloseConfig(days=days, warning_hours=warn)


def auto_close_stage(
    *,
    status: str,
    resolved_at: datetime | None,
    warned_at: datetime | None,
    now: datetime,
    cfg: AutoCloseConfig,
    requester_responded: bool,
) -> str:
    """'none' | 'warn' | 'close'.

    * Only RESOLVED tickets with no requester response since resolution are candidates.
    * Warn once the warning point (closure date minus notice) is reached.
    * Close only when BOTH the closure date has passed AND the notice period has fully elapsed
      since the warning, so a requester always gets the full notice even if the job was down.
    """
    if not cfg.enabled or status != "resolved" or resolved_at is None or requester_responded:
        return "none"
    close_due = resolved_at + timedelta(days=cfg.days)
    warn = timedelta(hours=cfg.warning_hours)
    if warned_at is None:
        return "warn" if now >= close_due - warn else "none"
    return "close" if now >= max(close_due, warned_at + warn) else "none"


def reopen_reference_time(resolved_at: datetime | None, closed_at: datetime | None, closed_reason: str | None) -> datetime | None:
    """The reopening window runs from resolution, except after an AUTOMATIC closure, where it runs
    from the closure itself (otherwise a 7-day auto-close and a 7-day window could never overlap)."""
    if closed_reason == "auto_closed" and closed_at is not None:
        return closed_at
    return resolved_at
