"""Holiday selection for SLA calendars. PURE (stdlib only)."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from uuid import UUID


@dataclass(frozen=True)
class HolidayRow:
    day: date
    service_id: UUID | None = None   # None = tenant-wide; set = that service only
    is_active: bool = True


def applicable_holidays(rows, service_id: UUID | None) -> frozenset[date]:
    """Dates on which the calendar does not run for a ticket of `service_id`.

    Tenant-wide holidays apply to every ticket; service-specific holidays only to tickets of
    that service; deactivated holidays never apply."""
    out: set[date] = set()
    for r in rows:
        if not r.is_active:
            continue
        if r.service_id is None or (service_id is not None and r.service_id == service_id):
            out.add(r.day)
    return frozenset(out)
