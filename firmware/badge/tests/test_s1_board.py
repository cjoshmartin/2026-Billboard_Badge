"""S1 board checks, run from the Mac against the badge (pytest only checks they compile).

    export BADGE_WHO=<you>; PY=../../.venv/bin/python   # from a worktree
    $PY tools/badge.py lock --minutes 20
    $PY firmware/badge/tests/test_s1_board.py offset        # badge RTC minus the Mac's clock
    $PY firmware/badge/tests/test_s1_board.py setclock      # set the RTC from the Mac (~10 ms)
    $PY firmware/badge/tests/test_s1_board.py ntp           # Wi-Fi (dev_wifi.json) + clock.sync()
    $PY firmware/badge/tests/test_s1_board.py timer         # 2-min deep sleep; failed_wakes kept
    $PY firmware/badge/tests/test_s1_board.py button        # sleep; someone presses SW6
    $PY firmware/badge/tests/test_s1_board.py usera         # someone holds User A + RESET
    $PY firmware/badge/tests/test_s1_board.py drift-start --hours 6   # needs a 6.5 h lock
    $PY firmware/badge/tests/test_s1_board.py drift-check

The badge must have the calendar branch with S1 on it (`tools/deploy.py`).
Sleeps here bypass /data/dev.json's stay_awake for that one sleep only; on
the wake, main.py sees stay_awake and stays at the REPL as usual.
The Mac's clock is NTP-disciplined, so "badge minus Mac" is the RTC's error.
"""

import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
STATE = os.path.expanduser("~/.cache/badge-cal/s1_drift.json")

SLEEP_CODE = """
from cal import power, clock, log
power._stay_awake = lambda: False
power.rtc_set("failed_wakes", %(failed)d)
t = clock.now()
log.info("s1test", %(msg)r, now=t, now_ms=clock.now_ms(), secs=%(secs)d)
print("SLEEPING", t, t + %(secs)d)
power.sleep_until(t + %(secs)d, synced=%(synced)s)
"""

AFTER_WAKE_CODE = """
import cal
from machine import Pin
p = Pin(1, Pin.OUT, value=0)
held1 = p.value()
from cal import power, clock
p = Pin(1, Pin.OUT, value=0)
free1 = p.value()
Pin(1, Pin.OUT, value=1)
import json
print(json.dumps({"boot": cal.BOOT, "wake": power.wake_reason(), "rtc": power.rtc_all(),
                  "held1": held1, "free1": free1}))
"""

NTP_CODE = """
from cal import wifi, clock, power, log
b = power.battery()
ok, why = wifi.join()
print("JOIN", ok, why)
t0 = clock.now_ms()
s = clock.sync() if ok else False
print("SYNC", s, clock.now(), clock.local_now())
print("AFTER_WIFI_PCT", power.battery_pct())
wifi.off()
log.flush()
"""


def _badge():
    sys.path.insert(0, os.path.join(REPO, "tools"))
    import badge

    badge.require_lock(os.environ.get("BADGE_WHO"))
    return badge


def measure(b, n=5):
    """(badge RTC minus Mac in ms, round trip ms), from the fastest of n reads."""
    b.exec("from cal import clock")
    best = None
    for _ in range(n):
        t0 = time.time()
        out = b.exec("print(clock.now_ms())")
        t1 = time.time()
        bt = int(out.decode().strip().splitlines()[-1])
        rtt = (t1 - t0) * 1000
        off = bt - (t0 + t1) / 2 * 1000
        if best is None or rtt < best[1]:
            best = (off, rtt)
    return best


def setclock(b):
    b.exec("from cal import clock")
    for _ in range(3):
        off, _ = measure(b, 3)
        b.exec("clock.set_rtc(clock.now_ms() - %d)" % int(off))
    return measure(b)


def _log_tail(b, n=4000):
    out = b.exec("f=open('/data/log.txt');f.seek(0,2);n=f.tell();f.seek(max(0,n-%d));print(f.read());f.close()" % n)
    return out.decode(errors="replace").splitlines()


def _sleep(b, secs, msg, failed=0, synced=True):
    import glob

    b.exec_no_follow(SLEEP_CODE % {"secs": secs, "msg": msg, "failed": failed, "synced": synced})
    time.sleep(0.5)
    b.in_raw = False
    try:
        b.s.close()
    except Exception:
        pass
    deadline = time.time() + 15
    while glob.glob("/dev/cu.usbmodem*") and time.time() < deadline:
        time.sleep(0.1)  # gone = asleep
    if glob.glob("/dev/cu.usbmodem*"):
        raise SystemExit("the badge didn't go to sleep (port still there after 15 s)")


def _after_wake(badge, timeout_s):
    badge.wait_port(timeout_s)
    time.sleep(2)  # let main.py finish its stub cycle
    b = badge.Board()
    b.enter_raw()
    out = b.exec(AFTER_WAKE_CODE)
    return b, json.loads(out.decode().strip().splitlines()[-1])


def cmd_offset():
    badge = _badge()
    with badge.Board() as b:
        b.enter_raw()
        off, rtt = measure(b)
        print("badge-mac offset_ms=%.0f rtt_ms=%.0f mac=%s" % (off, rtt, time.strftime("%H:%M:%S")))


def cmd_setclock():
    badge = _badge()
    with badge.Board() as b:
        b.enter_raw()
        off, rtt = setclock(b)
        print("after set: badge-mac offset_ms=%.0f rtt_ms=%.0f" % (off, rtt))


def cmd_ntp():
    badge = _badge()
    with badge.Board() as b:
        b.fresh()
        b.exec("from cal import clock\nclock.set_rtc(clock.now_ms() - 30000)")  # 30 s off on purpose
        print("before:", "badge-mac offset_ms=%.0f" % measure(b)[0])
        print(b.exec(NTP_CODE, timeout_s=90).decode())
        off, rtt = measure(b)
        print("after NTP: badge-mac offset_ms=%.0f rtt_ms=%.0f" % (off, rtt))
        for line in _log_tail(b, 1500)[-8:]:
            print("  log:", line)


def cmd_timer(secs=120):
    badge = _badge()
    b = badge.Board()
    b.fresh()
    off, _ = setclock(b)
    print("clock set (%.0f ms); sleeping %d s with failed_wakes=2" % (off, secs))
    t_sleep = time.time()
    _sleep(b, secs, "timer test", failed=2)
    b, st = _after_wake(badge, secs + 120)
    t_port = time.time()
    off, _ = measure(b)
    tail = [l for l in _log_tail(b) if "boot:" in l or "s1test" in l or "sleep:" in l][-4:]
    b.close()
    print("woke: port back %.1f s after the sleep call (asked %d s); RTC-mac %.0f ms" % (t_port - t_sleep, secs, off))
    print("wake_reason:", st["wake"], "| BOOT:", st["boot"])
    print("rtc memory:", st["rtc"])
    print("status LED pin held through sleep: %s; released by import cal.power: %s"
          % (st["held1"] == 1, st["free1"] == 0))
    for l in tail:
        print("  log:", l)
    ok = st["wake"] == "timer" and st["rtc"].get("failed_wakes") == 2
    print("PASS" if ok else "FAIL")
    return ok


def cmd_button(safety_min=90):
    badge = _badge()
    b = badge.Board()
    b.fresh()
    setclock(b)
    _sleep(b, safety_min * 60, "button test", failed=0)
    t0 = time.time()
    print("\n  The badge is asleep. PRESS SW6 ONCE NOW: the button whose silkscreen says")
    print("  'Menu -', next to the broken User B. (It wakes by itself after %d min if not.)\n" % safety_min)
    b, st = _after_wake(badge, safety_min * 60 + 120)
    b.close()
    print("woke %.0f s after it went to sleep; wake_reason=%s" % (time.time() - t0, st["wake"]))
    ok = st["wake"] == "button"
    print("PASS: the SW6 press woke it" if ok else "FAIL: it woke by %s" % st["wake"])
    return ok


def cmd_usera(wait_min=60):
    """P0's leftover check: hold User A, press and release RESET, release User A
    -> boot.py logs setup_requested=True."""
    import glob
    import re

    badge = _badge()
    with badge.Board() as b:
        b.enter_raw()
        b.exec("from cal import log\nlog.info('s1test', 'usera: waiting for RESET with User A held')\nlog.flush()")
    print("\n  Hold USER A (SW4), press and release RESET, then release USER A.\n")
    deadline = time.time() + wait_min * 60
    while glob.glob("/dev/cu.usbmodem*") and time.time() < deadline:
        time.sleep(0.2)  # the reset drops the port
    if time.time() >= deadline:
        print("FAIL: no reset seen in %d min" % wait_min)
        return False
    badge.wait_port(120)
    time.sleep(3)
    with badge.Board() as b:
        b.enter_raw()
        lines = _log_tail(b, 3000)
    after = False
    boots = []
    for l in lines:
        if "usera: waiting" in l:
            after, boots = True, []
        elif after and "boot:" in l:
            boots.append(l)
    for l in boots:
        print("  log:", l)
    ok = bool(boots) and "setup_requested=True" in boots[0]
    print("PASS: setup_requested=True" if ok else "FAIL: %s" % (boots[0] if boots else "no boot line"))
    return ok


def cmd_drift_start(hours=6.0):
    badge = _badge()
    lk = badge.read_lock()
    secs = int(hours * 3600)
    if lk.get("until", 0) < time.time() + secs + 600:
        sys.exit("the lock must cover the whole sleep (+10 min): tools/badge.py lock --minutes %d"
                 % (secs // 60 + 30))
    b = badge.Board()
    b.fresh()
    off, rtt = setclock(b)
    t = time.time()
    state = {"mac_sleep": t, "secs": secs, "offset_at_start_ms": off, "target": t + secs}
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    with open(STATE, "w") as f:
        json.dump(state, f)
    _sleep(b, secs, "drift test", failed=1)
    print("asleep at %s for %.2f h; wake due %s (Mac time). Then: drift-check"
          % (time.strftime("%H:%M:%S", time.localtime(t)), hours,
             time.strftime("%H:%M:%S", time.localtime(t + secs))))


def cmd_drift_check():
    import re

    badge = _badge()
    with open(STATE) as f:
        st0 = json.load(f)
    b, st = _after_wake(badge, 3600)
    off, rtt = measure(b)
    lines = _log_tail(b, 6000)
    # NTP in the same (timer-woken) interpreter: power.note_sync logs the drift it learns
    try:
        out = b.exec(NTP_CODE, timeout_s=90).decode()
        print(out.strip())
        for l in _log_tail(b, 1500):
            if "drift:" in l or "ntp:" in l:
                print("  log:", l)
    except Exception as e:
        print("NTP step skipped:", e)
    b.close()
    # boot lines after the drift sleep: when (badge RTC) and why
    boots = []
    seen_sleep = False
    for l in lines:
        if "s1test" in l and "drift test" in l:
            seen_sleep, boots = True, []
        elif seen_sleep and "boot:" in l:
            m = re.match(r"(\d{4})-(\d\d)-(\d\d) (\d\d):(\d\d):(\d\d) \+(\d+)ms", l)
            wake = re.search(r"wake=(\w+)", l)
            if m:
                import calendar

                y, mo, d, hh, mi, ss, ms = (int(x) for x in m.groups())
                boots.append((calendar.timegm((y, mo, d, hh, mi, ss)) - int(ms) / 1000.0,
                              wake.group(1) if wake else "?"))
    res = dict(st0)
    res.update(offset_at_wake_ms=off, wake=st["wake"], rtc=st["rtc"], boots=boots)
    if boots:
        rtc_start, why = boots[0]
        real_start = rtc_start - off / 1000.0  # the chip's start, in Mac time
        res["late_s"] = real_start - st0["target"]
        res["first_wake"] = why
    drift = off - st0["offset_at_start_ms"]
    res["drift_ms"] = drift
    res["ppm"] = drift / (st0["secs"] * 1000) * 1e6
    with open(STATE, "w") as f:
        json.dump(res, f)
    print(json.dumps(res, indent=1))
    print("RTC drift over %.2f h: %+.0f ms (%+.0f ppm: positive = RTC fast); woke %s s after the target (%s)"
          % (st0["secs"] / 3600, drift, res["ppm"], "%+.0f" % res["late_s"] if "late_s" in res else "?",
             res.get("first_wake")))
    ok = res.get("first_wake") == "timer" and len(boots) == 1 and abs(res.get("late_s", 999)) <= 300
    print("PASS" if ok else "CHECK")


# ---------------------------------------------------------------- pytest


def test_board_snippets_compile():
    for code in (SLEEP_CODE % {"secs": 1, "msg": "x", "failed": 0, "synced": True},
                 AFTER_WAKE_CODE, NTP_CODE):
        compile(code, "<badge>", "exec")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "help"
    arg = float(sys.argv[3]) if len(sys.argv) > 3 and sys.argv[2] in ("--hours", "--minutes") else None
    fn = {"offset": cmd_offset, "setclock": cmd_setclock, "ntp": cmd_ntp, "timer": cmd_timer,
          "button": lambda: cmd_button(int(arg or 90)), "usera": lambda: cmd_usera(int(arg or 60)),
          "drift-start": lambda: cmd_drift_start(arg or 6.0),
          "drift-check": cmd_drift_check}.get(cmd)
    if fn is None:
        sys.exit(__doc__)
    r = fn()
    sys.exit(0 if r in (None, True) else 1)
