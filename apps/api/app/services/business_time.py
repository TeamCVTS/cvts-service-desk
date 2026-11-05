"""Business-calendar arithmetic. PURE (stdlib only) so it can be tested without a database.

Model
-----
* All inputs/outputs are timezone-aware UTC datetimes.
* A BusinessCalendar has a tenant time zone, weekly working windows (local wall
  time, weekday 0=Monday) and a set of holiday dates (local dates).
* "Business minutes" are the minutes that fall inside working windows on
  non-holiday local dates and OUTSIDE any pause interval.
* A 24x7 calendar counts every minute (still honouring pauses).

Pause semantics: while paused the clock does not run. An OPEN pause (end=None)
means the due time cannot be known yet, so add_business_minutes returns None if
the target would be reached after an open pause begins.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

UTC = timezone.utc
_MAX_DAYS = 3660  # safety valve: never loop more than ~10 years


class CalendarError(ValueError):
    pass


@dataclass(frozen=True)
class BusinessCalendar:
    tz_name: str = "Africa/Johannesburg"
    # weekday (0=Mon) -> tuple of (start, end) local windows, sorted, non-overlapping
    hours: dict[int, tuple[tuple[time, time], ...]] = field(default_factory=dict)
    holidays: frozenset[date] = frozenset()
    is_24x7: bool = False

    def __post_init__(self) -> None:
        ZoneInfo(self.tz_name)  # raises if unknown
        for wd, windows in self.hours.items():
            if not 0 <= wd <= 6:
                raise CalendarError(f"weekday out of range: {wd}")
            prev_end = None
            for s, e in windows:
                if e <= s:
                    raise CalendarError(f"window end must be after start: {s}-{e}")
                if prev_end is not None and s < prev_end:
                    raise CalendarError("overlapping working windows")
                prev_end = e

    @property
    def tz(self) -> ZoneInfo:
        return ZoneInfo(self.tz_name)

    @staticmethod
    def standard(tz_name: str = "Africa/Johannesburg", holidays=frozenset()) -> "BusinessCalendar":
        """Provisional default: Mon-Fri 08:00-17:00."""
        win = ((time(8, 0), time(17, 0)),)
        return BusinessCalendar(tz_name, {d: win for d in range(5)}, frozenset(holidays), False)

    def is_working_day(self, d: date) -> bool:
        return d not in self.holidays and bool(self.hours.get(d.weekday()))


@dataclass(frozen=True)
class Pause:
    start: datetime
    end: datetime | None = None  # None = still paused


def _require_utc(dt: datetime, name: str) -> None:
    if dt.tzinfo is None or dt.utcoffset() != timedelta(0):
        raise CalendarError(f"{name} must be a timezone-aware UTC datetime")


def _local_to_utc(cal: BusinessCalendar, d: date, t: time) -> datetime:
    return datetime.combine(d, t, tzinfo=cal.tz).astimezone(UTC)


def _segments(cal: BusinessCalendar, start: datetime):
    """Yield (seg_start_utc, seg_end_utc) working segments from `start` onward, in order."""
    if cal.is_24x7:
        yield start, start + timedelta(days=_MAX_DAYS)
        return
    local_start = start.astimezone(cal.tz)
    day = local_start.date()
    for _ in range(_MAX_DAYS):
        if cal.is_working_day(day):
            for ws, we in cal.hours[day.weekday()]:
                s, e = _local_to_utc(cal, day, ws), _local_to_utc(cal, day, we)
                if e <= start:
                    continue
                yield max(s, start), e
        day += timedelta(days=1)
    raise CalendarError("calendar has no working time within 10 years")


def _subtract_pauses(seg_start: datetime, seg_end: datetime, pauses: list[Pause]):
    """Split a working segment around pauses.

    Yields ('run', a, b) for running spans and ('open_pause', a, None) if an open
    pause begins inside/before the segment end (nothing after it can run)."""
    cursor = seg_start
    for p in pauses:
        p_end = p.end
        if p_end is not None and p_end <= cursor:
            continue
        if p.start >= seg_end:
            break
        if p.start > cursor:
            yield ("run", cursor, min(p.start, seg_end))
        if p_end is None:
            yield ("open_pause", max(p.start, cursor), None)
            return
        cursor = max(cursor, p_end)
        if cursor >= seg_end:
            return
    if cursor < seg_end:
        yield ("run", cursor, seg_end)


def _norm_pauses(pauses) -> list[Pause]:
    ps = sorted(pauses, key=lambda p: p.start)
    for p in ps:
        _require_utc(p.start, "pause.start")
        if p.end is not None:
            _require_utc(p.end, "pause.end")
            if p.end < p.start:
                raise CalendarError("pause end before start")
    return ps


def add_business_minutes(
    cal: BusinessCalendar, start: datetime, minutes: int, pauses=()
) -> datetime | None:
    """Return the UTC instant at which `minutes` of running business time have elapsed
    since `start`. None if an open pause prevents the target being reached."""
    _require_utc(start, "start")
    if minutes < 0:
        raise CalendarError("minutes must be >= 0")
    remaining = timedelta(minutes=minutes)
    if remaining == timedelta(0):
        return start
    ps = _norm_pauses(pauses)
    for seg_s, seg_e in _segments(cal, start):
        for kind, a, b in _subtract_pauses(seg_s, seg_e, ps):
            if kind == "open_pause":
                return None
            span = b - a
            if span >= remaining:
                return a + remaining
            remaining -= span
    raise CalendarError("unreachable")  # pragma: no cover


def business_minutes_between(
    cal: BusinessCalendar, start: datetime, end: datetime, pauses=()
) -> float:
    """Running business minutes between two UTC instants (pauses excluded)."""
    _require_utc(start, "start")
    _require_utc(end, "end")
    if end <= start:
        return 0.0
    ps = _norm_pauses(pauses)
    total = timedelta(0)
    for seg_s, seg_e in _segments(cal, start):
        if seg_s >= end:
            break
        seg_e = min(seg_e, end)
        for kind, a, b in _subtract_pauses(seg_s, seg_e, ps):
            if kind == "run":
                total += b - a
            else:
                return total.total_seconds() / 60.0
    return total.total_seconds() / 60.0


def paused_seconds(pauses, until: datetime) -> float:
    """Total wall-clock paused time up to `until` (for reporting)."""
    _require_utc(until, "until")
    tot = 0.0
    for p in _norm_pauses(pauses):
        end = p.end if p.end is not None else until
        end = min(end, until)
        if end > p.start:
            tot += (end - p.start).total_seconds()
    return tot
