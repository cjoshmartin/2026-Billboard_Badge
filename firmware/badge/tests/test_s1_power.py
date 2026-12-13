"""S1: cal/power.py: battery curve, USB detection, RTC memory, the sleep path."""

import json
import sys
from unittest import mock

import pytest

from cal import power


class FakeRTC:
    def __init__(self, data=b""):
        self.data = data

    def memory(self, data=None):
        if data is None:
            return self.data
        if len(data) > 2048:
            raise ValueError("buffer too long")
        self.data = bytes(data)


@pytest.fixture(autouse=True)
def _log_to_tmp(tmp_path, monkeypatch):
    from cal import log

    monkeypatch.setattr(log, "path", str(tmp_path / "log.txt"))
    monkeypatch.setattr(log, "echo", False)


@pytest.fixture
def rtc(monkeypatch):
    r = FakeRTC()
    monkeypatch.setattr(power, "_rtc", lambda: r)
    return r


@pytest.fixture
def boot(monkeypatch):
    import cal

    b = {}
    monkeypatch.setattr(cal, "BOOT", b)
    return b


# ---------------------------------------------------------------- battery


def test_curve_ends_and_monotonic():
    assert power.pct_from_mv(4300) == 100
    assert power.pct_from_mv(4200) == 100
    assert power.pct_from_mv(3300) == 0
    assert power.pct_from_mv(3000) == 0
    assert power.pct_from_mv(3690) == 10  # D-31's threshold sits at 3.69 V
    assert power.pct_from_mv(3840) == 50
    assert power.pct_from_mv(None) is None
    prev = 101
    for mv in range(4300, 2999, -5):
        p = power.pct_from_mv(mv)
        assert 0 <= p <= 100 and p <= prev
        prev = p


def test_usb_threshold():
    assert power.is_usb_mv(4340)  # P0's reading on USB (2171 mV at the pin)
    assert power.is_usb_mv(4310)
    assert not power.is_usb_mv(4200)  # a full cell
    assert not power.is_usb_mv(3700)
    assert not power.is_usb_mv(None)


def test_battery_reads_usb_and_cell(monkeypatch):
    monkeypatch.setattr(power, "_wifi_active", lambda: False)
    monkeypatch.setattr(power, "battery_mv", lambda samples=16: 4338)
    assert power.battery() == {"mv": 4338, "pct": 100, "usb": True}
    assert power.battery_pct() == 100 and power.on_usb() is True
    monkeypatch.setattr(power, "battery_mv", lambda samples=16: 3840)
    assert power.battery() == {"mv": 3840, "pct": 50, "usb": False}
    assert power.on_usb() is False


def test_battery_mv_none_after_wifi(monkeypatch):
    monkeypatch.setattr(power, "_wifi_active", lambda: True)
    assert power.battery_mv() is None
    assert power.battery_pct() is None


def test_battery_mv_median_and_divider(monkeypatch):
    machine = sys.modules["machine"]
    adc = mock.MagicMock()
    vals = iter([2169000] * 8 + [2000] + [2164000] * 7)
    adc.read_uv.side_effect = lambda: next(vals)
    monkeypatch.setattr(machine, "ADC", mock.MagicMock(return_value=adc), raising=False)
    monkeypatch.setattr(power, "_wifi_active", lambda: False)
    assert power.battery_mv() == 4338  # median 2.169 V x 2


def test_battery_mv_junk_is_none(monkeypatch):
    machine = sys.modules["machine"]
    adc = mock.MagicMock()
    adc.read_uv.return_value = 100000  # 0.1 V: not a battery
    monkeypatch.setattr(machine, "ADC", mock.MagicMock(return_value=adc), raising=False)
    monkeypatch.setattr(power, "_wifi_active", lambda: False)
    assert power.battery_mv() is None
    adc.read_uv.side_effect = OSError("ESP_ERR_TIMEOUT")
    assert power.battery_mv() is None


def test_on_usb_after_wifi_uses_the_last_reading(monkeypatch):
    monkeypatch.setattr(power, "_wifi_active", lambda: False)
    monkeypatch.setattr(power, "battery_mv", lambda samples=16: 4338)
    power.battery()
    monkeypatch.setattr(power, "battery_mv", lambda samples=16: None)
    assert power.battery_pct() is None
    assert power.on_usb() is True


# ---------------------------------------------------------------- RTC memory


def test_rtc_memory_round_trip(rtc):
    assert power.rtc_get("failed_wakes") is None
    assert power.rtc_get("failed_wakes", 0) == 0
    power.rtc_set("failed_wakes", 2)
    power.rtc_set("render_hash", "ab12")
    power.rtc_set("low_batt_shown", True)
    assert json.loads(rtc.data) == {"failed_wakes": 2, "render_hash": "ab12", "low_batt_shown": True}
    assert power.rtc_get("failed_wakes") == 2
    power.rtc_set("render_hash", None)
    assert "render_hash" not in power.rtc_all()
    power.rtc_update(a=1, failed_wakes=None)
    assert power.rtc_all() == {"low_batt_shown": True, "a": 1}
    power.rtc_clear()
    assert power.rtc_all() == {}


def test_rtc_memory_junk_and_limit(rtc):
    rtc.data = b"\xff\x00garbage"
    assert power.rtc_all() == {}
    rtc.data = b"[1, 2]"
    assert power.rtc_all() == {}
    with pytest.raises(ValueError):
        power.rtc_set("big", "x" * 3000)


# ---------------------------------------------------------------- wake reason, drift


def test_wake_reason_from_boot(boot):
    boot["wake"] = "button"
    assert power.wake_reason() == "button"


def test_wake_reason_without_boot(boot, monkeypatch):
    machine = sys.modules["machine"]
    monkeypatch.setattr(machine, "reset_cause", lambda: 4, raising=False)
    monkeypatch.setattr(machine, "wake_reason", lambda: 4, raising=False)
    assert power.wake_reason() == "timer"
    monkeypatch.setattr(machine, "wake_reason", lambda: 2, raising=False)
    assert power.wake_reason() == "button"


def test_sleep_ms_for_and_rate():
    assert power.sleep_ms_for(3600) == 3600000
    assert power.sleep_ms_for(3600, 1000) == 3596403  # clock 0.1 % fast -> ask for less
    assert power.sleep_ms_for(3600, -1000) == 3603603
    assert power.sleep_ms_for(-50) == power.MIN_SLEEP_S * 1000
    assert power.sleep_ms_for(10 ** 9) == power.MAX_SLEEP_S * 1000


def test_learn_rate():
    six_h = 6 * 3600 * 1000
    assert power.learn_rate(None, six_h, six_h + 21600) == 1000  # 21.6 s real extra over 6 h
    assert power.learn_rate(1000, six_h, six_h) == 500
    assert power.learn_rate(700, 60000, 70000) == 700  # too short
    assert power.learn_rate(700, six_h, six_h * 2) == 700  # absurd


def test_note_sync_learns_after_a_timer_sleep(rtc, boot):
    boot["wake"] = "timer"
    slept = 1797094800
    rtc.data = json.dumps({"_slept_at": slept, "_synced": True, "_wake_at": slept + 21600,
                           "failed_wakes": 1}).encode()
    true_ms = (slept + 21600 + 30) * 1000
    rtc_ms = true_ms - 21600  # the RTC fell 21.6 s behind: it runs 0.1 % slow
    power.note_sync(rtc_ms, true_ms)
    d = power.rtc_all()
    assert 990 <= d["_rate_ppm"] <= 1000 and d["failed_wakes"] == 1
    assert "_slept_at" not in d and "_synced" not in d


def test_note_sync_ignores_button_wakes(rtc, boot):
    boot["wake"] = "button"
    rtc.data = json.dumps({"_slept_at": 1797094800, "_synced": True}).encode()
    power.note_sync(1797100000000, 1797100500000)
    assert "_rate_ppm" not in power.rtc_all() and "_slept_at" not in power.rtc_all()


def test_resleep_if_early(rtc, boot, monkeypatch):
    calls = []
    monkeypatch.setattr(power, "sleep_until", lambda e, now_epoch=None, synced=None: calls.append(e))
    boot["wake"] = "timer"
    rtc.data = json.dumps({"_wake_at": 10000}).encode()
    assert power.resleep_if_early(now_epoch=10000 - 300) == 300
    assert calls == [10000]
    assert power.resleep_if_early(now_epoch=10000 - 90) == 90  # under 2 min: carry on
    assert power.resleep_if_early(now_epoch=10000 + 200) == -200  # late
    assert calls == [10000]
    boot["wake"] = "button"
    assert power.resleep_if_early(now_epoch=1000) is None


# ---------------------------------------------------------------- sleep path


def _patch_machine(monkeypatch):
    machine = sys.modules["machine"]
    esp32 = sys.modules["esp32"]
    events = []
    monkeypatch.setattr(machine, "deepsleep", lambda ms: events.append(("deepsleep", ms)), raising=False)
    monkeypatch.setattr(esp32, "gpio_deep_sleep_hold", lambda on: events.append(("hold_all", on)),
                        raising=False)
    monkeypatch.setattr(power, "arm_button", lambda: events.append(("arm",)))
    monkeypatch.setattr(power, "leds_busy", lambda on: events.append(("leds", on)))
    return events


def test_sleep_until_uses_the_default_rate(rtc, monkeypatch):
    events = _patch_machine(monkeypatch)
    monkeypatch.setattr(power, "_stay_awake", lambda: False)
    power.sleep_until(1797094800 + 6 * 3600, now_epoch=1797094800, synced=False)
    assert events[-1] == ("deepsleep", power.sleep_ms_for(6 * 3600, power.DEFAULT_RATE_PPM))
    assert events[-1][1] > 6 * 3600 * 1000  # the clock runs fast: ask for more
    assert power.rtc_all()["_synced"] is False


def test_sleep_until_stay_awake_returns(rtc, monkeypatch):
    events = _patch_machine(monkeypatch)
    monkeypatch.setattr(power, "_stay_awake", lambda: True)
    assert power.sleep_until(2000, now_epoch=1000) is False
    assert events == []
    assert "_wake_at" not in power.rtc_all()


def test_sleep_until_sleeps(rtc, monkeypatch):
    events = _patch_machine(monkeypatch)
    monkeypatch.setattr(power, "_stay_awake", lambda: False)
    wifi_off = []
    from cal import wifi

    monkeypatch.setattr(wifi, "off", lambda: wifi_off.append(1))
    rtc.data = json.dumps({"failed_wakes": 2, "_rate_ppm": 1000}).encode()
    power.sleep_until(1797094800 + 3600, now_epoch=1797094800, synced=True)
    assert events[0] == ("leds", False)
    assert ("arm",) in events and ("hold_all", True) in events
    assert events[-1] == ("deepsleep", 3596403)
    assert wifi_off == [1]
    d = power.rtc_all()
    assert d["failed_wakes"] == 2 and d["_wake_at"] == 1797098400 and d["_slept_at"] == 1797094800
    assert d["_synced"] is True and d["_sleep_ms"] == 3596403


# ---------------------------------------------------------------- LEDs (D-41)


def test_chase_frame_walks_and_comes_back():
    c = (0, 0, 6)
    pos = [power.chase_frame(i, c).index(c) for i in range(16)]
    assert pos == [0, 1, 2, 3, 4, 5, 6, 7, 6, 5, 4, 3, 2, 1, 0, 1]
    assert all(sum(1 for v in power.chase_frame(i, c) if v != (0, 0, 0)) == 1 for i in range(20))


class FakeNP(list):
    def __init__(self):
        super().__init__([(0, 0, 0)] * power.NUM_LEDS)
        self.writes = []

    def fill(self, c):
        for i in range(len(self)):
            self[i] = c

    def write(self):
        self.writes.append(list(self))


def test_leds_busy_chase_and_flash(monkeypatch):
    np = FakeNP()
    monkeypatch.setattr(power, "_neopixel", lambda: np)
    timers = []
    machine = sys.modules["machine"]
    T = mock.MagicMock(side_effect=lambda i: timers.append(mock.MagicMock()) or timers[-1])
    monkeypatch.setattr(machine, "Timer", T, raising=False)
    power.leds_busy(True)
    assert np.writes[-1][0] == power.LED_CHASE_COLOR and timers
    power._tick(None)
    assert np.writes[-1][1] == power.LED_CHASE_COLOR
    power.leds_flash(True, ms=1)
    assert timers[0].deinit.called and power._timer is None
    assert [(0, 6, 0)] * power.NUM_LEDS in np.writes and np.writes[-1] == [(0, 0, 0)] * power.NUM_LEDS
    power.leds_flash(False, ms=1)
    assert [power.LED_FAIL_COLOR] * power.NUM_LEDS in np.writes
