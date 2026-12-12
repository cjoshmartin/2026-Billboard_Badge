"""R2 spike on the badge: partial updates with red already on the panel (MicroPython).

Run through tests/r2_spike_run.py, which appends one step call and runs it
with tools/badge.py (the first step in a fresh interpreter, the rest with
--keep). Every update goes through cal/screens/refresh.update(), so the spike
measures the real code path. The partial updates change only black-and-white
text: the footer's "Updated" time on every one, and one TODAY task's title
on every other one (Meal prep, due 13 Dec, never overdue in the spike),
as a day of wakes would. Red (today's cell, overdue rows,
the "!") never changes between them.

    baseline   full refresh of the main screen (12 Dec 2026 fixture)
    run4       4 partial updates
    today      today's cell moves to 13 Dec: must take the full path
    run12      12 partial updates (on 13 Dec)
    midnight   full=True, the 00:05 wake: must take the full path
    run30      30 partial updates; the panel is left showing the result
    survive    after a reset: last_frame.bin still matches what was drawn
"""

import gc
import json
import time

from cal import screens, source_demo
from cal.screens import refresh

DEC = source_demo.load_fixture("tasks_dec2026")["tasks"]
EPOCH12 = 1797094800  # 2026-12-12 12:00 EST
refresh.CAP = 1000  # the spike runs long series on purpose; the cap is tested on the host


def status(day, now_min):
    return {"offline_since": None, "battery_pct": 82, "updated_at": EPOCH12 + (day - 12) * 86400 + (now_min - 720) * 60,
            "next_wake": "18:00", "changed_at": EPOCH12}


def tasks(i):
    if i % 2 == 0:
        return DEC
    # due 13 Dec: black on both days (SUN DEC 13, then TODAY); never overdue here
    return [dict(t, title="Meal prep for the week ahead") if t["title"] == "Meal prep for the week" else t
            for t in DEC]


def draw(day, now_min, i):
    t0 = time.ticks_ms()
    h = screens.calendar((2026, 12, day), now_min, tasks(i), status(day, now_min), footer="updated")
    return h, time.ticks_diff(time.ticks_ms(), t0)


def one(label, day, now_min, i, full=False):
    gc.collect()
    h, draw_ms = draw(day, now_min, i)
    r = refresh.update(h, full=full)
    r["draw_ms"] = draw_ms
    print("R2", label, json.dumps(r))
    return r


def series(label, day, n, start=0):
    out = []
    for k in range(n):
        out.append(one("%s.%d" % (label, k + 1), day, 720 + 7 * (start + k + 1), start + k + 1))
    pulls = [r.get("pull_ms") for r in out if r["did"] == "partial"]
    panel = [r.get("panel_ms") for r in out if r["did"] == "partial"]
    tot = [r["ms"] for r in out if r["did"] == "partial"]
    print("R2SUM", label, json.dumps({"n": n, "partial": len(pulls), "pull_ms": [min(pulls), max(pulls)] if pulls else None,
                                       "panel_ms": [min(panel), max(panel)] if panel else None,
                                       "update_ms": [min(tot), max(tot)] if tot else None}))


def baseline():
    refresh.forget()
    one("baseline", 12, 720, 0)


def run4():
    series("run4", 12, 4)


def run8():
    """The re-test after the guard fix: 8 partial updates (the cap) on 12 Dec."""
    series("run8", 12, 8)


def today():
    one("today", 13, 720, 0)


def run12():
    series("run12", 13, 12)


def midnight():
    one("midnight", 13, 5, 0, full=True)


def run30():
    series("run30", 13, 30, 12)


def survive():
    import hashlib
    import binascii

    f = refresh.load_frame()
    st = refresh.load_state()
    print("R2SURVIVE", json.dumps({"frame": f is not None, "state": st,
                                   "sha": binascii.hexlify(hashlib.sha256(f[0] + f[1]).digest()[:8]).decode() if f else None}))
    # a corrupt copy is refused (the real file is left alone)
    with open("/data/r2_corrupt.bin", "wb") as fh:
        fh.write(f[0] if f else b"x")
    print("R2CORRUPT", refresh.load_frame("/data/r2_corrupt.bin") is None,
          refresh.decide(False, refresh.load_frame("/data/r2_corrupt.bin"), f or (b"", b""), True, 0, 8))
    import os
    os.remove("/data/r2_corrupt.bin")


def setup():
    """Josh's look at R1's setup screen (screen-03): a full refresh of it."""
    one_screen("setup", screens.wifi_setup("Calendar-3F2", "48213907"))


def main_screen():
    """R1's main screen as in the mockup (12 Dec, noon), freshly full-refreshed,
    with the footer the switch picks (D-40: partial updates off -> "Changed 7:00 AM")."""
    st = dict(status(12, 720), changed_at=1797076800)  # the list last changed at 7:00 AM
    one_screen("main", screens.calendar((2026, 12, 12), 720, DEC, st))


def one_screen(label, h):
    r = refresh.update(h, full=True)
    print("R2", label, json.dumps(r))
