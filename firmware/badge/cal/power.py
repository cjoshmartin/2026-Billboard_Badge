"""Power (C-6): battery, deep sleep, RTC memory, LEDs.

    power.release_holds()          first thing on every wake (also done on import)
    power.battery_pct() -> int|None    BEFORE Wi-Fi: GPIO14 is on ADC2
    power.on_usb() -> bool|None        from the same reading
    power.rtc_get(key) / rtc_set(key, value)
    power.wake_reason() -> "timer" | "button" | "reset" | "power_on"
    power.resleep_if_early()       after clock.sync(): a timer wake >2 min early sleeps again
    power.leds_busy(on)            the LED bar while a wake works (D-41 chase; D-29 blink)
    power.leds_flash(ok)           D-41: green (worked) or red (failed), then dark
    power.sleep_until(epoch)       LEDs, panel, Wi-Fi off; GPIO15 + timer armed; deep sleep

Epochs are Unix seconds (cal/clock.py).

Battery sense (plan 1, P0 handoff): GPIO14 = BAT_SENS, the middle of R9/R10
(10 k + 10 k, ratio 1/2) on the LDO's input. On battery that's the cell (the
PFET drop is a few mV); on USB it's VBUS through a 1N5819W, measured 4.34 V
(2.17 V at the pin), above any LiPo. USB_MV splits the two.

Deep sleep pins: the 8 WS2812s (GPIO38 data), the status LED (GPIO1, active
low) and EPD_PWR_EN (GPIO48) are driven to "off" and **held** through sleep,
so nothing floats. A hold outlives the wake, so release_holds() lets go of
them before anything drives those pins again (lib/epd's panel power would
otherwise stay stuck off). Importing this module does it.

GPIO15 wake (SW6, D-33): MicroPython's esp32.wake_on_ext0 doesn't set the RTC
pad's pull-up, and the pin has no external one, so it floats and wakes the
chip at once (seen on the badge, 2026-12-12). arm_button() sets the RTC IO
pull-up (RTC_IO_XTAL_32P_PAD_REG bit 27, ESP32-S3 TRM) by register, which the
RTC domain keeps through deep sleep.
"""

import json
import time

from cal import contracts as C

BATT_SENSE_PIN = 14
LED_DATA_PIN = 38
NUM_LEDS = 8
STATUS_LED_PIN = 1  # active low
EPD_PWR_PIN = 48
BUTTON_PIN = C.UPDATE_BUTTON_GPIO  # 15
HELD_PINS = (STATUS_LED_PIN, LED_DATA_PIN, EPD_PWR_PIN)

DIVIDER = 2  # R9 = R10 = 10 k
USB_MV = 4270  # regulator input above this: USB (seen 4.31 to 4.34 V); a full cell is <= 4.20 V
ADC_SAMPLES = 16

# Single-cell LiPo, resting voltage -> % (4.20 V full, MCP73831-2; a common
# 1C-discharge curve for LiCoO2/LiPo pouch cells). Linear between points.
CURVE = (
    (4200, 100), (4150, 95), (4110, 90), (4080, 85), (4020, 80), (3980, 75),
    (3950, 70), (3910, 65), (3870, 60), (3850, 55), (3840, 50), (3820, 45),
    (3800, 40), (3790, 35), (3770, 30), (3750, 25), (3730, 20), (3710, 15),
    (3690, 10), (3610, 5), (3300, 0),
)

RTC_MEM_MAX = 2048  # MICROPY_HW_RTC_USER_MEM_MAX on this build
# Private RTC keys (C-6's are failed_wakes, render_hash, low_batt_shown):
#   _wake_at   the wake time asked for (Unix s)     _slept_at  when it slept (Unix s)
#   _sleep_ms  the timer it set                     _synced    _slept_at came from NTP
#   _rate_ppm  learned deep-sleep clock error (real/RTC - 1, ppm; DEFAULT_RATE_PPM until then)
RATE_LIMIT_PPM = 50000  # ignore anything past 5 %
# Until a wake has measured it against NTP (power loss clears RTC memory), use
# this badge's measured deep-sleep clock error: its RTC slow clock runs fast,
# so a timer sleep ends early and the RTC reads ahead on waking (S1 handoff).
DEFAULT_RATE_PPM = -8700  # 2 h sleep: RTC +62.9 s (8 729 ppm fast); 2 to 8 min sleeps read ~5 800
MIN_SLEEP_S = 5
MAX_SLEEP_S = 7 * 86400

LED_BUSY_COLOR = (2, 1, 0)  # (r, g, b) 0..255: D-29's dim warm blink
LED_BUSY_MS = 500  # on 0.5 s, off 0.5 s
LED_CHASE_COLOR = (0, 0, 6)  # D-41: dim blue chase while a button/RESET wake works
LED_CHASE_MS = 80
LED_OK_COLOR = (0, 6, 0)  # D-41: short green flash, it worked
LED_FAIL_COLOR = (6, 0, 0)  # D-41: short red flash, Wi-Fi or the fetch failed
LED_FLASH_MS = 600
LED_TIMER_ID = 3

# RTC IO pad register for GPIO15 (XTAL_32K_P) on the ESP32-S3
_X32P_PAD_REG = 0x600084C0
_X32P_RUE = 1 << 27
_X32P_RDE = 1 << 28

last = None  # the last battery reading: {"mv", "pct", "usb"}, for logs
_synced = False  # clock.sync() set the RTC from NTP in this boot

# ---------------------------------------------------------------- pure helpers


def pct_from_mv(mv):
    """Cell voltage (mV) -> 0..100 along CURVE."""
    if mv is None:
        return None
    if mv >= CURVE[0][0]:
        return 100
    for (v1, p1), (v0, p0) in zip(CURVE, CURVE[1:]):
        if mv >= v0:
            return int(p0 + (p1 - p0) * (mv - v0) / (v1 - v0) + 0.5)
    return 0


def is_usb_mv(mv):
    return mv is not None and mv >= USB_MV


def sleep_ms_for(seconds, rate_ppm=0):
    """Timer ms that lasts `seconds` of real time on a clock that runs
    rate_ppm fast (real = RTC * (1 + ppm/1e6))."""
    seconds = max(MIN_SLEEP_S, min(MAX_SLEEP_S, seconds))
    return int(seconds * 1000 * 1000000 // (1000000 + rate_ppm))


def learn_rate(old_ppm, rtc_elapsed_ms, real_elapsed_ms):
    """New clock-error estimate (ppm) after a sleep, or old_ppm if the sleep was
    too short to tell. Weighted 1/2 toward the new measurement."""
    if rtc_elapsed_ms < 10 * 60 * 1000:
        return old_ppm
    ppm = int((real_elapsed_ms - rtc_elapsed_ms) * 1000000 // rtc_elapsed_ms)
    if abs(ppm) > RATE_LIMIT_PPM:
        return old_ppm
    if old_ppm is None:
        return ppm
    return (old_ppm + ppm) // 2


# ---------------------------------------------------------------- pins


def release_holds():
    """Let go of the pins sleep_until() held (only the hold: a pin's mode and
    level are left alone, so this is safe even after the display is set up),
    and put GPIO15 back to a digital input. Costs well under 1 ms."""
    try:
        import esp32
        from machine import Pin

        esp32.gpio_deep_sleep_hold(False)
        for n in HELD_PINS:
            Pin(n, hold=False)
        Pin(BUTTON_PIN, Pin.IN, Pin.PULL_UP)
    except Exception:
        pass


def status_led_off():
    from machine import Pin

    Pin(STATUS_LED_PIN, Pin.OUT, value=1)


def _neopixel():
    import neopixel
    from machine import Pin

    return neopixel.NeoPixel(Pin(LED_DATA_PIN), NUM_LEDS)


def leds_off():
    np = _neopixel()
    np.fill((0, 0, 0))
    np.write()


_timer = None
_blink = {"step": 0, "np": None, "mode": "chase", "color": (0, 0, 0)}


def chase_frame(step, color, n=NUM_LEDS):
    """The LED values for one step of the chase: one lit LED walking along the
    bar and back (pure, for tests)."""
    period = 2 * n - 2 if n > 1 else 1
    k = step % period
    pos = k if k < n else period - k
    return [color if i == pos else (0, 0, 0) for i in range(n)]


def _tick(_t):
    b = _blink
    b["step"] += 1
    try:
        np = b["np"]
        if b["mode"] == "chase":
            for i, c in enumerate(chase_frame(b["step"], b["color"])):
                np[i] = c
        else:  # blink
            np.fill(b["color"] if b["step"] % 2 else (0, 0, 0))
        np.write()
    except Exception:
        pass


def leds_busy(on, mode="chase", color=None, period_ms=None):
    """The LED bar while a wake works: on=True starts it, on=False stops it and
    leaves the bar dark. Runs from a hardware timer (Timer 3), so it keeps going
    while the wake joins Wi-Fi, fetches and draws; start it before Wi-Fi.

    mode "chase" (D-41: a dim blue dot walking along the bar, 80 ms a step) or
    "blink" (D-29's dim on/off, 500 ms). D-41 lights it only on button and RESET
    wakes; that choice is I1's."""
    global _timer
    from machine import Timer

    if on:
        if _timer is not None:
            leds_busy(False)
        chase = mode == "chase"
        _blink["np"] = _neopixel()
        _blink["mode"] = mode
        _blink["color"] = color or (LED_CHASE_COLOR if chase else LED_BUSY_COLOR)
        _blink["step"] = -1
        _tick(None)
        _timer = Timer(LED_TIMER_ID)
        _timer.init(period=period_ms or (LED_CHASE_MS if chase else LED_BUSY_MS),
                    mode=Timer.PERIODIC, callback=_tick)
    else:
        if _timer is not None:
            _timer.deinit()
            _timer = None
        leds_off()


def leds_flash(ok, ms=LED_FLASH_MS, color=None):
    """D-41's end of a button/RESET wake: stop the chase, the whole bar green
    (ok) or red (Wi-Fi or fetch failed) for `ms`, then dark. Blocks for `ms`."""
    leds_busy(False)
    np = _neopixel()
    np.fill(color or (LED_OK_COLOR if ok else LED_FAIL_COLOR))
    np.write()
    time.sleep_ms(ms) if hasattr(time, "sleep_ms") else time.sleep(ms / 1000)
    np.fill((0, 0, 0))
    np.write()


# ---------------------------------------------------------------- battery


def _wifi_active():
    """Is the radio on? (Then ADC2 is the Wi-Fi driver's.)"""
    try:
        import network

        for i in (network.STA_IF, network.AP_IF):
            if network.WLAN(i).active():
                return True
    except Exception:
        return True  # can't tell: don't trust ADC2
    return False


def battery_mv(samples=ADC_SAMPLES):
    """Regulator input in mV (the cell, or USB), or None if Wi-Fi is on or the
    read fails. The median of `samples` calibrated reads."""
    if _wifi_active():
        return None
    try:
        from machine import ADC, Pin

        adc = ADC(Pin(BATT_SENSE_PIN), atten=ADC.ATTN_11DB)
        vals = sorted(adc.read_uv() for _ in range(samples))
    except Exception:
        return None
    mid = vals[len(vals) // 2]
    mv = mid * DIVIDER // 1000
    if not 2500 <= mv <= 5500:  # nothing real reads like this
        return None
    return mv


def battery():
    """{"mv", "pct", "usb"} now, or None (read before Wi-Fi!). On USB the pin
    reads USB, not the cell, so pct is 100 there (charging or full)."""
    global last
    mv = battery_mv()
    if mv is None:
        return None
    usb = is_usb_mv(mv)
    last = {"mv": mv, "pct": 100 if usb else pct_from_mv(mv), "usb": usb}
    return last


def battery_pct():
    """0..100, or None if it can't be read (Wi-Fi on). Call it before Wi-Fi."""
    b = battery()
    return None if b is None else b["pct"]


def on_usb():
    """True on USB power, False on battery, None if it can't be read now (Wi-Fi
    on): then the last reading's answer, if there was one this boot."""
    b = battery()
    if b is None:
        return last["usb"] if last else None
    return b["usb"]


# ---------------------------------------------------------------- RTC memory


def _rtc():
    from machine import RTC

    return RTC()


def rtc_all():
    """The whole RTC-memory blob as a dict ({} after power loss or junk)."""
    try:
        raw = _rtc().memory()
        if not raw:
            return {}
        d = json.loads(raw)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def _rtc_save(d):
    data = json.dumps(d).encode()
    if len(data) > RTC_MEM_MAX:
        raise ValueError("RTC memory: %d bytes, at most %d" % (len(data), RTC_MEM_MAX))
    _rtc().memory(data)


def rtc_get(key, default=None):
    """A value kept in RTC memory (survives deep sleep and resets, not power
    loss). C-6 keys: failed_wakes, render_hash, low_batt_shown."""
    return rtc_all().get(key, default)


def rtc_set(key, value):
    """Keep a JSON-able value in RTC memory; None deletes the key."""
    d = rtc_all()
    if value is None:
        d.pop(key, None)
    else:
        d[key] = value
    _rtc_save(d)


def rtc_update(**kv):
    """Set several keys in one write (None deletes)."""
    d = rtc_all()
    for k, v in kv.items():
        if v is None:
            d.pop(k, None)
        else:
            d[k] = v
    _rtc_save(d)


def rtc_clear():
    _rtc().memory(b"")


# ---------------------------------------------------------------- wake


def wake_reason():
    """What started this boot: "timer", "button" (SW6), "reset" or "power_on"."""
    try:
        import cal

        w = cal.BOOT.get("wake")
        if w in C.WAKE_REASONS:
            return w
    except Exception:
        pass
    import machine

    return C.wake_name(machine.reset_cause(), machine.wake_reason())


def note_sync(rtc_ms, true_ms):
    """clock.sync() calls this with the RTC's time just before it was set and
    the NTP time. After a timer sleep it logs the drift and updates _rate_ppm."""
    global _synced
    from cal import log

    _synced = True
    d = rtc_all()
    slept_at = d.get("_slept_at")
    if slept_at is None:
        return
    changes = {"_slept_at": None, "_synced": None}
    if d.get("_synced") and wake_reason() == "timer":
        start_ms = slept_at * 1000
        rtc_elapsed = rtc_ms - start_ms
        real_elapsed = true_ms - start_ms
        old = d.get("_rate_ppm")
        new = learn_rate(old, rtc_elapsed, real_elapsed)
        wake_at = d.get("_wake_at")
        log.info("drift", "after sleep", slept_s=rtc_elapsed // 1000, drift_ms=rtc_ms - true_ms,
                 ppm=None if rtc_elapsed < 600000 else (real_elapsed - rtc_elapsed) * 1000000 // rtc_elapsed,
                 rate_ppm=new, late_s=None if wake_at is None else true_ms // 1000 - wake_at)
        if new is not None:
            changes["_rate_ppm"] = new
    rtc_update(**changes)


def resleep_if_early(now_epoch=None, early_s=None):
    """Brief item 6. Call after clock.sync() succeeded: if this is a timer wake
    more than 2 min before the wake time asked for, sleep again for the rest
    (doesn't return, unless stay_awake is set). Returns how early (s) it is,
    or None if there's no timer target to compare with."""
    from cal import clock, log

    early_s = clock.EARLY_S if early_s is None else early_s
    target = rtc_get("_wake_at")
    if target is None or wake_reason() != "timer":
        return None
    early = clock.early_by(target, now_epoch)
    if early > early_s:
        log.info("wake", "early: sleeping again", early_s=early, target=target)
        sleep_until(target, now_epoch=now_epoch, synced=True)
    return early


def arm_button():
    """GPIO15 (SW6) low wakes the chip (D-33), with its RTC pull-up on."""
    import esp32
    from machine import Pin, mem32

    p = Pin(BUTTON_PIN, Pin.IN, Pin.PULL_UP)
    esp32.wake_on_ext0(pin=p, level=esp32.WAKEUP_ALL_LOW)
    v = mem32[_X32P_PAD_REG]
    mem32[_X32P_PAD_REG] = (v | _X32P_RUE) & ~_X32P_RDE


def _stay_awake():
    try:
        from cal import config

        return bool(config.load_dev().get("stay_awake"))
    except Exception:
        return False


def sleep_until(epoch, now_epoch=None, synced=None):
    """Deep sleep until `epoch` (Unix s) or a press of SW6. LEDs and the status
    LED off, panel power off, Wi-Fi off, then machine.deepsleep(). Never
    returns, except with /data/dev.json {"stay_awake": true}: then it logs
    what it would have done and returns False.

    `synced`: whether the clock was set by NTP this wake (default: if
    clock.sync() ran); only then is the next wake used to learn the drift."""
    from cal import clock, log

    now_s = clock.now() if now_epoch is None else int(now_epoch)
    d = rtc_all()
    rate = d.get("_rate_ppm")
    if rate is None:
        rate = DEFAULT_RATE_PPM
    ms = sleep_ms_for(int(epoch) - now_s, rate)
    if synced is None:
        synced = _synced
    if _stay_awake():
        log.info("sleep", "stay_awake set: not sleeping", until=int(epoch), ms=ms)
        log.flush()
        return False
    d.update(_wake_at=int(epoch), _slept_at=now_s, _sleep_ms=ms, _synced=bool(synced))
    _rtc_save(d)
    log.info("sleep", "deep sleep", until=int(epoch), ms=ms, rate_ppm=rate)

    import esp32
    import machine
    from machine import Pin

    try:
        leds_busy(False)
    except Exception:
        pass
    try:
        from cal import wifi

        wifi.off()
    except Exception:
        pass
    try:
        import network

        network.WLAN(network.AP_IF).active(False)
    except Exception:
        pass
    Pin(STATUS_LED_PIN, Pin.OUT, value=1, hold=True)
    Pin(LED_DATA_PIN, Pin.OUT, value=0, hold=True)
    Pin(EPD_PWR_PIN, Pin.OUT, value=0, hold=True)
    arm_button()
    esp32.gpio_deep_sleep_hold(True)
    log.flush()
    machine.deepsleep(ms)


release_holds()
