"""The clock (C-6): NTP, local time, the next wake time.

    clock.sync() -> bool                      NTP, 3 servers, retries; sets the RTC
    clock.local_now() -> (y, m, d, hh, mm, wd)  wd 0 = Monday
    clock.next_wake(now=None) -> epoch          the next of config wake_times
    clock.now() -> epoch                        Unix seconds, UTC

**Every epoch in the calendar is Unix seconds (UTC since 1970)**, as in C-1's
`fetched_at`. The board's own `time.time()` counts from 2000 on this port;
`now()` converts, so nothing else has to care.

The local rule is `tz.posix_for(tz_name)` from config.json, else its
`tz_posix`, else UTC (see rule()).

next_wake picks the first wake time **more than EARLY_S (2 min) after now**,
so a timer wake that lands up to 2 min early does its update and then sleeps to
the *following* wake time, instead of waking again moments later. A wake more
than 2 min early sleeps again first (power.resleep_if_early, brief item 6).
"""

import time

from cal import tz

NTP_SERVERS = ("pool.ntp.org", "time.google.com", "time.cloudflare.com")
NTP_TRIES = 2  # rounds over the server list
NTP_TIMEOUT_S = 2
EARLY_S = 120  # a wake up to this early counts as on time (brief item 6)
MIN_VALID = 1767225600  # 2026-01-01 UTC: an RTC before this has never been set
_NTP_DELTA = 2208988800  # 1900-01-01 -> 1970-01-01

# ---------------------------------------------------------------- the board's epoch

try:
    _EPOCH_OFFSET = 946684800 if time.gmtime(0)[0] == 2000 else 0
except Exception:
    _EPOCH_OFFSET = 0


def _time_ns():
    try:
        return time.time_ns()
    except AttributeError:
        return int(time.time() * 1e9)


# time.time_ns() counts from the same epoch as time.time() on this build; check once.
_NS_OFFSET = _EPOCH_OFFSET if abs(_time_ns() // 1000000000 - int(time.time())) < 5 else 0


def now():
    """Unix seconds (int), UTC."""
    return int(time.time()) + _EPOCH_OFFSET


def now_ms():
    """Unix milliseconds (int), UTC, with the RTC's sub-second part."""
    return _time_ns() // 1000000 + _NS_OFFSET * 1000


def is_set(t=None):
    """Has the RTC ever been set (by NTP)? It survives deep sleep and resets,
    not power loss."""
    return (now() if t is None else t) >= MIN_VALID


# ---------------------------------------------------------------- NTP


def ntp_query(host, timeout_s=NTP_TIMEOUT_S):
    """One SNTP request -> (unix_ms at arrival, round trip ms). Raises OSError.

    A small client (not ntptime.settime) so the fraction of a second is kept:
    ntptime truncates to whole seconds, and the drift test wants better."""
    import socket
    import struct

    try:
        from time import ticks_ms, ticks_diff
    except ImportError:  # CPython
        def ticks_ms():
            return int(time.monotonic() * 1000)

        def ticks_diff(a, b):
            return a - b

    addr = socket.getaddrinfo(host, 123)[0][-1]
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.settimeout(timeout_s)
        pkt = bytearray(48)
        pkt[0] = 0x23  # LI 0, version 4, mode 3 (client)
        t0 = ticks_ms()
        s.sendto(pkt, addr)
        data = s.recv(48)
        rtt = ticks_diff(ticks_ms(), t0)
    finally:
        s.close()
    return parse_reply(data, rtt), rtt


def parse_reply(data, rtt_ms=0):
    """An SNTP reply -> Unix ms at arrival (transmit time + half the round trip)."""
    import struct

    if len(data) < 48:
        raise OSError("short NTP reply")
    mode = data[0] & 7
    stratum = data[1]
    if mode != 4 or not 1 <= stratum <= 15:
        raise OSError("bad NTP reply (mode %d, stratum %d)" % (mode, stratum))
    secs, frac = struct.unpack("!II", data[40:48])
    if secs == 0:
        raise OSError("NTP reply without a time")
    return (secs - _NTP_DELTA) * 1000 + (frac * 1000 >> 32) + rtt_ms // 2


def set_rtc(unix_ms):
    """Set the RTC (UTC) to a Unix time in ms."""
    import machine

    secs, ms = divmod(int(unix_ms), 1000)
    y, m, d, hh, mm, ss, wd, _ = tz.split(secs)
    machine.RTC().datetime((y, m, d, wd, hh, mm, ss, ms * 1000))


def sync(servers=NTP_SERVERS, tries=NTP_TRIES, timeout_s=NTP_TIMEOUT_S):
    """Set the RTC from NTP (Wi-Fi must be up). True on success.

    Logs how far the RTC was off (`offset_ms`, RTC minus NTP: positive means
    the RTC ran fast), which is the deep-sleep drift on a timer wake, and hands
    it to power so the next sleep is corrected for it."""
    from cal import log

    last = None
    for attempt in range(tries):
        for host in servers:
            try:
                true_ms, rtt = ntp_query(host, timeout_s)
            except Exception as e:  # DNS failure, timeout, bad reply
                last = e
                continue
            if true_ms // 1000 < MIN_VALID:
                last = "time before 2026"
                continue
            rtc_ms = now_ms()
            set_rtc(true_ms + (now_ms() - rtc_ms))
            offset = rtc_ms - true_ms
            log.info("ntp", "set", host=host, offset_ms=offset, rtt_ms=rtt, attempt=attempt + 1)
            try:
                from cal import power

                power.note_sync(rtc_ms, true_ms)
            except Exception as e:
                log.warn("ntp", "drift note failed", err=repr(e))
            return True
    log.warn("ntp", "failed", err=repr(last) if not isinstance(last, str) else last)
    return False


# ---------------------------------------------------------------- local time


_rule_cache = {}


def rule(cfg=None):
    """The POSIX rule for the configured zone (a string that tz.parse accepts).

    tz_name's rule from tzdata.json first: tz_name is what the phone gave, and
    tz_posix can be stale (a setup saved before S1 landed keeps New York's
    default, and config.load_config() puts the default back over an empty
    one). Then tz_posix, then UTC. The lookup is cached for the boot."""
    if cfg is None:
        from cal import config

        cfg = config.load_config()
    name = cfg.get("tz_name")
    if name not in _rule_cache:
        _rule_cache[name] = tz.posix_for(name)
    for cand in (_rule_cache[name], cfg.get("tz_posix")):
        if cand:
            try:
                tz.rule_of(cand)
                return cand
            except ValueError:
                pass
    return "UTC0"


def local_now(epoch=None, rule_text=None):
    """(y, m, d, hh, mm, wd) in the configured zone; wd 0 = Monday."""
    t = now() if epoch is None else epoch
    lt = tz.utc_to_local(t, rule_text or rule())
    return (lt[0], lt[1], lt[2], lt[3], lt[4], lt[6])


def hhmm(epoch, rule_text=None):
    """'18:00': the local time of an instant (for status["next_wake"], C-4)."""
    lt = tz.utc_to_local(epoch, rule_text or rule())
    return "%02d:%02d" % (lt[3], lt[4])


def _wake_minutes(wake_times):
    from cal import contracts as C

    mins = sorted(set(C.parse_hhmm(w) for w in wake_times))
    if not mins or None in mins:
        raise ValueError("wake_times must be HH:MM strings: %r" % (wake_times,))
    return mins


def next_wake(now_epoch=None, wake_times=None, rule_text=None, early_s=EARLY_S):
    """The Unix instant of the first wake time more than early_s after now.

    Wake times are local wall-clock times. Around a DST change: a wake time in
    the skipped hour happens just after the jump (tz.local_to_utc's gap rule);
    one in the repeated hour happens once, the first time."""
    t = now() if now_epoch is None else int(now_epoch)
    if wake_times is None or rule_text is None:
        from cal import config

        cfg = config.load_config()
        wake_times = wake_times or cfg["wake_times"]
        rule_text = rule_text or rule(cfg)
    mins = _wake_minutes(wake_times)
    y, m, d = tz.utc_to_local(t, rule_text)[:3]
    day0 = tz.days_from_civil(y, m, d)
    for k in range(0, 3):
        yy, mm, dd = tz.civil_from_days(day0 + k)
        for w in mins:
            cand = tz.local_to_utc(yy, mm, dd, w // 60, w % 60, 0, rule_text)
            if cand > t + early_s:
                return cand
    raise ValueError("no wake time found")  # unreachable with at least one wake time


def early_by(target, now_epoch=None):
    """Seconds before `target` it is now (negative: late)."""
    return int(target) - (now() if now_epoch is None else int(now_epoch))
