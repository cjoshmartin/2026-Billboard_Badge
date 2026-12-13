"""Date rules for the spike: TickTick's date strings and plan §4.3's "what shows".

TickTick writes dates as ``yyyy-MM-dd'T'HH:mm:ssZ`` (docs), and some responses
add milliseconds (``2026-03-05T00:00:00.000+0000``). All-day dates are converted
with the **task's** zone, timed ones with the user's zone (plan §4.3, Q-6).
"""

from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo


def to_tt(dt):
    """Aware datetime -> TickTick's UTC string."""
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S+0000")


def parse_tt(s):
    if not s:
        return None
    s = s.strip()
    for fmt in ("%Y-%m-%dT%H:%M:%S.%f%z", "%Y-%m-%dT%H:%M:%S%z"):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            pass
    raise ValueError("unknown TickTick date %r" % s)


def local_midnight(d, tz):
    return datetime.combine(d, time(0, 0), tzinfo=ZoneInfo(tz))


def month_end(d):
    first_next = (d.replace(day=28) + timedelta(days=4)).replace(day=1)
    return first_next - timedelta(days=1)


def month_start(d):
    return d.replace(day=1)


def end_of_day(d, tz):
    return datetime.combine(d, time(23, 59, 59), tzinfo=ZoneInfo(tz))


def task_local_due(task, user_tz):
    """(date, "HH:MM" or None) after plan §4.3, or (None, None) when undated.

    Uses ``dueDate``, falling back to ``startDate`` (what to do with a task that
    has only a start date is one of the things Q-3/Q-8 check).
    """
    raw = task.get("dueDate") or task.get("startDate")
    dt = parse_tt(raw)
    if dt is None:
        return None, None
    if task.get("isAllDay"):
        zone = task.get("timeZone") or user_tz
        return dt.astimezone(ZoneInfo(zone)).date(), None
    loc = dt.astimezone(ZoneInfo(user_tz))
    return loc.date(), loc.strftime("%H:%M")


def shows(task, today, user_tz):
    """Plan §4.3 / D-3, D-4, D-26: "dated", "anytime" or None (hidden)."""
    if task.get("status", 0) != 0:
        return None
    if task.get("kind") == "NOTE":
        return None
    due, _ = task_local_due(task, user_tz)
    if due is None:
        return "anytime"
    return "dated" if due <= month_end(today) else None


def today_in(tz, now=None):
    now = now or datetime.now(timezone.utc)
    return now.astimezone(ZoneInfo(tz)).date()


def parse_date(s):
    return date.fromisoformat(s) if s else None
