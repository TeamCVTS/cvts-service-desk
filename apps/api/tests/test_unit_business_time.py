"""Independent tests of the business-calendar engine (no DB, no framework)."""
import unittest
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from app.services.business_time import (
    BusinessCalendar, CalendarError, Pause,
    add_business_minutes, business_minutes_between, paused_seconds,
)

SAST = ZoneInfo("Africa/Johannesburg")
UTC = timezone.utc
HOLIDAYS = frozenset({date(2026, 4, 3), date(2026, 4, 6), date(2026, 4, 27)})  # Good Fri, Family Day, Freedom Day


def utc(y, m, d, hh, mm=0):
    """Build a UTC instant from a SAST wall-clock time (UTC+2)."""
    return datetime(y, m, d, hh, mm, tzinfo=SAST).astimezone(UTC)


def sast(dt):
    return dt.astimezone(SAST).replace(tzinfo=None)


class AddBusinessMinutes(unittest.TestCase):
    cal = BusinessCalendar.standard(holidays=HOLIDAYS)

    def test_within_working_hours(self):
        due = add_business_minutes(self.cal, utc(2026, 11, 2, 9), 60)  # Mon 09:00
        self.assertEqual(sast(due), datetime(2026, 11, 2, 10, 0))

    def test_stored_and_returned_in_utc(self):
        due = add_business_minutes(self.cal, utc(2026, 11, 2, 9), 60)
        self.assertEqual(due.utcoffset(), timedelta(0))
        self.assertEqual(due, datetime(2026, 11, 2, 8, 0, tzinfo=UTC))  # 10:00 SAST == 08:00 UTC

    def test_rolls_past_close_to_next_morning(self):
        due = add_business_minutes(self.cal, utc(2026, 11, 2, 16, 30), 60)  # Mon 16:30
        self.assertEqual(sast(due), datetime(2026, 11, 3, 8, 30))

    def test_weekend_skipped(self):
        due = add_business_minutes(self.cal, utc(2026, 11, 6, 16, 30), 60)  # Fri 16:30
        self.assertEqual(sast(due), datetime(2026, 11, 9, 8, 30))  # Mon 08:30

    def test_created_on_weekend_starts_monday(self):
        due = add_business_minutes(self.cal, utc(2026, 11, 7, 10), 30)  # Sat 10:00
        self.assertEqual(sast(due), datetime(2026, 11, 9, 8, 30))

    def test_created_before_hours(self):
        due = add_business_minutes(self.cal, utc(2026, 11, 2, 6), 30)
        self.assertEqual(sast(due), datetime(2026, 11, 2, 8, 30))

    def test_created_after_hours(self):
        due = add_business_minutes(self.cal, utc(2026, 11, 2, 18), 30)
        self.assertEqual(sast(due), datetime(2026, 11, 3, 8, 30))

    def test_public_holidays_and_weekend_skipped(self):
        # Thu 2 Apr 16:00 + 120 min: 60 min Thursday, then Good Friday (holiday),
        # weekend, Family Day (holiday) -> Tue 7 Apr 08:00 + 60 = 09:00
        due = add_business_minutes(self.cal, utc(2026, 4, 2, 16), 120)
        self.assertEqual(sast(due), datetime(2026, 4, 7, 9, 0))

    def test_zero_minutes_is_start(self):
        s = utc(2026, 11, 2, 9)
        self.assertEqual(add_business_minutes(self.cal, s, 0), s)

    def test_exact_full_day(self):
        due = add_business_minutes(self.cal, utc(2026, 11, 2, 8), 9 * 60)
        self.assertEqual(sast(due), datetime(2026, 11, 2, 17, 0))

    def test_24x7_calendar_counts_nights_and_weekends(self):
        cal = BusinessCalendar(is_24x7=True)
        due = add_business_minutes(cal, utc(2026, 11, 6, 23), 180)  # Fri 23:00 +3h
        self.assertEqual(sast(due), datetime(2026, 11, 7, 2, 0))

    def test_non_utc_input_rejected(self):
        with self.assertRaises(CalendarError):
            add_business_minutes(self.cal, datetime(2026, 11, 2, 9), 10)  # naive
        with self.assertRaises(CalendarError):
            add_business_minutes(self.cal, datetime(2026, 11, 2, 9, tzinfo=SAST), 10)  # not UTC

    def test_dst_zone_uses_local_wall_clock(self):
        cal = BusinessCalendar.standard("America/New_York")
        start = datetime(2026, 3, 9, 9, 0, tzinfo=ZoneInfo("America/New_York")).astimezone(UTC)  # Mon after spring-forward
        due = add_business_minutes(cal, start, 60)
        self.assertEqual(due.astimezone(ZoneInfo("America/New_York")).replace(tzinfo=None), datetime(2026, 3, 9, 10, 0))

    def test_overlapping_windows_rejected(self):
        with self.assertRaises(CalendarError):
            BusinessCalendar(hours={0: ((time(8), time(12)), (time(11), time(15)))})

    def test_split_shift_lunch_gap(self):
        cal = BusinessCalendar(hours={d: ((time(8), time(12)), (time(13), time(17))) for d in range(5)})
        due = add_business_minutes(cal, utc(2026, 11, 2, 11), 120)  # 60 before lunch, 60 after
        self.assertEqual(sast(due), datetime(2026, 11, 2, 14, 0))


class Pauses(unittest.TestCase):
    cal = BusinessCalendar.standard(holidays=HOLIDAYS)

    def test_closed_pause_extends_due(self):
        start = utc(2026, 11, 2, 9)
        p = [Pause(utc(2026, 11, 2, 10), utc(2026, 11, 2, 11))]
        self.assertEqual(sast(add_business_minutes(self.cal, start, 120, p)), datetime(2026, 11, 2, 12, 0))

    def test_open_pause_means_due_unknown(self):
        start = utc(2026, 11, 2, 9)
        p = [Pause(utc(2026, 11, 2, 10), None)]
        self.assertIsNone(add_business_minutes(self.cal, start, 120, p))

    def test_open_pause_irrelevant_if_target_reached_first(self):
        start = utc(2026, 11, 2, 9)
        p = [Pause(utc(2026, 11, 2, 15), None)]
        self.assertEqual(sast(add_business_minutes(self.cal, start, 60, p)), datetime(2026, 11, 2, 10, 0))

    def test_overnight_pause(self):
        start = utc(2026, 11, 2, 16)
        p = [Pause(utc(2026, 11, 2, 16, 30), utc(2026, 11, 3, 8, 30))]
        self.assertEqual(sast(add_business_minutes(self.cal, start, 120, p)), datetime(2026, 11, 3, 10, 0))

    def test_pause_outside_working_time_has_no_effect(self):
        start = utc(2026, 11, 2, 9)
        p = [Pause(utc(2026, 11, 2, 18), utc(2026, 11, 2, 22))]
        self.assertEqual(sast(add_business_minutes(self.cal, start, 120, p)), datetime(2026, 11, 2, 11, 0))

    def test_multiple_pauses(self):
        start = utc(2026, 11, 2, 8)
        p = [Pause(utc(2026, 11, 2, 9), utc(2026, 11, 2, 10)), Pause(utc(2026, 11, 2, 11), utc(2026, 11, 2, 12))]
        # runs 08-09, 10-11, 12-13 => 180 min at 13:00
        self.assertEqual(sast(add_business_minutes(self.cal, start, 180, p)), datetime(2026, 11, 2, 13, 0))

    def test_paused_seconds_reporting(self):
        p = [Pause(utc(2026, 11, 2, 10), utc(2026, 11, 2, 11)), Pause(utc(2026, 11, 2, 14), None)]
        self.assertEqual(paused_seconds(p, utc(2026, 11, 2, 15)), 3600 + 3600)


class MinutesBetween(unittest.TestCase):
    cal = BusinessCalendar.standard(holidays=HOLIDAYS)

    def test_across_weekend(self):
        self.assertEqual(business_minutes_between(self.cal, utc(2026, 11, 6, 16), utc(2026, 11, 9, 9)), 120)

    def test_excludes_holidays(self):
        # Thu 2 Apr 16:00 -> Tue 7 Apr 09:00 = 60 + 60
        self.assertEqual(business_minutes_between(self.cal, utc(2026, 4, 2, 16), utc(2026, 4, 7, 9)), 120)

    def test_end_before_start_is_zero(self):
        self.assertEqual(business_minutes_between(self.cal, utc(2026, 11, 3, 9), utc(2026, 11, 2, 9)), 0)

    def test_pause_excluded(self):
        p = [Pause(utc(2026, 11, 2, 10), utc(2026, 11, 2, 11))]
        self.assertEqual(business_minutes_between(self.cal, utc(2026, 11, 2, 9), utc(2026, 11, 2, 12), p), 120)

    def test_inverse_of_add(self):
        s = utc(2026, 11, 5, 14, 17)
        d = add_business_minutes(self.cal, s, 777)
        self.assertAlmostEqual(business_minutes_between(self.cal, s, d), 777, places=6)


if __name__ == "__main__":
    unittest.main()
