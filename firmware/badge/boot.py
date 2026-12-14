# C1 update guard: keep these lines first (cal/remote.py checks for them).
_fw = None
try:
    import os
    try:
        os.stat("/upd/state.json")
        _go = True
    except OSError:
        _go = False
    if _go:
        import fwguard
        _fw = fwguard.boot()
except Exception as _e:
    print("fwguard:", repr(_e))

# Runs first on every boot, including every wake from deep sleep. Keep it short.
import machine
import time

# User A (SW4, GPIO39) held at reset asks for Wi-Fi setup (D-11, D-19). Read it
# straight after the update guard (one os.stat), while the finger is surely
# still on it. Never read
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
    _wake = contracts.wake_name(_rc, _wr)
    # D-41: a person started this wake (SW6, RESET, power-on): start the dim
    # blue chase now, before main.py's imports and Wi-Fi, so it shows within
    # about a second. Not for a timer or watchdog wake, and not when
    # tools/badge.py resets for a clean interpreter (main.py is skipped then).
    _leds = _wake in ("button", "reset", "power_on") and _rc != 3  # 3: machine.WDT_RESET
    if isinstance(_fw, dict):
        # C1: the first boot of a new version, after fwguard's swap and reset:
        # carry on as the wake that installed it (a timer wake stays dark)
        _wake = _fw.get("wake") or _wake
        _leds = bool(_fw.get("leds"))
    if _leds:
        try:
            import os

            os.stat("/data/dev_skip_main")
            _leds = False
        except OSError:
            pass
    if _leds:
        from cal import power  # first: releases the pins held through sleep

        power.leds_busy(True)
    cal.BOOT.update(setup_requested=_setup, reset_cause=_rc, wake_reason=_wr, boot_ms=_t,
                    wake=_wake, leds=_leds, updated=isinstance(_fw, dict))
    log.info("boot", wake=_wake, reset_cause=_rc, wake_reason=_wr, setup_requested=_setup,
             leds=_leds, ms=time.ticks_ms())
except Exception as e:  # boot.py must never stop the board reaching the REPL
    import sys

    print("boot.py:", repr(e))
    sys.print_exception(e)
