"""Contracts between the calendar's tracks (docs/calendar-plan.md section 6).

FROZEN by P0 on 2026-12-12. Only Josh changes this file (phases README, rule 1).
Runs on MicroPython and CPython: no typing, no dataclasses, no datetime.

  C-1  /data/tasks.json       task source -> screens   validate_tasks(), sort_tasks()
  C-2  /data/config.json      cal/config.py            CONFIG_DEFAULTS, validate_config()
  C-3  /data/secrets.json     cal/config.py            SECRETS_DEFAULTS, validate_secrets()
  C-4  screens API (R1)       status dict              STATUS_KEYS, validate_status()
  C-5  Wi-Fi API (W1)         join() reasons           WIFI_REASONS, PORTAL_RESULTS
  C-6  clock and power (S1)   wake reasons, RTC keys   WAKE_REASONS, RTC_KEYS, wake_name()
  C-7  TickTick API (T1)      errors                   AuthError, FetchError
  C-8  /data/weather.json     cal/weather.py (X1)      WEATHER_VERSION, validate_weather(),
                              + config keys city, lat, lon, city_source, temp_unit
                              (added by X1 with Josh's approval, D-43/D-44)
  C-9  /data/events.json      cal/events.py (G1)       EVENTS_VERSION, validate_events(),
                              + C-3 "gcal" (the secret iCal links)
                              (added by G1 for Josh's Google Calendar answers, D-55)
"""

# ---------------------------------------------------------------- files on the badge

DATA_DIR = "/data"
TASKS_PATH = "/data/tasks.json"  # C-1
CONFIG_PATH = "/data/config.json"  # C-2
SECRETS_PATH = "/data/secrets.json"  # C-3
DEV_PATH = "/data/dev.json"  # {"stay_awake": true} keeps the badge at the REPL (plan 9.4)
DEV_WIFI_PATH = "/data/dev_wifi.json"  # P0 Wi-Fi stub's network, never in git
DEV_SKIP_MAIN_PATH = "/data/dev_skip_main"  # tools/badge.py: skip main.py once after its reset
LOG_PATH = "/data/log.txt"  # cal/log.py ring file
LAST_FRAME_PATH = "/data/last_frame.bin"  # R2: the frame on the panel, black then red plane
WEATHER_PATH = "/data/weather.json"  # C-8 (X1)
EVENTS_PATH = "/data/events.json"  # C-9 (G1)

SCREEN_W = 960
SCREEN_H = 672


class ContractError(ValueError):
    """A document doesn't match its contract."""


# ---------------------------------------------------------------- small pure helpers

def _is_int(x):
    return isinstance(x, int) and not isinstance(x, bool)


def _is_str(x):
    return isinstance(x, str)


def _is_num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def is_leap(y):
    return (y % 4 == 0 and y % 100 != 0) or y % 400 == 0


def days_in_month(y, m):
    if m == 2:
        return 29 if is_leap(y) else 28
    return 30 if m in (4, 6, 9, 11) else 31


def parse_date(s):
    """'YYYY-MM-DD' -> (y, m, d), or None if it isn't a real date."""
    if not _is_str(s) or len(s) != 10 or s[4] != "-" or s[7] != "-":
        return None
    try:
        y, m, d = int(s[0:4]), int(s[5:7]), int(s[8:10])
    except ValueError:
        return None
    if not s[0:4].isdigit() or not s[5:7].isdigit() or not s[8:10].isdigit():
        return None
    if y < 1970 or not 1 <= m <= 12 or not 1 <= d <= days_in_month(y, m):
        return None
    return (y, m, d)


def parse_hhmm(s):
    """'HH:MM' 24-hour -> minutes after midnight, or None."""
    if not _is_str(s) or len(s) != 5 or s[2] != ":" or not s[:2].isdigit() or not s[3:].isdigit():
        return None
    h, mi = int(s[:2]), int(s[3:])
    if h > 23 or mi > 59:
        return None
    return h * 60 + mi


def format_date(y, m, d):
    return "%04d-%02d-%02d" % (y, m, d)


# ---------------------------------------------------------------- C-1 /data/tasks.json

TASKS_VERSION = 1
TASKS_MAX = 200
TASK_FIELDS = ("id", "title", "due", "time", "priority", "list", "items")
PRIORITIES = (0, 1, 3, 5)  # TickTick: none, low, medium, high
PRIORITY_HIGH = 5  # drawn with a red "!" (D-7)


def task_sort_key(task):
    """Plan 4.3 order: by due date (so overdue oldest first, then today, then later
    days), undated (ANYTIME) last; within a day priority 5, 3, 1, 0, then time
    with timed tasks before all-day ones, then the source's own order (Python's
    sort is stable, so the source applies TickTick's sortOrder first)."""
    due = task.get("due")
    t = parse_hhmm(task.get("time")) if task.get("time") else None
    return (
        due is None,
        due or "",
        -task.get("priority", 0),
        t is None,
        t if t is not None else 0,
    )


def sort_tasks(tasks):
    """Return a new list in contract order (stable)."""
    return sorted(tasks, key=task_sort_key)


def task_errors(task, where="task"):
    errs = []
    if not isinstance(task, dict):
        return [where + ": not an object"]
    for k in TASK_FIELDS:
        if k not in task:
            errs.append("%s: missing %r" % (where, k))
    for k in task:
        if k not in TASK_FIELDS:
            errs.append("%s: unknown field %r" % (where, k))
    if errs:
        return errs
    if not _is_str(task["id"]) or not task["id"]:
        errs.append(where + ": id must be a non-empty string")
    if not _is_str(task["title"]) or not task["title"].strip():
        errs.append(where + ": title must be a non-empty string")
    if task["due"] is not None and parse_date(task["due"]) is None:
        errs.append("%s: due %r is not YYYY-MM-DD or null" % (where, task["due"]))
    if task["time"] is not None:
        if parse_hhmm(task["time"]) is None:
            errs.append("%s: time %r is not HH:MM (24 h) or null" % (where, task["time"]))
        if task["due"] is None:
            errs.append(where + ": time without a due date")
    if task["priority"] not in PRIORITIES or not _is_int(task["priority"]):
        errs.append("%s: priority %r not in %r" % (where, task["priority"], PRIORITIES))
    if not _is_str(task["list"]):
        errs.append(where + ": list must be a string")
    items = task["items"]
    if not isinstance(items, list) or not all(_is_str(i) and i.strip() for i in items):
        errs.append(where + ": items must be a list of non-empty strings")
    return errs


def tasks_errors(doc):
    """Every way `doc` breaks C-1 (empty list when it's valid)."""
    if not isinstance(doc, dict):
        return ["tasks.json: not an object"]
    errs = []
    for k in doc:
        if k not in ("v", "fetched_at", "tasks"):
            errs.append("tasks.json: unknown field %r" % k)
    if doc.get("v") != TASKS_VERSION:
        errs.append("tasks.json: v must be %d" % TASKS_VERSION)
    fa = doc.get("fetched_at")
    if not _is_int(fa) or fa < 0:
        errs.append("tasks.json: fetched_at must be UTC epoch seconds (int)")
    tasks = doc.get("tasks")
    if not isinstance(tasks, list):
        return errs + ["tasks.json: tasks must be a list"]
    if len(tasks) > TASKS_MAX:
        errs.append("tasks.json: %d tasks, at most %d" % (len(tasks), TASKS_MAX))
    seen = set()
    for i, t in enumerate(tasks):
        e = task_errors(t, "tasks[%d]" % i)
        errs += e
        if not e:
            if t["id"] in seen:
                errs.append("tasks[%d]: duplicate id %r" % (i, t["id"]))
            seen.add(t["id"])
    if not errs:
        for i in range(1, len(tasks)):
            if task_sort_key(tasks[i]) < task_sort_key(tasks[i - 1]):
                errs.append("tasks[%d] (%r) is out of order (plan 4.3)" % (i, tasks[i]["title"]))
                break
    return errs


def validate_tasks(doc):
    """Return doc if it matches C-1, else raise ContractError."""
    errs = tasks_errors(doc)
    if errs:
        raise ContractError("; ".join(errs[:5]) + (" (+%d more)" % (len(errs) - 5) if len(errs) > 5 else ""))
    return doc


def make_tasks_doc(tasks, fetched_at):
    """A C-1 document from task dicts (sorted here)."""
    return {"v": TASKS_VERSION, "fetched_at": int(fetched_at), "tasks": sort_tasks(tasks)}


# ---------------------------------------------------------------- C-2 /data/config.json

CONFIG_VERSION = 1
TASK_SOURCES = ("demo", "ticktick")
CONFIG_DEFAULTS = {
    "v": 1,
    "tz_name": "America/New_York",
    "tz_posix": "EST5EDT,M3.2.0,M11.1.0",
    "wake_times": ["00:05", "07:00", "12:00", "18:00"],  # D-9, local time
    "week_start": 0,  # 0 = Monday (D-6), as MicroPython's localtime() weekday
    "clock_24h": False,  # D-6: 12-hour
    "low_battery_pct": 10,  # D-31
    "task_source": "demo",  # "ticktick" once T1 lands (D-38)
    # C-8 (X1, D-43/D-44): where the weather is for, and its unit
    "city": None,  # "Perth": the IP guess or what Josh typed; None = not known yet
    "lat": None,  # degrees, None until the city is looked up
    "lon": None,
    "city_source": None,  # "ip" (guessed from the public IP) or "typed" (setup page; never overwritten)
    "temp_unit": "F",  # "F" (default) or "C"
}
TEMP_UNITS = ("F", "C")
CITY_SOURCES = ("ip", "typed")
CITY_MAX = 64


def config_errors(cfg):
    if not isinstance(cfg, dict):
        return ["config.json: not an object"]
    errs = []
    for k in CONFIG_DEFAULTS:
        if k not in cfg:
            errs.append("config.json: missing %r" % k)
    if errs:
        return errs
    if cfg["v"] != CONFIG_VERSION:
        errs.append("config.json: v must be %d" % CONFIG_VERSION)
    if not _is_str(cfg["tz_name"]) or not cfg["tz_name"]:
        errs.append("config.json: tz_name must be an IANA name")
    if not _is_str(cfg["tz_posix"]) or not cfg["tz_posix"]:
        errs.append("config.json: tz_posix must be a POSIX TZ rule")
    wt = cfg["wake_times"]
    mins = [parse_hhmm(w) for w in wt] if isinstance(wt, list) else [None]
    if not wt or None in mins or mins != sorted(set(mins)):
        errs.append("config.json: wake_times must be sorted, distinct HH:MM strings")
    if not _is_int(cfg["week_start"]) or not 0 <= cfg["week_start"] <= 6:
        errs.append("config.json: week_start must be 0 (Monday) .. 6 (Sunday)")
    if not isinstance(cfg["clock_24h"], bool):
        errs.append("config.json: clock_24h must be true or false")
    if not _is_int(cfg["low_battery_pct"]) or not 0 <= cfg["low_battery_pct"] <= 100:
        errs.append("config.json: low_battery_pct must be 0..100")
    if cfg["task_source"] not in TASK_SOURCES:
        errs.append("config.json: task_source must be one of %r" % (TASK_SOURCES,))
    city = cfg["city"]
    if city is not None and (not _is_str(city) or not city.strip() or len(city) > CITY_MAX):
        errs.append("config.json: city must be a name (1..%d characters) or null" % CITY_MAX)
    for k, lim in (("lat", 90), ("lon", 180)):
        x = cfg[k]
        if x is not None and (not _is_num(x) or not -lim <= x <= lim):
            errs.append("config.json: %s must be -%d..%d or null" % (k, lim, lim))
    if cfg["city_source"] is not None and cfg["city_source"] not in CITY_SOURCES:
        errs.append("config.json: city_source must be one of %r or null" % (CITY_SOURCES,))
    if cfg["temp_unit"] not in TEMP_UNITS:
        errs.append("config.json: temp_unit must be one of %r" % (TEMP_UNITS,))
    return errs


def validate_config(cfg):
    errs = config_errors(cfg)
    if errs:
        raise ContractError("; ".join(errs))
    return cfg


# ---------------------------------------------------------------- C-3 /data/secrets.json

SECRETS_VERSION = 1
AP_PASSWORD_DIGITS = 8  # D-12
SECRETS_DEFAULTS = {
    "v": 1,
    "wifi": [],  # [{"ssid": "...", "psk": "..."}], newest first (W1)
    "ap_password": None,  # 8 random digits, made on first boot (config.ensure_ap_password)
    "ticktick": {},  # {} = not connected; else TICKTICK_FIELDS (T0, D-45)
    # "gcal" (G1, D-55, optional): {"urls": [secret iCal link, ...], "saved_at": epoch|null}
}

# C-3's "ticktick" object (T0, D-45: option A, a read-only OAuth token made on the Mac).
# access_token: opaque string; scope: what TickTick granted ("tasks:read");
# obtained_at / expires_at: UTC epoch seconds (expires_in was 180 days; no refresh token).
TICKTICK_FIELDS = ("access_token", "scope", "obtained_at", "expires_at")
TICKTICK_SCOPE = "tasks:read"


def ticktick_errors(tt):
    """Type checks for the fields that are present (lenient: other fields are kept,
    and a missing access_token just means "not connected": see ticktick_connected)."""
    if not isinstance(tt, dict):
        return ["secrets.json: ticktick must be an object"]
    errs = []
    if "access_token" in tt and not _is_str(tt["access_token"]):
        errs.append("secrets.json: ticktick.access_token must be a string")
    if not _is_str(tt.get("scope", "")):
        errs.append("secrets.json: ticktick.scope must be a string")
    for k in ("obtained_at", "expires_at"):
        if tt.get(k) is not None and not _is_int(tt.get(k)):
            errs.append("secrets.json: ticktick.%s must be an int (UTC epoch) or null" % k)
    return errs


def ticktick_connected(tt):
    """True when C-3 holds a token (it may still be expired or revoked: a 401 says so)."""
    return isinstance(tt, dict) and _is_str(tt.get("access_token")) and bool(tt["access_token"])


def secrets_errors(sec):
    if not isinstance(sec, dict):
        return ["secrets.json: not an object"]
    errs = []
    if sec.get("v") != SECRETS_VERSION:
        errs.append("secrets.json: v must be %d" % SECRETS_VERSION)
    wifi = sec.get("wifi", [])
    if not isinstance(wifi, list):
        errs.append("secrets.json: wifi must be a list")
    else:
        for i, n in enumerate(wifi):
            if not isinstance(n, dict) or not _is_str(n.get("ssid")) or not n.get("ssid") \
                    or not _is_str(n.get("psk", "")):
                errs.append("secrets.json: wifi[%d] needs a non-empty ssid and a psk string" % i)
            elif not 1 <= len(n["ssid"].encode()) <= 32:
                errs.append("secrets.json: wifi[%d] ssid longer than 32 bytes" % i)
    ap = sec.get("ap_password")
    if ap is not None and (not _is_str(ap) or len(ap) != AP_PASSWORD_DIGITS or not ap.isdigit()):
        errs.append("secrets.json: ap_password must be %d digits" % AP_PASSWORD_DIGITS)
    errs.extend(ticktick_errors(sec.get("ticktick", {})))
    if "gcal" in sec:
        errs.extend(gcal_errors(sec["gcal"]))
    return errs


# C-3's optional "gcal" object (G1, D-55): Google Calendar's "Secret address in
# iCal format" links (https://calendar.google.com/calendar/ical/<id>/private-<key>/basic.ics),
# 1 to GCAL_MAX_LINKS of them, and when they were saved. Credentials: never logged.
GCAL_MAX_LINKS = 3


def gcal_errors(g):
    if not isinstance(g, dict):
        return ["secrets.json: gcal must be an object"]
    errs = []
    urls = g.get("urls", [])
    if not isinstance(urls, list) or len(urls) > GCAL_MAX_LINKS or \
            not all(_is_str(u) and u.startswith("https://") and len(u) <= 400 for u in urls):
        errs.append("secrets.json: gcal.urls must be 0..%d https links" % GCAL_MAX_LINKS)
    if g.get("saved_at") is not None and not _is_int(g.get("saved_at")):
        errs.append("secrets.json: gcal.saved_at must be an int (UTC epoch) or null")
    return errs


def gcal_connected(g):
    return isinstance(g, dict) and not gcal_errors(g) and bool(g.get("urls"))


def validate_secrets(sec):
    errs = secrets_errors(sec)
    if errs:
        raise ContractError("; ".join(errs))  # never includes the values themselves
    return sec


# ---------------------------------------------------------------- C-4 screens (R1)

SCREEN_FUNCTIONS = ("calendar", "wifi_setup", "connect_ticktick", "low_battery")
STATUS_KEYS = ("offline_since", "battery_pct", "updated_at", "next_wake", "changed_at")


def status_errors(status):
    if not isinstance(status, dict):
        return ["status: not an object"]
    errs = []
    for k in STATUS_KEYS:
        if k not in status:
            errs.append("status: missing %r" % k)
    if errs:
        return errs
    for k in ("offline_since", "changed_at"):
        if status[k] is not None and not _is_int(status[k]):
            errs.append("status: %s must be epoch seconds or null" % k)
    if not _is_int(status["updated_at"]):
        errs.append("status: updated_at must be epoch seconds")
    bp = status["battery_pct"]
    if bp is not None and (not _is_int(bp) or not 0 <= bp <= 100):
        errs.append("status: battery_pct must be 0..100 or null")
    if parse_hhmm(status["next_wake"]) is None:
        errs.append("status: next_wake must be HH:MM")
    return errs


def validate_status(status):
    errs = status_errors(status)
    if errs:
        raise ContractError("; ".join(errs))
    return status


# ---------------------------------------------------------------- C-5 Wi-Fi (W1)

WIFI_REASONS = (
    "ok",
    "wrong_password",
    "not_found",
    "timeout",
    "no_ip",
    "no_saved_network",  # nothing to join: setup is needed
)
PORTAL_RESULTS = ("joined", "timeout")
JOIN_TIMEOUT_S = 20
PORTAL_TIMEOUT_S = 600

# ---------------------------------------------------------------- C-6 clock and power (S1)

WAKE_REASONS = ("timer", "button", "reset", "power_on")
RTC_KEYS = ("failed_wakes", "render_hash", "low_batt_shown")
FAILED_WAKES_FOR_SETUP = 3  # D-11
UPDATE_BUTTON_GPIO = 15  # SW6, wakes the chip (D-33)
SETUP_BUTTON_GPIO = 39  # User A, read once in boot.py (D-19). Never read GPIO16 (User B is broken).

# machine.reset_cause() and machine.wake_reason() values on the esp32 port
_PWRON_RESET, _HARD_RESET, _WDT_RESET, _DEEPSLEEP_RESET, _SOFT_RESET = 1, 2, 3, 4, 5
_EXT0_WAKE, _EXT1_WAKE, _TIMER_WAKE = 2, 3, 4


def wake_name(reset_cause, wake_reason):
    """machine.reset_cause() and machine.wake_reason() -> one of WAKE_REASONS.

    On the ESP32-S3 the RESET button (EN pin) reports a power-on reset."""
    if reset_cause == _DEEPSLEEP_RESET:
        if wake_reason == _TIMER_WAKE:
            return "timer"
        if wake_reason in (_EXT0_WAKE, _EXT1_WAKE):
            return "button"
        return "reset"
    if reset_cause == _PWRON_RESET:
        return "power_on"
    return "reset"


# ---------------------------------------------------------------- C-8 /data/weather.json (X1)

WEATHER_VERSION = 1
WEATHER_FIELDS = ("v", "fetched_at", "city", "unit", "now", "code", "high", "low")
TEMP_RANGE = (-150, 150)  # whole degrees, either unit


def weather_errors(doc):
    """Every way `doc` breaks C-8: {"v":1, "fetched_at": epoch, "city": "Perth",
    "unit": "F", "now": 88, "code": 2, "high": 91, "low": 79}. Temperatures are
    whole degrees in `unit`; code is the WMO weather code (Open-Meteo)."""
    if not isinstance(doc, dict):
        return ["weather.json: not an object"]
    errs = []
    for k in WEATHER_FIELDS:
        if k not in doc:
            errs.append("weather.json: missing %r" % k)
    for k in doc:
        if k not in WEATHER_FIELDS:
            errs.append("weather.json: unknown field %r" % k)
    if errs:
        return errs
    if doc["v"] != WEATHER_VERSION:
        errs.append("weather.json: v must be %d" % WEATHER_VERSION)
    if not _is_int(doc["fetched_at"]) or doc["fetched_at"] < 0:
        errs.append("weather.json: fetched_at must be UTC epoch seconds (int)")
    if not _is_str(doc["city"]) or not doc["city"].strip() or len(doc["city"]) > CITY_MAX:
        errs.append("weather.json: city must be a non-empty name")
    if doc["unit"] not in TEMP_UNITS:
        errs.append("weather.json: unit must be one of %r" % (TEMP_UNITS,))
    for k in ("now", "high", "low"):
        if not _is_int(doc[k]) or not TEMP_RANGE[0] <= doc[k] <= TEMP_RANGE[1]:
            errs.append("weather.json: %s must be whole degrees" % k)
    if not _is_int(doc["code"]) or not 0 <= doc["code"] <= 99:
        errs.append("weather.json: code must be a WMO weather code (0..99)")
    return errs


def validate_weather(doc):
    errs = weather_errors(doc)
    if errs:
        raise ContractError("; ".join(errs))
    return doc


# ---------------------------------------------------------------- C-9 /data/events.json (G1)

EVENTS_VERSION = 1
EVENTS_MAX = 40
EVENT_TITLE_MAX = 80
EVENT_FIELDS = ("id", "title", "start", "end", "cal")


def event_errors(e, where="event"):
    if not isinstance(e, dict):
        return [where + ": not an object"]
    errs = []
    for k in EVENT_FIELDS:
        if k not in e:
            errs.append("%s: missing %r" % (where, k))
    for k in e:
        if k not in EVENT_FIELDS:
            errs.append("%s: unknown field %r" % (where, k))
    if errs:
        return errs
    if not _is_str(e["id"]) or not e["id"]:
        errs.append(where + ": id must be a non-empty string")
    if not _is_str(e["title"]) or not e["title"].strip() or len(e["title"]) > EVENT_TITLE_MAX:
        errs.append("%s: title must be 1..%d characters" % (where, EVENT_TITLE_MAX))
    s, t = parse_date(e["start"]), parse_date(e["end"])
    if s is None or t is None:
        errs.append(where + ": start and end must be YYYY-MM-DD")
    elif e["end"] <= e["start"]:
        errs.append(where + ": end (inclusive) must be after start: 2+ days")
    if not _is_int(e["cal"]) or not 0 <= e["cal"] < GCAL_MAX_LINKS:
        errs.append("%s: cal must be 0..%d" % (where, GCAL_MAX_LINKS - 1))
    return errs


def events_errors(doc):
    """Every way `doc` breaks C-9: {"v": 1, "fetched_at": epoch, "from": "2026-12-01",
    "to": "2027-01-31", "events": [{"id", "title", "start", "end", "cal"}]}.
    `start`/`end` are the first and LAST day (inclusive; iCal's DTEND minus a
    day), floating local dates; `from`/`to` the window the feed was read for;
    sorted by start, longer first, then title; at most EVENTS_MAX."""
    if not isinstance(doc, dict):
        return ["events.json: not an object"]
    errs = []
    for k in ("v", "fetched_at", "from", "to", "events"):
        if k not in doc:
            errs.append("events.json: missing %r" % k)
    for k in doc:
        if k not in ("v", "fetched_at", "from", "to", "events"):
            errs.append("events.json: unknown field %r" % k)
    if errs:
        return errs
    if doc["v"] != EVENTS_VERSION:
        errs.append("events.json: v must be %d" % EVENTS_VERSION)
    if not _is_int(doc["fetched_at"]) or doc["fetched_at"] < 0:
        errs.append("events.json: fetched_at must be UTC epoch seconds (int)")
    if parse_date(doc["from"]) is None or parse_date(doc["to"]) is None or doc["to"] < doc["from"]:
        errs.append("events.json: from/to must be YYYY-MM-DD, from <= to")
    evs = doc["events"]
    if not isinstance(evs, list):
        return errs + ["events.json: events must be a list"]
    if len(evs) > EVENTS_MAX:
        errs.append("events.json: %d events, at most %d" % (len(evs), EVENTS_MAX))
    for i, e in enumerate(evs):
        errs += event_errors(e, "events[%d]" % i)
    if not errs:
        for i in range(1, len(evs)):
            a, b = evs[i - 1], evs[i]
            if b["start"] < a["start"]:
                errs.append("events[%d] is out of order (by start)" % i)
                break
    return errs


def validate_events(doc):
    errs = events_errors(doc)
    if errs:
        raise ContractError("; ".join(errs[:5]))
    return doc


# ---------------------------------------------------------------- C-7 TickTick (T1)


class AuthError(Exception):
    """The TickTick token is missing, expired or refused: show the connect screen."""


class FetchError(Exception):
    """The fetch failed for another reason (network, server, parse): keep the saved list."""
