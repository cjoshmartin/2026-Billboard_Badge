#!/usr/bin/env python3
"""G1 on the badge (lock first; stay-awake on; Wi-Fi saved). Prints numbers only.

    g1_board.py public [gzip|plain]   verified TLS to calendar.google.com, Google's PUBLIC
                                      US-holidays feed (no personal data) streamed through
                                      cal/events.py's parser: time, bytes, heap, internal RAM
    g1_board.py parse KB              parser speed on a synthetic Google-like feed of KB
                                      kilobytes, read from flash (no network)
    g1_board.py link                  events.update() with the link(s) saved on the badge
                                      (Josh's feed): time, counts; never prints a title
    g1_board.py wrongroot             only ISRG X1 pinned: must fail fast (not retried)

Never prints the secret link or an event title.
"""

import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "..", "tools"))

PUBLIC = "https://calendar.google.com/calendar/ical/en.usa%23holiday%40group.v.calendar.google.com/public/basic.ics"

PRE = r"""
import gc, time, esp32, network
from cal import wifi, clock, events as E
def heap():
    gc.collect()
    return gc.mem_free(), sum(r[2] for r in esp32.idf_heap_info(esp32.HEAP_DATA) if r[0] < 1 << 20)
ok, why = wifi.join()
print("G1 wifi", ok, why)
clock.sync()
t = clock.local_now()
"""

PUBLIC_CODE = PRE + r"""
lo, hi = E.window(t)
lo = E.days_from_civil(2020, 1, 1)  # a wide window: keep many holidays, to exercise the parser
for gz in %(gz)r:
    p = E.Parser(lo, hi)
    h0 = heap()
    t0 = time.ticks_ms()
    mins = [h0[1]]
    def wd():
        mins.append(heap()[1]) if len(mins) < 5 else None
    r = E.stream_feed(%(url)r, p, time.ticks_ms() + 60000, wd, gzip=gz)
    t1 = time.ticks_ms()
    evs = p.close()
    t2 = time.ticks_ms()
    h1 = heap()
    s = p.stats()
    print("G1 public gzip=%%s got_gzip=%%s bytes=%%d ms=%%d close_ms=%%d vevents=%%d multi=%%d single=%%d kept=%%d heap0=%%d heap1=%%d int_min=%%d"
          %% (gz, r["gzip"], r["bytes"], t1 - t0, t2 - t1, s["vevents"], s["multi_day"], s["single_day"], len(evs), h0[0], h1[0], min(mins)))
wifi.off()
"""

PARSE_CODE = r"""
import gc, time
from cal import events as E
lo, hi = E.days_from_civil(2026, 12, 1), E.days_from_civil(2027, 1, 31)
p = E.Parser(lo, hi)
gc.collect()
t0 = time.ticks_ms()
with open("/data/g1_big.ics", "rb") as f:
    while True:
        b = f.read(2048)
        if not b:
            break
        p.feed(b)
t1 = time.ticks_ms()
evs = p.close()
s = p.stats()
print("G1 parse bytes=%d ms=%d kb_per_s=%d lines=%d vevents=%d kept=%d" % (s["bytes"], t1 - t0, s["bytes"] * 1000 // max(1, t1 - t0) // 1024, s["lines"], s["vevents"], len(evs)))
"""

LINK_CODE = PRE + r"""
h0 = heap()
t0 = time.ticks_ms()
r = E.update(t, clock.now())
t1 = time.ticks_ms()
h1 = heap()
print("G1 link did=%s n=%s ms=%d heap0=%d heap1=%d int1=%d last=%r" % (r["did"], r["n"], t1 - t0, h0[0], h1[0], h1[1],
      {k: v for k, v in E.last.items()}))
wifi.off()
"""

WRONGROOT_CODE = PRE + r"""
E.CA_FILES = ("isrg_x1.der",)
E._cas = None
p = E.Parser(0, 1)
t0 = time.ticks_ms()
try:
    E.stream_feed(%(url)r, p, time.ticks_ms() + 30000)
    print("G1 wrongroot UNEXPECTED: verified")
except Exception as e:
    print("G1 wrongroot", type(e).__name__, str(e)[:70], "ms=%%d" %% (time.ticks_ms() - t0))
wifi.off()
"""


def big_ics(kb):
    """A Google-like feed: mostly timed events with long folded descriptions,
    some all-day ones, a few multi-day (made-up, Etc/UTC)."""
    out = ["BEGIN:VCALENDAR", "PRODID:-//Synthetic//G1 board test//EN", "VERSION:2.0", "X-WR-TIMEZONE:Etc/UTC"]
    i = 0
    size = 0
    while size < kb * 1024:
        y = 2012 + i % 15
        m = 1 + i % 12
        d = 1 + i % 27
        if i % 25 == 0:
            ds = ["DTSTART;VALUE=DATE:%04d%02d%02d" % (y, m, d), "DTEND;VALUE=DATE:%04d%02d%02d" % (y, m, d + 1 + i % 3)]
        else:
            ds = ["DTSTART:%04d%02d%02dT%02d0000Z" % (y, m, d, 8 + i % 10), "DTEND:%04d%02d%02dT%02d0000Z" % (y, m, d, 9 + i % 10)]
        desc = "Notes for meeting %d: " % i + "agenda point and more words " * (i % 9)
        ev = ["BEGIN:VEVENT"] + ds + [
            "DTSTAMP:20261201T000000Z", "UID:big%06d@example.invalid" % i, "CREATED:20200101T000000Z",
            "DESCRIPTION:" + desc, "LAST-MODIFIED:20200101T000000Z", "LOCATION:", "SEQUENCE:0",
            "STATUS:CONFIRMED", "SUMMARY:Sample event %d" % i, "TRANSP:OPAQUE",
            "BEGIN:VALARM", "ACTION:DISPLAY", "DESCRIPTION:This is an event reminder", "TRIGGER:-P0DT0H10M0S",
            "END:VALARM", "END:VEVENT"]
        for ln in ev:
            while len(ln) > 75:
                out.append(ln[:75])
                ln = " " + ln[75:]
            out.append(ln)
        size = sum(len(x) + 2 for x in out)
        i += 1
    out.append("END:VCALENDAR")
    return ("\r\n".join(out) + "\r\n").encode()


def _badge():
    import badge

    badge.require_lock(os.environ.get("BADGE_WHO"))
    return badge


def run(code, timeout=180):
    badge = _badge()

    with badge.Board() as b:
        b.fresh()
        b.exec_no_follow(code)
        out, err = b.follow(timeout, stream=None)
    text = out.decode(errors="replace")
    for line in text.splitlines():
        if line.startswith("G1 ") or "Error" in line or "Traceback" in line:
            print(line)
    if err:
        print(err.decode(errors="replace")[-600:])


def main(argv):
    cmd = argv[0] if argv else ""
    if cmd == "public":
        gz = {"gzip": (True,), "plain": (False,)}.get(argv[1] if len(argv) > 1 else "", (True, False))
        run(PUBLIC_CODE % {"url": PUBLIC, "gz": gz})
    elif cmd == "parse":
        badge = _badge()

        kb = int(argv[1]) if len(argv) > 1 else 256
        data = big_ics(kb)
        with badge.Board() as b:
            b.enter_raw()
            b.fs_write("/data/g1_big.ics", data)
        print("put %d bytes" % len(data))
        run(PARSE_CODE, 600)
        with badge.Board() as b:
            b.enter_raw()
            b.exec("import os\nos.remove('/data/g1_big.ics')")
    elif cmd == "link":
        run(LINK_CODE, 240)
    elif cmd == "wrongroot":
        run(WRONGROOT_CODE % {"url": PUBLIC})
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
