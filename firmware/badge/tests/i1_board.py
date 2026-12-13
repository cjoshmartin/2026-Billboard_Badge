"""I1 board checks, run from the Mac (pytest only compiles the snippets: test_i1_board.py).

    export BADGE_WHO=<you>; PY=../../.venv/bin/python      # from a worktree
    $PY tools/badge.py lock --minutes 20
    $PY firmware/badge/tests/i1_board.py dev '{"stay_awake": true}'   # write /data/dev.json
    $PY firmware/badge/tests/i1_board.py wake                 # a RESET-like wake (machine.reset)
    $PY firmware/badge/tests/i1_board.py sleep timer 120      # deep sleep, timer wake 2 min later
    $PY firmware/badge/tests/i1_board.py sleep button         # deep sleep, a software SW6 press
    $PY firmware/badge/tests/i1_board.py usera                # reset with User A held (in software)
    $PY firmware/badge/tests/i1_board.py rtc '{"failed_wakes": 2}'   # set RTC-memory keys
    $PY firmware/badge/tests/i1_board.py badpsk | goodpsk     # break / restore the saved Wi-Fi password
    $PY firmware/badge/tests/i1_board.py wdt                  # the watchdog fires on a hang

Each wake check waits for the wake to finish at the REPL (dev.json stay_awake
must be true: the sleep here bypasses it for this one sleep only, like S1's)
and prints the log lines it wrote. A "button" sleep forces the RTC pull-down
on GPIO15 instead of the pull-up, so ext0 sees the pin low and wakes at once:
the same wake as a real SW6 press (S1 saw this by accident).
"""

import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, os.path.join(REPO, "tools"))

MARK = "i1test"

SLEEP_CODE = """
from cal import power, clock, log
from machine import mem32
power._stay_awake = lambda: False
if %(button)s:
    _arm = power.arm_button
    def _press():
        _arm()
        v = mem32[power._X32P_PAD_REG]
        mem32[power._X32P_PAD_REG] = (v | power._X32P_RDE) & ~power._X32P_RUE
    power.arm_button = _press
log.info(%(mark)r, %(msg)r)
power.sleep_until(clock.now() + %(secs)d)
"""

USERA_CODE = """
from machine import Pin
from cal import log
log.info(%(mark)r, %(msg)r)
log.flush()
Pin(39, Pin.OUT, value=0, hold=True)
import machine
machine.reset()
"""

USERA_RELEASE = """
from machine import Pin
Pin(39, Pin.IN, Pin.PULL_UP, hold=False)
"""

WAKE_CODE = """
from cal import log
log.info(%(mark)r, %(msg)r)
log.flush()
import machine
machine.reset()
"""

BADPSK_CODE = """
import os, json
from cal import config
if 'secrets.good.json' not in os.listdir('/data'):
    s = config.load_secrets()
    config._write_json('/data/secrets.good.json', s)
s = config.load_secrets()
s['wifi'][0]['psk'] = 'not-the-password-%(n)s'
config.save_secrets(s)
print('saved password broken for', s['wifi'][0]['ssid'])
"""

GOODPSK_CODE = """
import os
os.rename('/data/secrets.good.json', '/data/secrets.json')
print('secrets.json restored')
"""

WDT_CODE = """
import main, time
main.WDT_MS = 6000
from cal import log
log.info(%(mark)r, 'wdt: held for 10 s, then a hang')
log.flush()
w = main.Watchdog(True)
w.hold(10)
for i in range(40):
    print('alive', i)
    time.sleep(1)
"""

TAIL_CODE = """
f = open('/data/log.txt'); t = f.read(); f.close()
i = t.rfind(%(msg)r)
print(t[t.rfind(chr(10), 0, i) + 1:] if i >= 0 else t[-3000:])
"""


def _badge():
    import badge

    badge.require_lock(os.environ.get("BADGE_WHO"))
    return badge


def _send_and_follow(code, msg, follow_s, port_s=200):
    """Run code that ends in a reset or a sleep, wait for the wake to finish at
    the REPL, then print the log from our marker on."""
    badge = _badge()
    with badge.Board() as b:
        b.enter_raw()
        b.exec_no_follow(code)
        time.sleep(1.5)
    t0 = time.time()
    badge.wait_port(port_s, settle_s=0.0)
    print("[i1_board] port back after %.1f s" % (time.time() - t0))
    with badge.Board() as b:
        seen = badge.follow_boot(b, follow_s)
        print("\n[i1_board] REPL answered" if seen else "\n[i1_board] no REPL yet")
        b.enter_raw()
        print(b.exec(TAIL_CODE % {"msg": msg}, 30).decode(errors="replace"))
    return seen


def run_code(code, timeout=60):
    badge = _badge()
    with badge.Board() as b:
        b.enter_raw()
        return b.exec(code, timeout).decode(errors="replace")


def main(argv):
    if not argv:
        print(__doc__)
        return 2
    cmd = argv[0]
    msg = "%s %s %d" % (MARK, cmd, int(time.time()))
    if cmd == "dev":
        doc = json.loads(argv[1])
        print(run_code("from cal import config\nconfig.save_dev(%r)\nprint(config.load_dev())" % (doc,)))
    elif cmd == "rtc":
        doc = json.loads(argv[1])
        print(run_code("from cal import power\npower.rtc_update(**%r)\nprint(power.rtc_all())" % (doc,)))
    elif cmd == "wake":
        _send_and_follow(WAKE_CODE % {"mark": MARK, "msg": msg}, msg, float(argv[1]) if len(argv) > 1 else 120)
    elif cmd == "sleep":
        kind = argv[1]
        secs = int(argv[2]) if len(argv) > 2 else 600
        follow = float(argv[3]) if len(argv) > 3 else 120
        code = SLEEP_CODE % {"button": kind == "button", "secs": secs, "mark": MARK, "msg": msg}
        _send_and_follow(code, msg, follow, port_s=secs + 120)
    elif cmd == "usera":
        follow = float(argv[1]) if len(argv) > 1 else 900
        try:
            _send_and_follow(USERA_CODE % {"mark": MARK, "msg": msg}, msg, follow)
        finally:
            print(run_code(USERA_RELEASE + "print('User A released')"))
    elif cmd == "badpsk":
        print(run_code(BADPSK_CODE % {"n": int(time.time()) % 1000}))
    elif cmd == "goodpsk":
        print(run_code(GOODPSK_CODE))
    elif cmd == "wdt":
        badge = _badge()
        with badge.Board() as b:
            b.enter_raw()
            b.exec_no_follow(WDT_CODE % {"mark": MARK})
            t0 = time.time()
            try:
                b.read_until(b"\x04", 40, echo=badge._stream_out)
            except Exception as e:  # the port goes away with the reset
                print("\n[i1_board] port closed: %r" % (e,))
        print("\n[i1_board] output ended after %.1f s" % (time.time() - t0))
        badge.wait_port(60, settle_s=0.0)
        time.sleep(15)  # let the wake after the watchdog reset run (stay_awake: REPL)
        print(run_code(TAIL_CODE % {"msg": "wdt: held"}))
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
