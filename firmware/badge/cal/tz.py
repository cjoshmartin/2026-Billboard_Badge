"""POSIX TZ rules: IANA name -> rule -> local time, with daylight saving time.

Pure: no machine/network imports, runs on MicroPython and CPython (host tests).
Every epoch here is **Unix** seconds (UTC since 1970-01-01), whatever the
board's own epoch is (cal/clock.py converts).

    rule = tz.posix_for("America/New_York")      # "EST5EDT,M3.2.0,M11.1.0"
    tz.utc_to_local(1797094831, rule)            # (2026, 12, 12, 15, 0, 31, 5, 346)
    tz.local_to_utc(2026, 12, 12, 18, 0, 0, rule)

Rule syntax (POSIX.1-2017 TZ, with the RFC 8536 extensions tzdata uses):
    std offset [dst [offset] [,start[/time],end[/time]]]
    names:   3+ letters, or <...> quoted ("<+0530>")
    offsets: [+|-]hh[:mm[:ss]], hours WEST of UTC (EST5 is UTC-5)
    dst offset defaults to one hour ahead of std
    start/end: Mm.w.d (day d, 0 = Sunday, of week w, 5 = last, of month m),
               Jn (1..365, Feb 29 never counted), n (0..365, Feb 29 counted)
    time:    [+|-]hh[:mm[:ss]] local wall time, -167..167 hours, default 02:00
    no rules after a dst name: the US rules, M3.2.0,M11.1.0 (as glibc does)
The start time is read in standard time, the end time in daylight time.

local_to_utc and the two odd hours of a year (written down, tested):
    * GAP (spring forward, the local time doesn't exist, e.g. 02:30 on the
      second Sunday of March in New York): read with the offset in force
      before the change, so it lands that long after the change: 02:30 ->
      03:30 EDT. A wake set inside the gap happens just after the clocks jump.
    * OVERLAP (fall back, the local time happens twice, e.g. 01:30 on the
      first Sunday of November in New York): the FIRST one (daylight time,
      the earlier instant). So a wake time in the repeated hour fires once.

tzdata.json is generated from posix_tz_db (MIT, notice in the file's
"_notice" key): https://github.com/nayarsystems/posix_tz_db zones.json,
plus a few aliases browsers report ("UTC", old names like "Asia/Calcutta").
"""

DAY = 86400
_EPOCH_DAYS_TO_1970 = 719468  # days from 0000-03-01 to 1970-01-01 (civil algorithm)

# ---------------------------------------------------------------- civil dates


def is_leap(y):
    return (y % 4 == 0 and y % 100 != 0) or y % 400 == 0


def days_in_month(y, m):
    if m == 2:
        return 29 if is_leap(y) else 28
    return 30 if m in (4, 6, 9, 11) else 31


def days_from_civil(y, m, d):
    """Days since 1970-01-01 of a proleptic Gregorian date (H. Hinnant's algorithm)."""
    if m <= 2:
        y -= 1
    era = (y if y >= 0 else y - 399) // 400
    yoe = y - era * 400
    doy = (153 * (m + (-3 if m > 2 else 9)) + 2) // 5 + d - 1
    doe = yoe * 365 + yoe // 4 - yoe // 100 + doy
    return era * 146097 + doe - _EPOCH_DAYS_TO_1970


def civil_from_days(z):
    """(y, m, d) of a day count since 1970-01-01."""
    z += _EPOCH_DAYS_TO_1970
    era = (z if z >= 0 else z - 146096) // 146097
    doe = z - era * 146097
    yoe = (doe - doe // 1460 + doe // 36524 - doe // 146096) // 365
    y = yoe + era * 400
    doy = doe - (365 * yoe + yoe // 4 - yoe // 100)
    mp = (5 * doy + 2) // 153
    d = doy - (153 * mp + 2) // 5 + 1
    m = mp + (3 if mp < 10 else -9)
    return (y + 1 if m <= 2 else y, m, d)


def weekday(days):
    """0 = Monday .. 6 = Sunday (as MicroPython's localtime()) of a day count."""
    return (days + 3) % 7  # 1970-01-01 was a Thursday


def split(secs):
    """Seconds since 1970 (UTC or local) -> (y, m, d, hh, mm, ss, wd, yd),
    the shape of time.gmtime(): wd 0 = Monday, yd 1..366."""
    days, rem = divmod(int(secs), DAY)
    y, m, d = civil_from_days(days)
    hh, rem = divmod(rem, 3600)
    mm, ss = divmod(rem, 60)
    yd = days - days_from_civil(y, 1, 1) + 1
    return (y, m, d, hh, mm, ss, weekday(days), yd)


def join(y, m, d, hh=0, mm=0, ss=0):
    """The inverse of split(): fields -> seconds since 1970 (no zone applied)."""
    return days_from_civil(y, m, d) * DAY + hh * 3600 + mm * 60 + ss


# ---------------------------------------------------------------- parsing


class Rule:
    """A parsed POSIX TZ rule. Offsets are seconds EAST of UTC (the usual
    sign, the opposite of the POSIX text)."""

    def __init__(self, text, std_name, std_off, dst_name=None, dst_off=None, start=None, end=None):
        self.text = text
        self.std_name = std_name
        self.std_off = std_off
        self.dst_name = dst_name
        self.dst_off = dst_off
        self.start = start  # ("M", m, w, d, secs) | ("J", n, secs) | ("N", n, secs)
        self.end = end

    @property
    def has_dst(self):
        return self.dst_name is not None

    def __repr__(self):
        return "Rule(%r)" % self.text


class _Reader:
    def __init__(self, s):
        self.s = s
        self.i = 0

    def peek(self):
        return self.s[self.i] if self.i < len(self.s) else ""

    def done(self):
        return self.i >= len(self.s)

    def take(self, ch):
        if self.peek() == ch:
            self.i += 1
            return True
        return False

    def fail(self, what):
        raise ValueError("bad TZ rule %r at %d: %s" % (self.s, self.i, what))

    def name(self):
        if self.take("<"):
            j = self.s.find(">", self.i)
            if j < 0:
                self.fail("unclosed <")
            n = self.s[self.i:j]
            self.i = j + 1
            if len(n) < 3:
                self.fail("name shorter than 3")
            return n
        j = self.i
        while j < len(self.s) and self.s[j].isalpha():
            j += 1
        n = self.s[self.i:j]
        if len(n) < 3:
            self.fail("name shorter than 3")
        self.i = j
        return n

    def number(self, lo, hi):
        j = self.i
        while j < len(self.s) and self.s[j].isdigit():
            j += 1
        if j == self.i:
            self.fail("number expected")
        v = int(self.s[self.i:j])
        if not lo <= v <= hi:
            self.fail("%d out of %d..%d" % (v, lo, hi))
        self.i = j
        return v

    def hms(self, max_h):
        """[+|-]hh[:mm[:ss]] -> signed seconds."""
        sign = 1
        if self.take("-"):
            sign = -1
        else:
            self.take("+")
        secs = self.number(0, max_h) * 3600
        if self.take(":"):
            secs += self.number(0, 59) * 60
            if self.take(":"):
                secs += self.number(0, 59)
        return sign * secs

    def date(self):
        if self.take("M"):
            m = self.number(1, 12)
            if not self.take("."):
                self.fail(". expected")
            w = self.number(1, 5)
            if not self.take("."):
                self.fail(". expected")
            d = self.number(0, 6)
            spec = ["M", m, w, d]
        elif self.take("J"):
            spec = ["J", self.number(1, 365)]
        else:
            spec = ["N", self.number(0, 365)]
        spec.append(self.hms(167) if self.take("/") else 7200)
        return tuple(spec)


def parse(text):
    """A POSIX TZ string -> Rule. Raises ValueError if it isn't one."""
    if not isinstance(text, str) or not text:
        raise ValueError("empty TZ rule")
    r = _Reader(text)
    std_name = r.name()
    std_off = -r.hms(24)
    if r.done():
        return Rule(text, std_name, std_off)
    dst_name = r.name()
    dst_off = std_off + 3600
    if not r.done() and r.peek() != ",":
        dst_off = -r.hms(24)
    if r.done():
        start, end = ("M", 3, 2, 0, 7200), ("M", 11, 1, 0, 7200)
    else:
        if not r.take(","):
            r.fail(", expected")
        start = r.date()
        if not r.take(","):
            r.fail(", expected")
        end = r.date()
        if not r.done():
            r.fail("trailing text")
    return Rule(text, std_name, std_off, dst_name, dst_off, start, end)


_cache = {}


def rule_of(rule):
    """A Rule from a Rule or a POSIX string (parsed strings are cached)."""
    if isinstance(rule, Rule):
        return rule
    r = _cache.get(rule)
    if r is None:
        if len(_cache) > 8:
            _cache.clear()
        r = _cache[rule] = parse(rule)
    return r


# ---------------------------------------------------------------- transitions


def _yday(spec, y):
    """0-based day of the year a start/end spec falls on in year y."""
    kind = spec[0]
    if kind == "J":
        n = spec[1]
        return n - 1 + (1 if is_leap(y) and n >= 60 else 0)
    if kind == "N":
        return spec[1]
    _, m, w, d = spec[:4]
    first = days_from_civil(y, m, 1)
    # weekday() is 0 = Monday; POSIX d is 0 = Sunday
    first_sun0 = (weekday(first) + 1) % 7  # weekday of the 1st, 0 = Sunday
    day = 1 + (d - first_sun0) % 7 + (w - 1) * 7
    if day > days_in_month(y, m):
        day -= 7  # week 5 = the last one
    return days_from_civil(y, m, day) - days_from_civil(y, 1, 1)


def transitions(y, rule):
    """(dst_start_utc, dst_end_utc) in year y as Unix seconds, or None without DST."""
    r = rule_of(rule)
    if not r.has_dst:
        return None
    jan1 = days_from_civil(y, 1, 1) * DAY
    s = jan1 + _yday(r.start, y) * DAY + r.start[-1] - r.std_off
    e = jan1 + _yday(r.end, y) * DAY + r.end[-1] - r.dst_off
    return s, e


def is_dst(epoch, rule):
    r = rule_of(rule)
    if not r.has_dst:
        return False
    y = civil_from_days((int(epoch) + r.std_off) // DAY)[0]
    s, e = transitions(y, r)
    if s < e:  # northern hemisphere: DST inside the year
        return s <= epoch < e
    return not (e <= epoch < s)  # southern: DST across the new year


def utc_offset(epoch, rule):
    """Seconds east of UTC in force at a Unix instant."""
    r = rule_of(rule)
    return r.dst_off if is_dst(epoch, r) else r.std_off


def local_seconds(epoch, rule):
    """Unix instant -> local wall-clock seconds since 1970 (for split())."""
    return int(epoch) + utc_offset(epoch, rule)


def utc_to_local(epoch, rule):
    """Unix instant -> local (y, m, d, hh, mm, ss, wd, yd); wd 0 = Monday."""
    return split(local_seconds(epoch, rule))


def local_to_utc(y, m, d, hh=0, mm=0, ss=0, rule="UTC0"):
    """Local wall time -> Unix instant. Gap: read with the offset before the
    change (02:30 -> 03:30 EDT). Overlap: the first, daylight-time instant.
    See the module docstring."""
    r = rule_of(rule)
    wall = join(y, m, d, hh, mm, ss)
    if not r.has_dst:
        return wall - r.std_off
    # Candidates: the wall time read in each offset; keep the ones that are
    # consistent (the offset in force at that instant is the one used).
    early, late = (r.dst_off, r.std_off) if r.dst_off > r.std_off else (r.std_off, r.dst_off)
    t_big = wall - early  # read with the larger offset: the earlier instant
    t_small = wall - late
    ok_big = utc_offset(t_big, r) == early
    ok_small = utc_offset(t_small, r) == late
    if ok_big:
        return t_big  # overlap: both valid, the earlier one wins
    if ok_small:
        return t_small
    # Gap: neither reading is consistent. Use the offset in force just before
    # the change, i.e. the one at an instant a day earlier.
    return wall - utc_offset(wall - early - DAY, r)


# ---------------------------------------------------------------- IANA names

TZDATA_PATH = None  # set on first use: tzdata.json next to this file


def _tzdata_path():
    global TZDATA_PATH
    if TZDATA_PATH is None:
        try:
            here = __file__
        except NameError:
            here = "/cal/tz.py"
        i = max(here.rfind("/"), here.rfind("\\"))
        TZDATA_PATH = (here[:i] if i >= 0 else ".") + "/tzdata.json"
    return TZDATA_PATH


def posix_for(name, path=None):
    """IANA name ("Europe/London") -> its POSIX rule, or None if unknown.
    Reads tzdata.json each call (setup only calls it once; ~16 KB)."""
    if not isinstance(name, str) or not name or name.startswith("_"):
        return None
    import json

    try:
        with open(path or _tzdata_path()) as f:
            table = json.load(f)
    except (OSError, ValueError):
        return None
    rule = table.get(name)
    return rule if isinstance(rule, str) else None
