"""C1: the remote file inside main.py's wake cycle (with I1's faked board)."""

import json

import pytest

import fwguard as G
from cal import contracts as C
from cal import remote as R
from cal import weather as W
from test_i1_main import T0, env  # noqa: F401  (I1's wake-cycle harness, used as a fixture)

FILE = R.file_path()


def put_remote(env, doc):
    env.remote[FILE] = json.dumps(doc).encode()


@pytest.fixture
def net(monkeypatch):
    """Fake weather services: every call recorded; the IP guess says Springfield."""
    calls = []

    def get(host, path, *a, **k):
        calls.append((host, path))
        if host == W.IPWHO_HOST:
            doc = {"success": True, "city": "Springfield", "region": "Illinois", "country": "United States",
                   "country_code": "US", "latitude": 39.8, "longitude": -89.65}
        elif host == W.GEOCODE_HOST:
            doc = {"results": [{"name": "Chicago", "latitude": 41.85, "longitude": -87.65, "country": "United States",
                                "country_code": "US", "admin1": "Illinois"}]}
        else:
            c = "celsius" in path
            doc = {"current": {"temperature_2m": 1.0 if c else 33.8, "weather_code": 3},
                   "daily": {"time": ["2026-12-12"], "temperature_2m_max": [3.0 if c else 37.4],
                             "temperature_2m_min": [-2.0 if c else 28.4], "weather_code": [3]}}
        return 200, json.dumps(doc).encode()

    monkeypatch.setattr(W, "https_get", get)
    return calls


def cfg_file(env):
    return json.loads(env.fs[C.CONFIG_PATH])


def col(env, name):
    return env.wakes()[-1].split(",")[env.main.WAKES_FIELDS.index(name)]


def test_no_remote_file_changes_nothing(env, net):
    (u,) = env.wake("timer")
    assert u[2] == "full" and col(env, "remote") == "missing" and col(env, "fetch") == "ok"
    assert cfg_file(env)["city"] == "Springfield" and cfg_file(env)["temp_unit"] == "F"


def test_units_and_city_apply_this_wake_and_stay_out_of_config_json(env, net):
    env.wake("timer")  # first wake: the IP guess (Springfield), °F
    before = cfg_file(env)
    put_remote(env, {"v": 1, "city": "Chicago", "units": "C"})
    env.now["t"] += 5 * 3600
    (u,) = env.wake("timer")
    assert col(env, "remote") == "changed"
    hosts = [h for h, _ in net]
    assert hosts.count(W.GEOCODE_HOST) == 1 and "celsius" in net[-1][1]
    wx = json.loads(env.fs[C.WEATHER_PATH])
    assert (wx["city"], wx["unit"], wx["now"]) == ("Chicago", "C", 1)
    assert cfg_file(env) == before  # the badge's own settings are untouched
    assert json.loads(env.fs[R.STATE_PATH])["place"]["lat"] == 41.85
    # the next wake doesn't geocode again
    env.now["t"] += 5 * 3600
    env.wake("timer")
    assert [h for h, _ in net].count(W.GEOCODE_HOST) == 1
    # take the keys out: Springfield and °F again, from config.json
    put_remote(env, {"v": 1})
    env.now["t"] += 5 * 3600
    env.wake("timer")
    wx = json.loads(env.fs[C.WEATHER_PATH])
    assert (wx["city"], wx["unit"]) == ("Springfield", "F")


def test_wake_times_from_the_remote_file(env, net):
    from cal import clock

    put_remote(env, {"v": 1, "wake_times": ["09:30", "21:00"]})
    env.wake("timer")  # 07:00 local (the harness: UTC+8)
    assert clock.hhmm(env.power.slept[-1], "AWST-8") == "09:30"
    assert env.drawn[-1]["status"]["next_wake"] == "09:30"
    env.now["t"] = env.power.slept[-1]
    env.wake("timer")
    assert clock.hhmm(env.power.slept[-1], "AWST-8") == "21:00"
    env.now["t"] = env.power.slept[-1]
    env.wake("timer")
    assert clock.hhmm(env.power.slept[-1], "AWST-8") == "00:05"  # added: the date has to change


def test_bad_wake_times_keep_the_badges_own(env, net):
    from cal import clock

    put_remote(env, {"v": 1, "wake_times": ["9:30pm"]})
    env.wake("timer")
    assert clock.hhmm(env.power.slept[-1], "AWST-8") == "12:00"


def test_forced_refresh_runs_once(env, monkeypatch):
    monkeypatch.setattr(W, "https_get", lambda *a, **k: (_ for _ in ()).throw(W.WeatherError("off")))
    env.wake("timer")
    env.now["t"] += 3600
    assert env.wake("button") == []  # nothing changed: panel untouched
    put_remote(env, {"v": 1, "refresh": 1})
    env.now["t"] += 3600
    (u,) = env.wake("button")
    assert u[1] is True and u[2] == "full"  # forced
    env.now["t"] += 3600
    assert env.wake("button") == []  # done once
    put_remote(env, {"v": 1, "refresh": 2})
    env.now["t"] += 3600
    assert len(env.wake("button")) == 1


@pytest.mark.parametrize("body", [b"{broken", json.dumps({"v": 7, "units": "C"}).encode(), None])
def test_bad_or_unreachable_file_never_fails_the_wake(env, net, monkeypatch, body):
    put_remote(env, {"v": 1, "units": "C"})
    env.wake("timer")
    if body is None:
        def boom(path, cap):
            raise OSError("unreachable")

        monkeypatch.setattr(R, "get_bytes", boom)
    else:
        env.remote[FILE] = body
    env.now["t"] += 5 * 3600
    env.wake("button")
    assert col(env, "fetch") == "ok" and col(env, "fails") == "0"
    assert env.power.flashes[-1] is True  # green: the remote file isn't the wake's problem
    assert json.loads(env.fs[C.WEATHER_PATH])["unit"] == "C"  # the last good file stays in force


def test_low_battery_level_from_the_remote_file_next_wake(env, net):
    env.power.bat = {"mv": 3700, "pct": 15, "usb": False}
    put_remote(env, {"v": 1, "low_battery": 20})
    env.wake("timer")  # fetched this wake: the level is read before Wi-Fi, so it applies next time
    assert col(env, "fetch") == "ok"
    env.now["t"] += 5 * 3600
    env.wake("timer")
    assert col(env, "fetch") == "low_battery"


def test_firmware_line_stages_and_resets(env, net, monkeypatch):
    staged = []

    def fake_stage(ref, inst, feed=None, carry=None, getter=None):
        staged.append((ref, carry))

    resets = []
    monkeypatch.setattr(R, "stage", fake_stage)
    monkeypatch.setattr(env.main.machine, "reset", lambda: resets.append(1))
    env.fs[R.VERSION_PATH] = json.dumps({"v": 1, "ref": "badge-1", "commit": "a" * 40})
    put_remote(env, {"v": 1, "firmware": "badge-1"})
    env.wake("timer")
    assert staged == [] and resets == []
    put_remote(env, {"v": 1, "firmware": "badge-2"})
    env.now["t"] += 5 * 3600
    env.wake("timer")
    assert staged == [("badge-2", {"wake": "timer", "leds": False})] and resets == [1]
    assert any(",update," in ln for ln in env.wakes())


def test_firmware_failure_is_remembered_not_retried_every_wake(env, net, monkeypatch):
    tries = []

    def failing(ref, inst, feed=None, carry=None, getter=None):
        tries.append(ref)
        raise R.FwError("no build")

    monkeypatch.setattr(R, "stage", failing)
    put_remote(env, {"v": 1, "firmware": "badge-9"})
    env.wake("timer")
    env.now["t"] += 5 * 3600
    env.wake("timer")
    assert tries == ["badge-9"] and col(env, "fetch") == "ok"
    env.now["t"] += 3600
    env.wake("button")  # a press tries again
    assert tries == ["badge-9", "badge-9"]


def test_a_finished_wake_keeps_a_new_version(env, net):
    G.write_json(G.STATE, {"v": 1, "phase": "trial", "ref": "badge-2", "units": ["/main.py"], "tries": 1})
    env.wake("timer")
    assert G.pending() is None and G.read_json(G.LAST)["result"] == "ok"
