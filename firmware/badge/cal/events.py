"""Multi-day events from Google Calendar (G1, D-55): contract C-9.

Josh's answers (2026-12-15): Google Calendar's "Secret address in iCal format"
(a private read-only .ics link, no sign-in on the badge), only **all-day events
of 2 or more days** (DTSTART;VALUE=DATE, DTEND exclusive), drawn as red bars
across the month grid. Timed and single-day events are ignored.

    from cal import events
    events.connected() -> bool                   a link is saved (C-3 "gcal")
    events.update(today, now_epoch) -> result    the wake's step; never raises
    events.load_events() -> C-9 doc or None
    events.for_month(doc, y, m) -> [event]       what the grid draws
    events.demo_events(today) -> [event]         demo mode's sample (D-54)

The feed holds the calendar's whole history (Josh's: 1.18 MB, 1 591 events
since 1970), so the badge asks Google for only this month and the next
(`start-min`/`start-max`, Google's old GData parameters: 4..36 KB), and the
reply is streamed in any case: read over
verified TLS (Google Trust Services roots), gunzipped as it arrives when the
build has `deflate` (Google sends ~4-10x less), split into lines, unfolded
(RFC 5545 3.1), and only the few properties needed are kept, only inside
VEVENTs. Events that don't touch the window (this month and the next) are
dropped as they are read, and at most MAX_EVENTS are kept.

Recurrence (RRULE) on a multi-day all-day event: FREQ DAILY, WEEKLY (BYDAY
without numbers), MONTHLY and YEARLY (on DTSTART's day), with INTERVAL, COUNT,
UNTIL and EXDATE; a moved or cancelled instance (RECURRENCE-ID) replaces the
one it overrides. Anything else (BYSETPOS, "2nd Monday", BYWEEKNO...) is
skipped and counted. STATUS:CANCELLED events are skipped. All-day dates are
floating: they are used as they are, against the badge's local date.

Ceilings: MAX_BYTES (decompressed) and MAX_S per wake. A feed that passes one,
or any failure, keeps the last good events (C-9 file untouched for that link)
and is logged; it never fails the wake or turns the LEDs red (main.py).

The link is a credential: it's add_secret()'d, never logged or put in an
exception, and only its host is ever shown.
"""

import time

from cal import contracts as C
from cal import log

HOST = "calendar.google.com"
LINK_HOSTS = (HOST, "www.google.com")
PORT = 443
CA_FILES = ("gts_r4.der", "gts_r1.der")  # GTS Root R4 (ECDSA, what Google serves now), R1 (RSA); to 2036
USER_AGENT = "badge-calendar/1"

MAX_EVENTS = C.EVENTS_MAX  # kept in events.json
MAX_CANDIDATES = 200  # kept while parsing, before the sort
MAX_OVERRIDES = 400  # RECURRENCE-IDs remembered while parsing
MAX_LINE = 4096  # a wanted logical line is cut here (a SUMMARY or EXDATE list)
MAX_PHYS = 16384  # a physical line without a newline this long: not an .ics
MAX_BYTES = 4 * 1024 * 1024  # decompressed feed bytes per link
MAX_S = 60  # seconds for all links together (the watchdog allows 180 s a step)
TIMEOUT_S = 15  # per socket operation
READ = 2048
MAX_STEPS = 5000  # RRULE expansion steps per event

WANTED = ("UID", "SUMMARY", "DTSTART", "DTEND", "DURATION", "RRULE", "EXDATE", "STATUS", "RECURRENCE-ID")
WANTED_B = set(w.encode() for w in WANTED)

last = {}  # what the last update did (logged; read by board checks)


class TooBig(C.FetchError):
    """The feed passed MAX_BYTES or MAX_S."""


# ---------------------------------------------------------------- dates as day numbers


def days_from_civil(y, m, d):
    y -= m <= 2
    era = (y if y >= 0 else y - 399) // 400
    yoe = y - era * 400
    doy = (153 * (m + (-3 if m > 2 else 9)) + 2) // 5 + d - 1
    return era * 146097 + yoe * 365 + yoe // 4 - yoe // 100 + doy - 719468


def civil_from_days(z):
    z += 719468
    era = (z if z >= 0 else z - 146096) // 146097
    doe = z - era * 146097
    yoe = (doe - doe // 1460 + doe // 36524 - doe // 146096) // 365
    doy = doe - (365 * yoe + yoe // 4 - yoe // 100)
    mp = (5 * doy + 2) // 153
    d = doy - (153 * mp + 2) // 5 + 1
    m = mp + (3 if mp < 10 else -9)
    return (yoe + era * 400 + (m <= 2), m, d)


def parse_ymd(s):
    """'YYYYMMDD...' -> day number, or None."""
    if len(s) < 8 or not s[:8].isdigit():
        return None
    y, m, d = int(s[0:4]), int(s[4:6]), int(s[6:8])
    if y < 1900 or not 1 <= m <= 12 or not 1 <= d <= C.days_in_month(y, m):
        return None
    return days_from_civil(y, m, d)


def iso(n):
    return C.format_date(*civil_from_days(n))


def from_iso(s):
    t = C.parse_date(s)
    return days_from_civil(*t) if t else None


def weekday(n):
    """0 = Monday."""
    return (n + 3) % 7


def window(today):
    """(first, last) day numbers the badge keeps: this month and the next, so
    an offline wake on the 1st still has the new month's events."""
    y, m = today[0], today[1]
    ny, nm = (y + 1, 1) if m == 12 else (y, m + 1)
    return days_from_civil(y, m, 1), days_from_civil(ny, nm, C.days_in_month(ny, nm))


# ---------------------------------------------------------------- text


def unescape(s):
    """RFC 5545 TEXT: \\n \\N -> space, \\, \\; \\\\ -> the character."""
    if "\\" not in s:
        return s
    out = []
    i = 0
    n = len(s)
    while i < n:
        ch = s[i]
        if ch == "\\" and i + 1 < n:
            nx = s[i + 1]
            out.append(" " if nx in "nN" else nx)
            i += 2
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def _text(b):
    try:
        return bytes(b).decode("utf-8")
    except Exception:  # a broken sequence (MicroPython has no errors="replace")
        return "".join(chr(c) if c < 128 else "?" for c in bytes(b))


def clean_title(s):
    s = " ".join(unescape(s).split())
    if len(s) > C.EVENT_TITLE_MAX:
        s = s[:C.EVENT_TITLE_MAX].rstrip()
    return s or "Event"


def split_prop(line):
    """b'NAME;P=1;Q="a:b":value' -> ('NAME', 'P=1;Q="a:b"', b'value'); the first
    ':' outside quotes ends the parameters."""
    q = False
    for i in range(len(line)):
        c = line[i]
        if c == 34:  # "
            q = not q
        elif c == 58 and not q:  # :
            head = _text(line[:i])
            k = head.find(";")
            if k < 0:
                return head.upper(), "", line[i + 1:]
            return head[:k].upper(), head[k + 1:].upper(), line[i + 1:]
    return None, None, None


def dur_days(v):
    """DURATION 'P3D', 'P1W', 'P1WT0H' -> whole days (0 when not whole days)."""
    v = v.strip().upper()
    if not v.startswith("P") or v.startswith("-"):
        return 0
    v = v[1:]
    tpart = ""
    if "T" in v:
        v, tpart = v.split("T", 1)
    n = 0
    num = ""
    for ch in v:
        if ch.isdigit():
            num += ch
        elif ch in "WD" and num:
            n += int(num) * (7 if ch == "W" else 1)
            num = ""
        else:
            return 0
    for ch in tpart:
        if ch.isdigit() and ch != "0":
            return 0  # a part-day duration: not an all-day span
    return n


# ---------------------------------------------------------------- recurrence


class Unsupported(Exception):
    pass


WD_CODES = ("MO", "TU", "WE", "TH", "FR", "SA", "SU")


def parse_rrule(v, start):
    """'FREQ=YEARLY;COUNT=3' -> dict, raising Unsupported for what we don't
    expand. `start` is DTSTART's day number."""
    r = {"freq": None, "interval": 1, "count": None, "until": None, "byday": None}
    y, m, d = civil_from_days(start)
    for part in v.split(";"):
        if "=" not in part:
            continue
        k, val = part.split("=", 1)
        k = k.strip().upper()
        val = val.strip().upper()
        if k == "FREQ":
            if val not in ("DAILY", "WEEKLY", "MONTHLY", "YEARLY"):
                raise Unsupported("FREQ=" + val)
            r["freq"] = val
        elif k == "INTERVAL":
            if not val.isdigit() or int(val) < 1:
                raise Unsupported("INTERVAL")
            r["interval"] = int(val)
        elif k == "COUNT":
            if not val.isdigit():
                raise Unsupported("COUNT")
            r["count"] = int(val)
        elif k == "UNTIL":
            u = parse_ymd(val)
            if u is None:
                raise Unsupported("UNTIL")
            r["until"] = u
        elif k == "WKST":
            pass
        elif k == "BYDAY":
            days = []
            for code in val.split(","):
                if code not in WD_CODES:
                    raise Unsupported("BYDAY=" + val)  # "2MO", "-1FR": not for now
                days.append(WD_CODES.index(code))
            r["byday"] = sorted(set(days))
        elif k == "BYMONTH":
            if val != str(m):
                raise Unsupported("BYMONTH")
        elif k == "BYMONTHDAY":
            if val != str(d):
                raise Unsupported("BYMONTHDAY")
        else:
            raise Unsupported(k)
    if not r["freq"]:
        raise Unsupported("no FREQ")
    if r["byday"] is not None:
        if r["freq"] != "WEEKLY":
            if r["freq"] == "DAILY" and r["byday"] == list(range(7)):
                r["byday"] = None
            else:
                raise Unsupported("BYDAY with " + r["freq"])
        elif r["byday"] == [weekday(start)]:
            r["byday"] = None
    return r


def occurrences(r, start, length, lo, hi):
    """Start days of the occurrences that overlap [lo, hi] (inclusive), in
    order. DTSTART is the first occurrence (RFC 5545 3.8.5.3)."""
    freq, iv, count, until = r["freq"], r["interval"], r["count"], r["until"]
    out = []
    n = 0  # occurrences counted (for COUNT)
    steps = 0

    def take(s):
        if s + length - 1 >= lo and s <= hi:
            out.append(s)

    if freq in ("DAILY", "WEEKLY") and not r["byday"]:
        step = iv * (7 if freq == "WEEKLY" else 1)
        k = 0
        if count is None and lo - length > start:
            k = (lo - length - start) // step  # jump over the past
        while True:
            s = start + k * step
            if s > hi or (until is not None and s > until) or (count is not None and k >= count):
                break
            take(s)
            k += 1
            steps += 1
            if steps > MAX_STEPS:
                break
        return out
    if freq == "WEEKLY":  # BYDAY: those weekdays of every interval-th week
        wk0 = start - weekday(start)
        k = 0
        if count is None and lo - length > start:
            k = max(0, (lo - length - wk0) // (7 * iv) - 1)
        while True:
            wk = wk0 + k * 7 * iv
            if wk > hi or (until is not None and wk > until):
                break
            for wd in r["byday"]:
                s = wk + wd
                if s < start:
                    continue
                if (until is not None and s > until) or (count is not None and n >= count) or s > hi:
                    return out
                n += 1
                take(s)
            k += 1
            steps += 1
            if steps > MAX_STEPS:
                break
        return out
    # MONTHLY, YEARLY: on DTSTART's day; months without it are skipped (and not counted)
    y, m, d = civil_from_days(start)
    k = 0
    while True:
        if freq == "YEARLY":
            yy, mm = y + k * iv, m
        else:
            t = (m - 1) + k * iv
            yy, mm = y + t // 12, t % 12 + 1
        k += 1
        steps += 1
        if steps > MAX_STEPS:
            break
        if d > C.days_in_month(yy, mm):
            continue
        s = days_from_civil(yy, mm, d)
        if s > hi or (until is not None and s > until) or (count is not None and n >= count):
            break
        n += 1
        take(s)
    return out


# ---------------------------------------------------------------- the streaming parser


def short_id(uid, start):
    import hashlib
    import binascii

    h = hashlib.sha256(("%s|%d" % (uid, start)).encode())
    return binascii.hexlify(h.digest()[:6]).decode()


class Parser:
    """Feed it the .ics bytes as they arrive; close() -> C-9 event dicts that
    touch [lo, hi] (day numbers), sorted, at most MAX_EVENTS."""

    def __init__(self, lo, hi, cal=0):
        self.lo, self.hi, self.cal = lo, hi, cal
        self._rest = b""
        self._cur = None  # the wanted logical line being unfolded (bytearray), or None
        self._skip = False
        self._depth = 0  # 0 outside a VEVENT, 1 inside, >1 inside a component in it (VALARM)
        self._ev = None
        self.cands = []  # (start, length, title, uid, master)
        self.overrides = set()  # (uid, day) of moved/cancelled instances
        self.seen = 0
        self.bytes = 0
        self.counts = {"timed": 0, "single_day": 0, "multi_day": 0, "cancelled": 0, "recurring": 0,
                       "rrule_skipped": 0, "outside": 0, "dropped": 0}
        self.lines = 0
        self.vcal = False

    # -- lines
    def feed(self, data):
        self.bytes += len(data)
        if self._rest:
            data = self._rest + data
        lines = data.split(b"\n")
        self._rest = lines.pop()
        if len(self._rest) > MAX_PHYS:
            raise C.FetchError("not an iCal feed (a line without an end)")
        phys = self._physical
        for ln in lines:
            if ln and ln[-1] == 13:
                ln = ln[:-1]
            phys(ln)

    def _physical(self, ln):
        # the hot path (every line of the feed): C-level bytes ops only
        self.lines += 1
        if not ln:
            return
        c0 = ln[0]
        if c0 == 32 or c0 == 9:  # a folded continuation
            cur = self._cur
            if cur is not None and len(cur) < MAX_LINE:
                cur.extend(ln[1:MAX_LINE - len(cur) + 1])
            return
        if self._cur is not None:
            cur = self._cur
            self._cur = None
            self._logical(cur)
        if c0 == 66 or c0 == 69:  # B, E: BEGIN / END
            if ln.startswith(b"BEGIN:") or ln.startswith(b"END:"):
                self._cur = bytearray(ln[:MAX_LINE])
                return
        if self._depth != 1:
            return
        a = ln.find(b":")
        b = ln.find(b";", 0, a if a >= 0 else len(ln))
        end = b if b >= 0 else a
        if end > 0 and ln[:end].upper() in WANTED_B:
            self._cur = bytearray(ln[:MAX_LINE])

    def _logical(self, line):
        name, params, value = split_prop(line)
        if name is None:
            return
        if name == "BEGIN":
            v = value.strip().upper()
            if v == b"VCALENDAR":
                self.vcal = True
            elif self._depth:
                self._depth += 1
            elif v == b"VEVENT":
                self._depth = 1
                self._ev = {}
            return
        if name == "END":
            if self._depth > 1:
                self._depth -= 1
            elif self._depth == 1 and value.strip().upper() == b"VEVENT":
                self._depth = 0
                ev, self._ev = self._ev, None
                self.seen += 1
                self._event(ev)
            return
        if self._depth != 1:
            return
        ev = self._ev
        if name == "EXDATE":
            ex = ev.setdefault("EXDATE", [])
            for part in _text(value).split(","):
                d = parse_ymd(part.strip())
                if d is not None and len(ex) < 200:
                    ex.append(d)
        elif name in ("DTSTART", "DTEND", "RECURRENCE-ID"):
            ev[name] = (params, _text(value).strip())
        else:
            ev[name] = _text(value)

    # -- one VEVENT
    def _event(self, ev):
        c = self.counts
        uid = (ev.get("UID") or "").strip()
        rid = ev.get("RECURRENCE-ID")
        if rid and uid and len(self.overrides) < MAX_OVERRIDES:
            d = parse_ymd(rid[1])
            if d is not None:
                self.overrides.add((uid, d))
        if (ev.get("STATUS") or "").strip().upper() == "CANCELLED":
            c["cancelled"] += 1
            return
        ds = ev.get("DTSTART")
        if not ds:
            return
        params, v = ds
        allday = ("VALUE=DATE" in params and "VALUE=DATE-TIME" not in params) or (len(v) == 8 and v.isdigit())
        start = parse_ymd(v) if allday else None
        if start is None:
            c["timed"] += 1
            return
        de = ev.get("DTEND")
        if de:
            end = parse_ymd(de[1])
            if end is None or len(de[1]) != 8:
                c["timed"] += 1  # an all-day start with a timed end: not an all-day span
                return
        elif ev.get("DURATION"):
            end = start + dur_days(ev["DURATION"])
        else:
            end = start + 1  # RFC 5545: a date DTSTART alone is one day
        length = end - start  # DTEND is exclusive
        if length < 2:
            c["single_day"] += 1
            return
        c["multi_day"] += 1
        title = clean_title(ev.get("SUMMARY") or "")
        rr = ev.get("RRULE")
        if rr and not rid:
            c["recurring"] += 1
            try:
                r = parse_rrule(rr.strip(), start)
            except Unsupported as e:
                c["rrule_skipped"] += 1
                log.info("events", "repeat rule skipped", why=str(e)[:40])
                return
            ex = ev.get("EXDATE") or ()
            got = False
            for s in occurrences(r, start, length, self.lo, self.hi):
                if s not in ex:
                    self._keep(s, length, title, uid, True)
                    got = True
            if not got:
                c["outside"] += 1
            return
        if start + length - 1 < self.lo or start > self.hi:
            c["outside"] += 1
            return
        self._keep(start, length, title, uid, False)

    def _keep(self, start, length, title, uid, master):
        if len(self.cands) >= MAX_CANDIDATES:
            self.counts["dropped"] += 1
            return
        self.cands.append((start, length, title, uid, master))

    def close(self):
        if self._rest:
            ln, self._rest = self._rest, b""
            if ln[-1:] == b"\r":
                ln = ln[:-1]
            self._physical(ln)
        if self._cur is not None:
            cur, self._cur = self._cur, None
            self._logical(cur)
        if not self.vcal:
            raise C.FetchError("not an iCal feed")
        keep = [x for x in self.cands if not (x[4] and (x[3], x[0]) in self.overrides)]
        return finish([{"id": short_id(uid, s), "title": t, "start": iso(s), "end": iso(s + n - 1),
                        "cal": self.cal} for s, n, t, uid, _ in keep])

    def stats(self):
        out = dict(self.counts)
        out.update(vevents=self.seen, kept=len(self.cands), bytes=self.bytes, lines=self.lines)
        return out


def sort_key(e):
    """By start, the longer first, then the title (C-9 order)."""
    return (e["start"], -(from_iso(e["end"]) or 0), e["title"], e["id"])


def finish(evs):
    """Sorted, without duplicates (the same event in two calendars), capped."""
    keyed = [(sort_key(e), i) for i, e in enumerate(evs)]
    keyed.sort()
    out, seen = [], set()
    for _, i in keyed:
        e = evs[i]
        k = (e["title"], e["start"], e["end"])
        if k in seen:
            continue
        seen.add(k)
        out.append(e)
    return out[:MAX_EVENTS]


def parse_text(text, today, cal=0):
    """A whole .ics (str or bytes) -> C-9 events for today's window (tests, tools)."""
    lo, hi = window(today)
    p = Parser(lo, hi, cal)
    if isinstance(text, str):
        text = text.encode()
    for i in range(0, len(text), READ):
        p.feed(text[i:i + READ])
    return p.close(), p


# ---------------------------------------------------------------- the grid's view


def for_month(evs, y, m):
    """The events that touch (y, m), as [(first_day, last_day, title)] with the
    days clipped to the month (1..n), in C-9 order."""
    a = days_from_civil(y, m, 1)
    b = days_from_civil(y, m, C.days_in_month(y, m))
    out = []
    for e in evs or ():
        s, t = from_iso(e["start"]), from_iso(e["end"])
        if s is None or t is None or t < a or s > b:
            continue
        out.append((max(s, a) - a + 1, min(t, b) - a + 1, e["title"], s < a, t > b))
    return out


def demo_events(today):
    """Demo mode (D-54): made-up events instead of the real ones, around today,
    like the sample tasks: a 3-day "Conference" starting in 2 days, and a
    "Family visit" over the weekend after it."""
    t = days_from_civil(*today[:3])
    sat = t + (5 - weekday(t)) % 7 + 7
    return finish([
        {"id": "demo-conf", "title": "Conference", "start": iso(t + 2), "end": iso(t + 4), "cal": 0},
        {"id": "demo-visit", "title": "Family visit", "start": iso(sat), "end": iso(sat + 1), "cal": 0},
    ])


# ---------------------------------------------------------------- the link (C-3 "gcal")


def link_info(sec=None):
    if sec is None:
        from cal import config

        sec = config.load_secrets()
    g = sec.get("gcal")
    return g if isinstance(g, dict) else {}


def connected(sec=None):
    return C.gcal_connected(link_info(sec))


def urls(sec=None):
    g = link_info(sec)
    return [u for u in (g.get("urls") or []) if isinstance(u, str) and u][:C.GCAL_MAX_LINKS]


def save_links(links, saved_at=None, path=C.SECRETS_PATH):
    """Put links into secrets.json (C-3 "gcal"); [] removes them. Raises
    ValueError for something that isn't a secret iCal link. -> how many."""
    from cal import config

    clean = []
    for s in links:
        u = clean_link(s)
        if u is None:
            raise ValueError("not a Google Calendar secret iCal link")
        if u not in clean:
            clean.append(u)
            log.add_secret(u)
    sec = config.load_secrets(path)
    if clean:
        sec["gcal"] = {"urls": clean[:C.GCAL_MAX_LINKS], "saved_at": saved_at}
    else:
        sec.pop("gcal", None)
    config.save_secrets(sec, path)
    log.info("events", "links saved", n=len(clean))
    return len(clean)


def clean_link(s):
    """What was pasted -> 'https://calendar.google.com/calendar/ical/…/private-…/basic.ics', or None.
    Checked loosely (Google's 200 is the real test): https on calendar.google.com
    (or www.google.com, older links), /calendar/ical/, a private- part, .ics."""
    if not isinstance(s, str):
        return None
    s = s.strip().strip("\"'<>").strip()
    low = s.lower()
    if low.startswith("webcal://"):
        s = "https://" + s[9:]
    elif low.startswith("http://"):
        s = "https://" + s[7:]
    ok = False
    for host in LINK_HOSTS:
        if s.startswith("https://" + host + "/calendar/ical/"):
            ok = True
    if not ok or "/private-" not in s or "/public/" in s or len(s) > 400:
        return None
    if not s.split("?")[0].endswith(".ics"):
        return None
    for ch in s:
        if not 33 <= ord(ch) <= 126:
            return None
    return s


# ---------------------------------------------------------------- HTTPS, streamed

_cas = None


def _ticks():
    try:
        return time.ticks_ms()
    except AttributeError:
        return int(time.monotonic() * 1000)


def _load_cas():
    global _cas
    if _cas is None:
        try:
            here = __file__
        except NameError:
            here = "/cal/events.py"
        i = max(here.rfind("/"), here.rfind("\\"))
        d = (here[:i] if i >= 0 else ".") + "/certs/"
        out = []
        for n in CA_FILES:
            try:
                with open(d + n, "rb") as f:
                    out.append(f.read())
            except OSError:
                pass
        if not out:
            raise C.FetchError("no Google root certificate in cal/certs")
        _cas = out
    return _cas


def _is_cert_error(e):
    s = repr(e).lower()
    return "certificate" in s or "verify" in s or "x509" in s


def _path_of(url):
    """'https://calendar.google.com/x' -> ('calendar.google.com', '/x')."""
    rest = url.split("://", 1)[1]
    k = rest.find("/")
    return (rest, "/") if k < 0 else (rest[:k], rest[k:])


def _open(host, path, ca, gzip):
    import socket
    import ssl

    ai = socket.getaddrinfo(host, PORT, 0, socket.SOCK_STREAM)[0]
    s = socket.socket(ai[0], ai[1], ai[2])
    try:
        s.settimeout(TIMEOUT_S)
        s.connect(ai[-1])
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        ctx.verify_mode = ssl.CERT_REQUIRED
        ctx.load_verify_locations(cadata=ca)
        ss = ctx.wrap_socket(s, server_hostname=host)
    except Exception:
        s.close()
        raise
    req = "GET %s HTTP/1.0\r\nHost: %s\r\nUser-Agent: %s\r\nAccept: text/calendar\r\n%sConnection: close\r\n\r\n" % (
        path, host, USER_AGENT, "Accept-Encoding: gzip\r\n" if gzip else "")
    ss.write(req.encode())
    return ss


def _headers(ss):
    """Read the status line and headers (line by line, so the body stays in
    the stream for the gunzipper) -> (status, {name: value})."""
    st = None
    hd = {}
    n = 0
    while True:
        ln = ss.readline()
        if not ln:
            raise C.FetchError("connection closed in the headers")
        n += len(ln)
        if n > 16384:
            raise C.FetchError("headers too long")
        ln = ln.rstrip(b"\r\n")
        if st is None:
            parts = ln.split(b" ", 2)
            if len(parts) < 2 or not parts[0].startswith(b"HTTP/"):
                raise C.FetchError("not an HTTP reply")
            try:
                st = int(parts[1])
            except ValueError:
                raise C.FetchError("bad HTTP status")
            continue
        if not ln:
            return st, hd
        k, _, v = ln.partition(b":")
        hd[k.strip().lower().decode()] = v.strip().decode()


def have_gzip():
    try:
        import deflate  # noqa: F401  (MicroPython 1.21+)

        return True
    except ImportError:
        return False


def _gunzip(stream):
    import deflate

    return deflate.DeflateIO(stream, deflate.GZIP)


def stream_feed(url, parser, deadline_ms, feed_wdt=None, gzip=None):
    """GET `url` (verified TLS), feeding the body to `parser` as it arrives.
    One redirect is followed, to Google only. -> {"status", "gzip", "bytes"}."""
    if gzip is None:
        gzip = have_gzip()
    host, path = _path_of(url)
    for hop in range(2):
        cas = _load_cas()
        ss = None
        err = None
        for i, ca in enumerate(cas):
            try:
                ss = _open(host, path, ca, gzip)
                break
            except Exception as e:
                if not _is_cert_error(e):
                    raise C.FetchError("connect: %s" % (repr(e)[:60],))
                err = e
        if ss is None:
            raise C.FetchError("TLS: Google's certificate didn't verify (%s)" % (repr(err)[:60],))
        try:
            st, hd = _headers(ss)
            if st in (301, 302, 303, 307, 308) and hop == 0:
                loc = hd.get("location", "")
                h2, p2 = _path_of(loc) if loc.startswith("https://") else (None, None)
                if not h2 or not (h2 in LINK_HOSTS or h2.endswith(".google.com")):
                    raise C.FetchError("HTTP %d to somewhere else" % st)
                log.add_secret(p2)
                host, path = h2, p2
                continue
            if st != 200:
                raise C.FetchError("HTTP %d" % st)  # 404: the link was reset or is wrong
            if hd.get("transfer-encoding", "").lower() == "chunked":
                raise C.FetchError("chunked reply to HTTP/1.0")
            z = hd.get("content-encoding", "").lower() == "gzip"
            src = _gunzip(ss) if z else ss
            buf = bytearray(READ)
            while True:
                if _ticks() > deadline_ms:
                    raise TooBig("took longer than %d s" % MAX_S)
                if parser.bytes > MAX_BYTES:
                    raise TooBig("bigger than %d KB" % (MAX_BYTES // 1024))
                k = src.readinto(buf)
                if not k:
                    break
                parser.feed(bytes(buf[:k]) if k < READ else bytes(buf))
                if feed_wdt:
                    feed_wdt()
            return {"status": st, "gzip": z, "bytes": parser.bytes}
        finally:
            try:
                ss.close()
            except Exception:
                pass
    raise C.FetchError("too many redirects")


# ---------------------------------------------------------------- the file (C-9) and the wake's step


FILTER_SLACK = 2  # days either side of the window in start-min/start-max


def filtered(url, lo, hi):
    """The link with Google's old GData range parameters, so Google sends
    only the events that touch the window (Josh's feed: 1.18 MB -> 4..36 KB).
    Undocumented, but checked against the full feed for 62 months (G1
    handoff); 2 days of slack either side, and the parser still filters."""
    sep = "&" if "?" in url else "?"
    return "%s%sstart-min=%sT00:00:00Z&start-max=%sT00:00:00Z" % (
        url, sep, iso(lo - FILTER_SLACK), iso(hi + FILTER_SLACK))


def read_link(url, lo, hi, cal, deadline, feed_wdt=None, fetcher=None):
    """One link -> (parser, fetch result). The filtered request first; if
    Google refuses the range (HTTP 400), the whole feed once (the ceilings
    apply). A 404 is a wrong or reset link either way: not retried."""
    f = fetcher or stream_feed
    p = Parser(lo, hi, cal)
    try:
        r = f(filtered(url, lo, hi), p, deadline, feed_wdt)
        r["filtered"] = True
        return p, r
    except C.FetchError as e:
        if str(e) != "HTTP 400":
            raise
        log.warn("events", "range refused: reading the whole feed", err=str(e)[:20])
    p = Parser(lo, hi, cal)
    r = f(url, p, deadline, feed_wdt)
    r["filtered"] = False
    return p, r


def load_events(path=C.EVENTS_PATH):
    from cal import config

    doc = config._read_json(path)
    if doc is None:
        return None
    if C.events_errors(doc):
        log.warn("events", "saved events ignored", err=C.events_errors(doc)[0])
        return None
    return doc


def merge(old, new_by_cal, failed, lo, hi, now):
    """The new C-9 doc: each link that worked gives its new events; a link
    that failed keeps its old ones (last good)."""
    evs = []
    for cal, got in new_by_cal.items():
        evs += got
    if old:
        evs += [e for e in old["events"] if e.get("cal") in failed]
    return {"v": C.EVENTS_VERSION, "fetched_at": int(now), "from": iso(lo), "to": iso(hi),
            "events": finish(evs)}


def update(today, now, sec=None, path=C.EVENTS_PATH, fetcher=None, feed_wdt=None):
    """The wake's step (after the tasks and the weather; Wi-Fi up, clock set).
    Never raises. -> {"did": none|ok|partial|failed|toobig|error, "ms", "n"}.

    did: "none" no link saved; "ok" every link read and events.json written;
    "partial" some links failed (their last good events kept); "failed" or
    "toobig" nothing written (the last good file stays)."""
    global last
    t0 = _ticks()
    res = {"did": "none", "ms": 0, "n": None}
    try:
        links = urls(sec)
        if not links:
            return res
        for u in links:
            log.add_secret(u)
        lo, hi = window(today)
        deadline = t0 + MAX_S * 1000
        got, failed, why = {}, set(), None
        st = {}
        for cal, u in enumerate(links):
            p = None
            t1 = _ticks()
            try:
                p, r = read_link(u, lo, hi, cal, deadline, feed_wdt, fetcher)
                got[cal] = p.close()
                st = p.stats()
                st.update(cal=cal, ms=_ticks() - t1, gzip=r.get("gzip"), filtered=r.get("filtered"))
                log.info("events", "read", **st)
            except Exception as e:
                failed.add(cal)
                why = "toobig" if isinstance(e, TooBig) else "failed"
                log.warn("events", "link failed: last good events kept", cal=cal,
                         err=log.mask(repr(e))[:100], ms=_ticks() - t1)
        if not got:
            res["did"] = why or "failed"
            return res
        old = load_events(path) if failed else None
        doc = C.validate_events(merge(old, got, failed, lo, hi, now))
        from cal import config

        config._write_json(path, doc)
        res["did"] = "partial" if failed else "ok"
        res["n"] = len(doc["events"])
        last = st
        return res
    except Exception as e:
        res["did"] = "error"
        try:
            log.warn("events", "error: last good events kept", err=log.mask(repr(e))[:100])
        except Exception:
            pass
        return res
    finally:
        res["ms"] = _ticks() - t0
