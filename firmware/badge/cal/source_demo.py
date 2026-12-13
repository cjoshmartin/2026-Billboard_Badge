"""Demo task source (D-38): P0's fixture tasks as C-1, moved to land around today.

Until T1 the calendar runs end to end on these. Same shape as C-7:

    from cal import source_demo
    tasks = source_demo.fetch((2027, 3, 4, 12, 0, 3))   # clock.local_now() tuple
    doc = source_demo.tasks_doc(now_local, fetched_at=epoch)
    source_demo.write(now_local, fetched_at=epoch)       # -> /data/tasks.json

The fixture tasks_dec2026.json was made for Saturday 12 December 2026. Every
due date moves by the days between that and today, so overdue, today and later
keep their spacing. Tasks that land after the end of today's month are dropped
(plan 4.3: due this month or overdue); undated tasks are kept.

On the board tools/deploy.py copies the fixtures to /cal/demo/. In the
simulator and on the host they're read from tests/fixtures/.
"""

import json

from cal import contracts as C

DEFAULT_FIXTURE = "tasks_dec2026"
FIXTURE_TODAY = (2026, 12, 12)  # the day the main fixture was drawn for
_DIRS = ("/cal/demo", "/tests/fixtures", "tests/fixtures")


def days_from_civil(y, m, d):
    """Days since 1970-01-01 (proleptic Gregorian)."""
    y -= m <= 2
    era = (y if y >= 0 else y - 399) // 400
    yoe = y - era * 400
    doy = (153 * (m + (-3 if m > 2 else 9)) + 2) // 5 + d - 1
    doe = yoe * 365 + yoe // 4 - yoe // 100 + doy
    return era * 146097 + doe - 719468


def civil_from_days(z):
    z += 719468
    era = (z if z >= 0 else z - 146096) // 146097
    doe = z - era * 146097
    yoe = (doe - doe // 1460 + doe // 36524 - doe // 146096) // 365
    y = yoe + era * 400
    doy = doe - (365 * yoe + yoe // 4 - yoe // 100)
    mp = (5 * doy + 2) // 153
    d = doy - (153 * mp + 2) // 5 + 1
    m = mp + (3 if mp < 10 else -9)
    return (y + (m <= 2), m, d)


def _fixture_paths(name):
    paths = [d + "/" + name + ".json" for d in _DIRS]
    try:  # CPython: next to this package
        import os

        here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        paths.append(os.path.join(here, "tests", "fixtures", name + ".json"))
    except Exception:
        pass
    return paths


def load_fixture(name=DEFAULT_FIXTURE):
    for p in _fixture_paths(name):
        try:
            with open(p) as f:
                return json.load(f)
        except OSError:
            continue
    raise OSError("demo fixture %r not found" % name)


def _today(now):
    """(y, m, d) from a clock.local_now() tuple, or a UTC epoch int."""
    if isinstance(now, int):
        import time

        t = time.gmtime(now)
        return (t[0], t[1], t[2])
    return (now[0], now[1], now[2])


def fetch(now, fixture=DEFAULT_FIXTURE, anchor=None):
    """The fixture's tasks as C-1 task dicts, moved around `now`'s date.

    `anchor` is the date the fixture was drawn for (default: 2026-12-12 for the
    main fixture, else the date of the fixture's fetched_at)."""
    doc = load_fixture(fixture)
    if anchor is None:
        anchor = FIXTURE_TODAY if fixture == DEFAULT_FIXTURE else _today(doc["fetched_at"])
    y, m, d = _today(now)
    shift = days_from_civil(y, m, d) - days_from_civil(*anchor)
    last = C.format_date(y, m, C.days_in_month(y, m))
    out = []
    for t in doc["tasks"]:
        t = dict(t)
        t["items"] = list(t["items"])
        if t["due"] is not None:
            t["due"] = C.format_date(*civil_from_days(days_from_civil(*C.parse_date(t["due"])) + shift))
            if t["due"] > last:
                continue
        out.append(t)
    return C.sort_tasks(out)


def connected():
    return True


def tasks_doc(now, fetched_at, fixture=DEFAULT_FIXTURE):
    return C.validate_tasks(C.make_tasks_doc(fetch(now, fixture), fetched_at))


def write(now, fetched_at, path=C.TASKS_PATH, fixture=DEFAULT_FIXTURE):
    """Write /data/tasks.json from the demo tasks; returns the doc."""
    from cal import config

    doc = tasks_doc(now, fetched_at, fixture)
    config._write_json(path, doc)
    return doc
