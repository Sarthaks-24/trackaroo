"""Local date helpers and the urgency rule (PLAN 6.5)."""
import re
from datetime import date, datetime, timedelta

WEEKDAYS = {
    "mon": 0, "monday": 0, "somvar": 0, "somwar": 0, "सोमवार": 0,
    "tue": 1, "tues": 1, "tuesday": 1, "mangalvar": 1, "mangalwar": 1, "मंगलवार": 1,
    "wed": 2, "wednesday": 2, "budhvar": 2, "budhwar": 2, "बुधवार": 2,
    "thu": 3, "thur": 3, "thurs": 3, "thursday": 3, "guruvar": 3, "guruwar": 3, "veervar": 3, "गुरुवार": 3,
    "fri": 4, "friday": 4, "shukravar": 4, "shukrawar": 4, "शुक्रवार": 4,
    "sat": 5, "saturday": 5, "shanivar": 5, "shaniwar": 5, "शनिवार": 5,
    "sun": 6, "sunday": 6, "ravivar": 6, "raviwar": 6, "itwar": 6, "रविवार": 6,
}
MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}


def local_now(thread: dict) -> datetime:
    return datetime.fromisoformat(thread["now"])


def parse_date(s) -> date | None:
    if not (isinstance(s, str) and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", s)):
        return None
    try:
        return date.fromisoformat(s)
    except ValueError:
        return None


def is_sunday(s) -> bool:
    d = parse_date(s)
    return d is not None and d.weekday() == 6


def next_weekday(today: date, weekday: int, skip_week: bool = False) -> date:
    """First date strictly after today with this weekday; skip_week adds 7 days ("next friday")."""
    d = today + timedelta(days=(weekday - today.weekday()) % 7 or 7)
    return d + timedelta(days=7) if skip_week else d


def day_of_month(today: date, day: int, month: int | None = None) -> date | None:
    """Next date with this day number on or after today, or the given month in the same or next year."""
    try:
        if month:
            d = date(today.year, month, day)
            return d if d >= today else date(today.year + 1, month, day)
        d = date(today.year, today.month, day)
        if d >= today:
            return d
        y, m = (today.year + 1, 1) if today.month == 12 else (today.year, today.month + 1)
        return date(y, m, day)
    except ValueError:
        return None


def urgency(now: datetime, escalated: bool, time_cue: str, stuck: bool = False,
            slot_date: str | None = None, deadline_date: str | None = None,
            insurance_expiry: str | None = None) -> str:
    if escalated or stuck or time_cue in ("today", "tomorrow"):
        return "high"
    today = now.date()
    days = [(d - today).days for d in map(parse_date, (slot_date, deadline_date, insurance_expiry)) if d]
    if days:
        n = min(days)
        return "high" if n <= 1 else "medium" if n <= 6 else "low"
    return "medium" if time_cue in ("this_week", "weekend") else "low"


HOUR_RE = re.compile(r"(\d{1,2})(?::(\d{2}))?\s*(am|pm|baje|bje|बजे)", re.I)


def hour_window(hour: int, meridiem: str | None = None) -> str:
    """Hour to window: before 12:00 morning, 12:00-15:59 afternoon, 16:00 on evening."""
    m = (meridiem or "").lower()
    if m == "pm" and hour < 12:
        hour += 12
    elif not m or m in ("baje", "bje", "बजे"):
        if 1 <= hour <= 6:
            hour += 12
    return "morning" if hour < 12 else "afternoon" if hour < 16 else "evening"
