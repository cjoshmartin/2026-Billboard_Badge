# Runs first on every boot, including every wake from deep sleep. Keep it short.
import machine
import time

# User A (SW4, GPIO39) held at reset asks for Wi-Fi setup (D-11, D-19). Read it
# before anything else, while the finger is surely still on it. Never read
# User B (GPIO16): it's broken on this badge.
_ua = machine.Pin(39, machine.Pin.IN, machine.Pin.PULL_UP)
_setup = _ua.value() == 0
_t = time.ticks_ms()
del _ua

try:
    import cal
    from cal import contracts, log

    _rc = machine.reset_cause()
    _wr = machine.wake_reason()
    cal.BOOT.update(setup_requested=_setup, reset_cause=_rc, wake_reason=_wr, boot_ms=_t,
                    wake=contracts.wake_name(_rc, _wr))
    log.info("boot", wake=cal.BOOT["wake"], reset_cause=_rc, wake_reason=_wr,
             setup_requested=_setup)
except Exception as e:  # boot.py must never stop the board reaching the REPL
    import sys

    print("boot.py:", repr(e))
    sys.print_exception(e)
