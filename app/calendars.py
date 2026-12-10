from __future__ import annotations

import calendar as _calendar
import re
from datetime import date, datetime, timedelta

import jdatetime

from .models import TEHRAN

CALENDARS = ("jalali", "gregorian", "hijri")
DEFAULT_CALENDAR = "jalali"

_DIGITS = str.maketrans(
    "۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789"
)


def normalize_calendar(value) -> str:
    cal = str(value or "").strip().lower()
    return cal if cal in CALENDARS else DEFAULT_CALENDAR


def _local(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=TEHRAN)
    return dt.astimezone(TEHRAN)


# ---------------------------------------------------------------- Hijri (tabular)
# Arithmetic (Kuwaiti) Islamic civil calendar; may differ by a day from moon sighting.
def _gregorian_to_jdn(d: date) -> int:
    return d.toordinal() + 1721425


def _jdn_to_gregorian(jdn: int) -> date:
    return date.fromordinal(jdn - 1721425)


def gregorian_to_hijri(d: date) -> tuple[int, int, int]:
    jd = _gregorian_to_jdn(d)
    rem = jd - 1948440 + 10632
    cycles = (rem - 1) // 10631
    rem = rem - 10631 * cycles + 354
    j = ((10985 - rem) // 5316) * ((50 * rem) // 17719) + (
        rem // 5670
    ) * ((43 * rem) // 15238)
    rem = (
        rem
        - ((30 - j) // 15) * ((17719 * j) // 50)
        - (j // 16) * ((15238 * j) // 43)
        + 29
    )
    month = (24 * rem) // 709
    day = rem - (709 * month) // 24
    year = 30 * cycles + j - 30
    return year, month, day


def hijri_to_gregorian(year: int, month: int, day: int) -> date:
    if not 1 <= month <= 12 or not 1 <= day <= 30:
        raise ValueError("invalid hijri date")
    # The closed-form inverse and the forward formula disagree by a day in some
    # eras; search around the estimate so both directions stay consistent.
    jdn = (
        (11 * year + 3) // 30
        + 354 * year
        + 30 * month
        - (month - 1) // 2
        + day
        + 1948440
        - 385
    )
    approx = _jdn_to_gregorian(jdn)
    for delta in range(-4, 5):
        candidate = approx + timedelta(days=delta)
        if gregorian_to_hijri(candidate) == (year, month, day):
            return candidate
    raise ValueError("invalid hijri date")


# ------------------------------------------------------------------- conversions
def date_parts(dt: datetime, calendar: str = DEFAULT_CALENDAR) -> tuple[int, int, int]:
    cal = normalize_calendar(calendar)
    local = _local(dt).date()
    if cal == "gregorian":
        return local.year, local.month, local.day
    if cal == "jalali":
        jd = jdatetime.date.fromgregorian(date=local)
        return jd.year, jd.month, jd.day
    return gregorian_to_hijri(local)


def add_months(year: int, month: int, delta: int) -> tuple[int, int]:
    idx = month - 1 + delta
    return year + idx // 12, idx % 12 + 1


def month_length(year: int, month: int, calendar: str = DEFAULT_CALENDAR) -> int:
    cal = normalize_calendar(calendar)
    if not 1 <= month <= 12:
        raise ValueError("month out of range")
    if cal == "gregorian":
        return _calendar.monthrange(year, month)[1]
    if cal == "jalali":
        for day in (31, 30, 29):
            try:
                g = jdatetime.date(year, month, day).togregorian()
                if jdatetime.date.fromgregorian(date=g) == jdatetime.date(
                    year, month, day
                ):
                    return day
            except Exception:  # noqa: BLE001
                continue
        return 29
    ny, nm = add_months(year, month, 1)
    return (hijri_to_gregorian(ny, nm, 1) - hijri_to_gregorian(year, month, 1)).days


def date_from_parts(
    year: int, month: int, day: int, calendar: str = DEFAULT_CALENDAR
) -> date:
    cal = normalize_calendar(calendar)
    if not 1 <= month <= 12:
        raise ValueError("month out of range")
    if not 1 <= day <= month_length(year, month, cal):
        raise ValueError("day out of range")
    if cal == "gregorian":
        return date(year, month, day)
    if cal == "jalali":
        return jdatetime.date(year, month, day).togregorian()
    g = hijri_to_gregorian(year, month, day)
    if gregorian_to_hijri(g) != (year, month, day):
        raise ValueError("invalid hijri date")
    return g


# --------------------------------------------------------------------- formatting
def format_date(dt: datetime, calendar: str = DEFAULT_CALENDAR) -> str:
    year, month, day = date_parts(dt, calendar)
    return f"{year:04d}-{month:02d}-{day:02d}"


def format_minute(dt: datetime, calendar: str = DEFAULT_CALENDAR) -> str:
    return f"{format_date(dt, calendar)} {_local(dt).strftime('%H:%M')}"


def format_datetime(dt: datetime, calendar: str = DEFAULT_CALENDAR) -> str:
    return f"{format_date(dt, calendar)} {_local(dt).strftime('%H:%M:%S')}"


# ------------------------------------------------------------------------ parsing
def parse_date(text: str, calendar: str = DEFAULT_CALENDAR) -> date:
    cleaned = str(text).strip().translate(_DIGITS)
    parts = [p for p in re.split(r"[-/.]", cleaned) if p]
    if len(parts) != 3:
        raise ValueError("expected YYYY-MM-DD")
    try:
        year, month, day = (int(p) for p in parts)
    except ValueError as exc:
        raise ValueError("expected YYYY-MM-DD") from exc
    return date_from_parts(year, month, day, calendar)
