"""The calendar's wake cycle (docs/calendar-plan.md section 2.1).

P0 SKELETON: every step is a stub that logs; I1 fills them in with the
tracks' modules. The cycle runs once per boot. With /data/dev.json
{"stay_awake": true} it returns to the REPL at the end instead of sleeping.

tools/badge.py skips this file once (it writes /data/dev_skip_main, then
resets) to get a clean interpreter without running a wake.

Stop it from the REPL: Ctrl-C at any time. The cycle is plain synchronous
code (no asyncio tasks are left queued), and the log is flushed on the way out.
Don't soft-reset (Ctrl-D) to start again: LVGL's state doesn't survive it, so
this file hard-resets instead. Use machine.reset() or tools/badge.py.
"""

import machine
import os
import time

import cal


def _ms():
    return time.ticks_diff(time.ticks_ms(), cal.BOOT.get("boot_ms", 0))


def step(name, msg="stub", **fields):
    from cal import log

    log.info("step", name + ": " + msg, ms=_ms(), **fields)


def wake_cycle():
    from cal import config
    from cal import contracts as C

    boot = cal.BOOT
    cfg = config.load_config()
    dev = config.load_dev()
    secrets = config.load_secrets()
    step("wake", "start", wake=boot.get("wake"), setup_requested=boot.get("setup_requested"),
         task_source=cfg["task_source"], stay_awake=dev.get("stay_awake"))

    # 1. Battery, before Wi-Fi: GPIO14 is on ADC2 (S1: power.battery_pct)
    battery = None
    step("battery", "stub (S1 power.battery_pct)", pct=battery)
    # 2. Below low_battery_pct: the charge-me screen once, then sleep (R1 + S1)
    step("low_battery", "stub (R1 screens.low_battery)", threshold=cfg["low_battery_pct"])
    # 3. Setup needed? No Wi-Fi saved, User A held at reset, or 3 failed wakes
    failed_wakes = 0  # S1: power.rtc_get("failed_wakes")
    wifi_saved = config.has_wifi(secrets)
    setup = bool(boot.get("setup_requested") or not wifi_saved
                 or failed_wakes >= C.FAILED_WAKES_FOR_SETUP)
    step("setup_check", "computed", setup_needed=setup, wifi_saved=wifi_saved,
         failed_wakes=failed_wakes)
    # 4. Captive portal, 10 min at most (W1: portal.run)
    step("portal", "stub (W1 portal.run)" if setup else "not needed")
    # 5. Join Wi-Fi (W1: wifi.join; P0's cal/wifi.py stub joins /data/dev_wifi.json)
    step("join_wifi", "stub (W1 wifi.join)")
    # 6. Set the clock from NTP (S1: clock.sync)
    step("ntp", "stub (S1 clock.sync)")
    # 7. TickTick token? (T1: ticktick.connected; the demo source is always connected)
    step("token_check", "stub (T1 ticktick.connected)", task_source=cfg["task_source"])
    # 8. Fetch tasks and save /data/tasks.json (C-1)
    step("fetch", "stub (I1: source_demo.write, T1: ticktick.fetch)")
    # 9. Draw; refresh only if the render hash changed (R1 screens.calendar, R2 refresh.update)
    step("render", "stub (R1 screens.calendar, R2 screens.refresh.update)")
    # 10. Next wake time and deep sleep (S1: clock.next_wake, power.sleep_until)
    step("next_wake", "stub (S1 clock.next_wake)", wake_times=",".join(cfg["wake_times"]))
    if dev.get("stay_awake"):
        step("sleep", "stay_awake is set in /data/dev.json: back to the REPL")
    else:
        step("sleep", "stub (S1 power.sleep_until): back to the REPL")


def main():
    import lvgl

    # `import lvgl` initialises LVGL, and a soft reset leaves its state pointing
    # into the wiped heap (a stale default display shows it). The next LVGL call
    # would crash, so start again with a hard reset.
    if lvgl.display_get_default() is not None:
        machine.reset()

    from cal import log

    try:
        wake_cycle()
    except KeyboardInterrupt:
        log.warn("main", "interrupted (Ctrl-C)")
    except Exception as e:
        log.exception("main", e)
    finally:
        log.info("main", "done", ms=_ms())
        log.flush()


try:
    os.remove("/data/dev_skip_main")  # contracts.DEV_SKIP_MAIN_PATH
    _skip = True
except OSError:
    _skip = False

if _skip:
    from cal import log

    log.info("main", "skipped once for tools/badge.py")
    log.flush()
else:
    main()
