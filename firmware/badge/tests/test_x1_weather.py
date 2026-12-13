"""X1: cal/weather.py and contract C-8, from real responses recorded from the
Mac on 2026-12-13 (tests/fixtures/weather/). The place in them is rewritten to
Perth, Australia (P1): Open-Meteo's real answers for Perth, with the recorded
times and temperatures kept; the IP address is a documentation one."""

import json
import os

import pytest

from cal import config, log
from cal import contracts as C
from cal import weather as W

WX = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", "weather")
T = 1797156004  # 2026-12-13 18:00 in Perth (UTC+8), the fixtures' time


def raw(name):
    with open(os.path.join(WX, name), "rb") as f:
        return f.read()


def fx(name):
    return json.loads(raw(name + ".json"))


def local_perth(epoch):
    import time

    t = time.gmtime(epoch + 8 * 3600)
    return (t.tm_year, t.tm_mon, t.tm_mday, t.tm_hour, t.tm_min, t.tm_wday)


class Net:
    """A getter for get_json(): host -> (status, body) from the fixtures."""

    def __init__(self, **routes):
        self.routes = {
            W.IPWHO_HOST: (200, raw("ip_ipwho.json")),
            W.IPINFO_HOST: (200, raw("ip_ipinfo.json")),
            W.GEOCODE_HOST: (200, raw("geocode_perth.json")),
            W.FORECAST_HOST: (200, raw("forecast_perth_f.json")),
        }
        names = {"ipwho_is": W.IPWHO_HOST, "ipinfo_io": W.IPINFO_HOST, "api_open_meteo_com": W.FORECAST_HOST,
                 "geocoding_api_open_meteo_com": W.GEOCODE_HOST}
        self.routes.update({names[k]: v for k, v in routes.items()})
        self.calls = []

    def __call__(self, host, path):
        self.calls.append((host, path))
        r = self.routes.get(host)
        if r is None or isinstance(r, Exception):
            raise r or W.WeatherError(host + ": unreachable")
        if callable(r):
            return r(path)
        return r


@pytest.fixture(autouse=True)
def quiet(monkeypatch, tmp_path):
    monkeypatch.setattr(log, "echo", False)
    monkeypatch.setattr(log, "path", str(tmp_path / "log.txt"))
    # no internet in tests: anything not given a getter fails like a dead network
    monkeypatch.setattr(W, "https_get", lambda h, p, *a, **k: (_ for _ in ()).throw(W.WeatherError("offline")))


def cfg_with(**kw):
    c = config.default_config()
    c.update(kw)
    return c


# ---------------------------------------------------------------- C-8


@pytest.mark.parametrize("name", ["weather_perth_f", "weather_perth_c"])
def test_c8_fixtures_validate(name):
    assert C.validate_weather(fx(name)) == fx(name)


@pytest.mark.parametrize("change", [
    {"v": 2}, {"fetched_at": -1}, {"fetched_at": 1.5}, {"city": ""}, {"unit": "K"}, {"now": 88.5},
    {"high": 200}, {"code": 100}, {"code": True}, {"extra": 1},
])
def test_c8_rejects(change):
    d = dict(fx("weather_perth_f"), **change)
    assert C.weather_errors(d)
    with pytest.raises(C.ContractError):
        C.validate_weather(d)


def test_c8_missing_field():
    d = fx("weather_perth_f")
    del d["low"]
    assert C.weather_errors(d) == ["weather.json: missing 'low'"]


def test_config_defaults_have_c8_keys(fixture):
    d = C.CONFIG_DEFAULTS
    assert (d["city"], d["lat"], d["lon"], d["city_source"], d["temp_unit"]) == (None, None, None, None, "F")
    assert fixture("config_default") == d
    assert not C.config_errors(cfg_with(city="Perth", lat=-32.0, lon=115.9, city_source="ip", temp_unit="C"))


@pytest.mark.parametrize("k,v", [("city", ""), ("city", "x" * 65), ("city", 3), ("lat", 91), ("lon", -181),
                                 ("lat", "14"), ("lat", True), ("city_source", "gps"), ("temp_unit", "K"),
                                 ("temp_unit", None)])
def test_config_c8_bad_values_fall_back(tmp_path, k, v):
    assert C.config_errors(cfg_with(**{k: v}))
    p = tmp_path / "config.json"
    p.write_text(json.dumps(cfg_with(**{k: v})))
    assert config.load_config(str(p))[k] == C.CONFIG_DEFAULTS[k]


def test_old_config_without_c8_keys_loads_with_defaults(tmp_path, fixture):
    p = tmp_path / "config.json"
    old = {k: v for k, v in C.CONFIG_DEFAULTS.items() if k not in ("city", "lat", "lon", "city_source", "temp_unit")}
    p.write_text(json.dumps(old))
    assert config.load_config(str(p)) == C.CONFIG_DEFAULTS


# ---------------------------------------------------------------- HTTP


def test_parse_http_forecast_read_to_close():
    status, body = W.parse_http(raw("http_api.open-meteo.com.txt"))
    assert status == 200 and json.loads(body)["timezone"] == "Australia/Perth"


@pytest.mark.parametrize("name", ["http_geocoding-api.open-meteo.com.txt", "http_ipwho.is.txt"])
def test_parse_http_content_length(name):
    status, body = W.parse_http(raw(name))
    assert status == 200 and json.loads(body)


def test_parse_http_errors():
    with pytest.raises(W.WeatherError):
        W.parse_http(b"HTTP/1.1 200 OK\r\nContent-Length: 10")  # no blank line
    with pytest.raises(W.WeatherError):
        W.parse_http(b"garbage\r\n\r\n{}")
    with pytest.raises(W.WeatherError):
        W.parse_http(b"HTTP/1.1 200 OK\r\nContent-Length: 10\r\n\r\n{}")  # short
    with pytest.raises(W.WeatherError):
        W.parse_http(b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n2\r\n{}\r\n0\r\n\r\n")
    assert W.parse_http(b"HTTP/1.0 204 No Content\r\n\r\n") == (204, b"")


def test_request_is_http10_with_host():
    r = W.request_bytes("api.open-meteo.com", "/v1/forecast?x=1")
    assert r.startswith(b"GET /v1/forecast?x=1 HTTP/1.0\r\nHost: api.open-meteo.com\r\n") and r.endswith(b"\r\n\r\n")


def test_get_json_error_reason():
    g = Net(api_open_meteo_com=(400, raw("forecast_error.json")))
    with pytest.raises(W.WeatherError) as e:
        W.get_json(W.FORECAST_HOST, "/x", g)
    assert "Latitude must be in range" in str(e.value)
    with pytest.raises(W.WeatherError):
        W.get_json(W.FORECAST_HOST, "/x", lambda h, p: (200, b"<html>"))
    with pytest.raises(W.WeatherError):
        W.get_json(W.FORECAST_HOST, "/x", lambda h, p: (200, b"[1, 2]"))


def test_paths():
    assert W.forecast_path(-31.9523, 115.8613, "F") == (
        "/v1/forecast?latitude=-31.9523&longitude=115.8613&current=temperature_2m,weather_code"
        "&daily=temperature_2m_max,temperature_2m_min,weather_code&temperature_unit=fahrenheit"
        "&timezone=auto&forecast_days=1")
    assert "temperature_unit=celsius" in W.forecast_path(0, 0, "C")
    assert W.geocode_path("  Paris, Texas ") == "/v1/search?name=Paris%2C%20Texas&count=1&language=en&format=json"
    assert W.geocode_path("Bogotá") == "/v1/search?name=Bogot%C3%A1&count=1&language=en&format=json"


# ---------------------------------------------------------------- parsing


def test_ip_lookup_ipwho():
    p = W.parse_ipwho(fx("ip_ipwho"))
    assert (p["city"], p["lat"], p["lon"], p["country"]) == ("Perth", -31.9523, 115.8613, "Australia")


def test_ip_lookup_ipinfo():
    p = W.parse_ipinfo(fx("ip_ipinfo"))
    assert (p["city"], p["lat"], p["lon"]) == ("South Perth", -31.9747, 115.8634)


def test_ip_lookup_failure_answers():
    with pytest.raises(W.WeatherError):
        W.parse_ipwho(fx("ip_ipwho_fail"))  # {"success": false, "message": "Reserved range"}
    with pytest.raises(W.WeatherError):
        W.parse_ipinfo({"ip": "10.0.0.1", "bogon": True})
    with pytest.raises(W.WeatherError):
        W.parse_ipinfo({"city": "X", "loc": "north,east"})
    with pytest.raises(W.WeatherError):
        W.parse_ipwho({"success": True, "city": "", "latitude": 1, "longitude": 2})
    with pytest.raises(W.WeatherError):
        W.parse_ipwho({"success": True, "city": "X", "latitude": 95, "longitude": 2})


def test_locate_falls_back_to_ipinfo():
    g = Net(ipwho_is=(200, raw("ip_ipwho_fail.json")))
    p = W.locate(g)
    assert p["city"] == "South Perth" and p["service"] == "ipinfo.io"
    assert [c[0] for c in g.calls] == ["ipwho.is", "ipinfo.io"]


def test_locate_all_fail():
    g = Net(ipwho_is=W.WeatherError("down"), ipinfo_io=(429, b'{"error": "rate"}'))
    with pytest.raises(W.WeatherError):
        W.locate(g)


@pytest.mark.parametrize("name,city,label", [
    ("geocode_perth", "Perth", "Perth, Australia"),
    ("geocode_chicago", "Chicago", "Chicago, Illinois, United States"),
    ("geocode_qualified", "Paris", "Paris, Texas, United States"),
    ("geocode_accent", "Bogotá", "Bogotá, Colombia"),
])
def test_geocode_found(name, city, label):
    p = W.parse_geocode(fx(name))
    assert p["city"] == city and p["label"] == label


@pytest.mark.parametrize("name", ["geocode_none", "geocode_short"])
def test_geocode_not_found(name):
    with pytest.raises(W.NotFound):
        W.parse_geocode(fx(name))


def test_geocode_too_short_isnt_asked():
    g = Net()
    with pytest.raises(W.NotFound):
        W.geocode(" M ", g)
    assert g.calls == []


def test_forecast_fahrenheit_and_celsius():
    f = W.parse_forecast(fx("forecast_perth_f"), "F", "Perth", T)
    c = W.parse_forecast(fx("forecast_perth_c"), "C", "Perth", T)
    assert f == fx("weather_perth_f")  # 86.4 -> 86, 92.8 -> 93, 78.9 -> 79; daily code 1
    assert c == fx("weather_perth_c")  # 30.2, 33.8, 26.1
    chi = W.parse_forecast(fx("forecast_chicago_f"), "F", "Chicago", T)
    assert (chi["now"], chi["high"], chi["low"], chi["code"]) == (37, 43, 31, 3)


def test_forecast_unit_mismatch_and_garbage():
    with pytest.raises(W.WeatherError):
        W.parse_forecast(fx("forecast_perth_c"), "F", "Perth", T)
    with pytest.raises(W.WeatherError):
        W.parse_forecast({"current": {}}, "F", "Perth", T)
    with pytest.raises(W.WeatherError):
        W.parse_forecast(dict(fx("forecast_perth_f"), daily={"temperature_2m_max": [None]}), "F", "Perth", T)


def test_forecast_code_falls_back_to_current():
    d = fx("forecast_perth_f")
    del d["daily"]["weather_code"]
    assert W.parse_forecast(d, "F", "Perth", T)["code"] == 0


def test_rounding_and_conversion():
    assert [W.iround(x) for x in (86.4, 86.5, -0.5, -12.5, 0.49)] == [86, 87, -1, -13, 0]
    assert W.convert(30, "C", "F") == 86 and W.convert(86, "F", "C") == 30 and W.convert(-40, "C", "F") == -40
    assert W.convert(None, "C", "F") is None and W.convert(12, "F", "F") == 12


@pytest.mark.parametrize("code,icon", [(0, "sun"), (1, "sun"), (2, "cloud"), (3, "cloud"), (45, "fog"),
                                       (48, "fog"), (51, "rain"), (57, "rain"), (61, "rain"), (67, "rain"),
                                       (71, "snow"), (77, "snow"), (80, "rain"), (82, "rain"), (85, "snow"),
                                       (86, "snow"), (95, "storm"), (99, "storm"), (42, "cloud")])
def test_icons(code, icon):
    assert W.icon(code) == icon


# ---------------------------------------------------------------- where (D-44)


def run_resolve(cfg, g, data_dir, now=T):
    return W.resolve(cfg, now, g, loc_path=str(data_dir / "weather_loc.json"))


def test_no_city_guesses_from_the_ip(data_dir):
    cfg = cfg_with()
    assert run_resolve(cfg, Net(), data_dir) == (True, "located")
    assert (cfg["city"], cfg["lat"], cfg["lon"], cfg["city_source"]) == ("Perth", -31.9523, 115.8613, "ip")
    # once it's known, no more lookups
    g = Net()
    assert run_resolve(cfg, g, data_dir) == (False, "known") and g.calls == []


def test_ip_lookup_failure_retries_next_wake(data_dir):
    cfg = cfg_with()
    g = Net(ipwho_is=W.WeatherError("x"), ipinfo_io=W.WeatherError("y"))
    assert run_resolve(cfg, g, data_dir) == (False, "locate_failed")
    assert cfg["city"] is None
    assert run_resolve(cfg, Net(), data_dir) == (True, "located")


def test_typed_city_is_geocoded_once_and_never_overwritten(data_dir):
    cfg = cfg_with(city="Paris, Texas", city_source="typed")
    g = Net(geocoding_api_open_meteo_com=(200, raw("geocode_qualified.json")))
    assert run_resolve(cfg, g, data_dir) == (True, "geocoded")
    assert (cfg["city"], cfg["lat"], cfg["lon"], cfg["city_source"]) == ("Paris", 33.6609, -95.5555, "typed")
    assert [c[0] for c in g.calls] == [W.GEOCODE_HOST]  # the IP lookup never ran
    g = Net()
    assert run_resolve(cfg, g, data_dir) == (False, "known") and g.calls == []
    assert W.load_loc(str(data_dir / "weather_loc.json"))["label"] == "Paris, Texas, United States"


def test_typed_city_waiting_never_uses_the_ip(data_dir):
    cfg = cfg_with(city="Perth", city_source="typed")
    g = Net(geocoding_api_open_meteo_com=W.WeatherError("down"))
    assert run_resolve(cfg, g, data_dir) == (False, "geocode_failed")
    assert cfg["city"] == "Perth" and cfg["lat"] is None and cfg["city_source"] == "typed"
    assert W.IPWHO_HOST not in [c[0] for c in g.calls]


def test_unknown_city_is_noted_and_not_asked_again(data_dir):
    cfg = cfg_with(city="Xyzzyqqville", city_source="typed")
    g = Net(geocoding_api_open_meteo_com=(200, raw("geocode_none.json")))
    assert run_resolve(cfg, g, data_dir) == (False, "not_found")
    note = W.load_loc(str(data_dir / "weather_loc.json"))
    assert note["query"] == "Xyzzyqqville" and note["result"] == "not_found"
    g2 = Net()
    assert run_resolve(cfg, g2, data_dir) == (False, "not_found") and g2.calls == []
    assert cfg["city_source"] == "typed" and cfg["lat"] is None


# ---------------------------------------------------------------- one wake


@pytest.fixture
def files(monkeypatch, data_dir):
    monkeypatch.setattr(W, "LOC_PATH", str(data_dir / "weather_loc.json"))
    saved = []
    return data_dir, saved


def test_update_first_wake_locates_fetches_and_saves(files):
    d, saved = files
    cfg = cfg_with()
    path = str(d / "weather.json")
    r = W.update(cfg, T, Net(), path=path, save_cfg=saved.append)
    assert r["did"] == "located+ok" and r["fresh"] and r["doc"] == fx("weather_perth_f")
    assert json.loads((d / "weather.json").read_text()) == fx("weather_perth_f")
    assert saved and saved[0]["city_source"] == "ip"


def test_update_celsius(files):
    d, saved = files
    cfg = cfg_with(city="Perth", lat=-31.9523, lon=115.8613, city_source="typed", temp_unit="C")
    g = Net(api_open_meteo_com=lambda p: (200, raw("forecast_perth_c.json")) if "celsius" in p else (500, b"{}"))
    r = W.update(cfg, T, g, path=str(d / "weather.json"), save_cfg=saved.append)
    assert r["did"] == "ok" and r["doc"] == fx("weather_perth_c") and not saved


def test_update_failure_keeps_the_last_one(files):
    d, saved = files
    (d / "weather.json").write_text(json.dumps(fx("weather_perth_f")))
    cfg = cfg_with(city="Perth", lat=-31.9523, lon=115.8613, city_source="ip")
    r = W.update(cfg, T + 3600, Net(api_open_meteo_com=W.WeatherError("blocked")), path=str(d / "weather.json"))
    assert r["did"] == "stale" and not r["fresh"] and r["doc"] == fx("weather_perth_f")


def test_update_never_raises(files, monkeypatch):
    d, _ = files
    monkeypatch.setattr(W, "resolve", lambda *a, **k: 1 / 0)
    r = W.update(cfg_with(), T, Net(), path=str(d / "weather.json"))
    assert r["did"] == "error" and r["doc"] is None


def test_update_no_location_yet(files):
    d, _ = files
    r = W.update(cfg_with(), T, Net(ipwho_is=W.WeatherError("x"), ipinfo_io=W.WeatherError("y")),
                 path=str(d / "weather.json"))
    assert r["did"] == "locate_failed" and r["doc"] is None


# ---------------------------------------------------------------- the box's content


def placed(**kw):
    return cfg_with(**dict(dict(city="Perth", lat=-31.9523, lon=115.8613, city_source="ip"), **kw))


def test_box_hidden_without_a_location():
    assert W.box(fx("weather_perth_f"), cfg_with(), T, local_perth) is None
    # a typed city still waiting for its lookup: hidden too
    assert W.box(None, cfg_with(city="Perth", city_source="typed"), T, local_perth) is None


def test_box_fresh():
    b = W.box(fx("weather_perth_f"), placed(), T + 600, local_perth)
    assert b == {"city": "Perth", "now": "86°", "at": "6:00 PM", "high": "93°", "low": "79°", "icon": "sun",
                 "unit": "F", "note": None}
    assert W.box_line(b) == "Perth 86° at 6:00 PM · H 93° L 79° (sun)"


def test_box_converts_when_the_unit_changed_before_a_fetch():
    b = W.box(fx("weather_perth_f"), placed(temp_unit="C"), T, local_perth)
    assert (b["now"], b["high"], b["low"], b["unit"]) == ("30°", "34°", "26°", "C")


def test_box_stale_more_than_a_day():
    b = W.box(fx("weather_perth_f"), placed(), T + W.DAY_S + 1, local_perth)
    assert b["city"] == "Perth" and b["now"] is b["high"] is b["low"] is b["at"] is b["icon"] is None
    assert W.box_line(b) == "Perth — at — · H — L — (no icon)"


def test_box_yesterdays_data_says_which_day():
    b = W.box(fx("weather_perth_f"), placed(), T + 13 * 3600, local_perth)  # 07:00 the next day
    assert b["now"] == "86°" and b["at"] == "Sun 6:00 PM" and b["high"] is None and b["icon"] is None


def test_box_another_citys_data_isnt_shown():
    b = W.box(fx("weather_perth_f"), placed(city="Paris"), T, local_perth)
    assert b["city"] == "Paris" and b["now"] is None


def test_box_no_data_yet():
    b = W.box(None, placed(), T, local_perth)
    assert b["city"] == "Perth" and b["now"] is None


def test_box_not_found(monkeypatch):
    monkeypatch.setattr(W, "load_loc", lambda path=None: {"query": "Xyzzy", "result": "not_found"})
    b = W.box(None, cfg_with(city="Xyzzy", city_source="typed"), T, local_perth)
    assert b["note"] == "not_found" and W.box_line(b) == "Xyzzy: not found"


def test_box_24h_clock():
    assert W.box(fx("weather_perth_f"), placed(), T, local_perth, clock_24h=True)["at"] == "18:00"


# ---------------------------------------------------------------- the setup page's fields


def test_apply_setup():
    c = placed()
    assert W.apply_setup(c, None, "C") == "same" and c["temp_unit"] == "C" and c["city"] == "Perth"
    assert W.apply_setup(c, " perth ", None) == "same" and c["lat"] == -31.9523 and c["city_source"] == "ip"
    assert W.apply_setup(c, "  Paris,\n Texas ", "F") == "typed"
    assert (c["city"], c["lat"], c["lon"], c["city_source"], c["temp_unit"]) == ("Paris, Texas", None, None,
                                                                                    "typed", "F")
    assert W.apply_setup(c, "", "X") == "auto"
    assert (c["city"], c["lat"], c["city_source"], c["temp_unit"]) == (None, None, None, "F")
    assert not C.config_errors(c)


def test_setup_prefs_hints():
    p = W.setup_prefs(cfg_with())
    assert p == {"city": "", "unit": "F", "hint": "Leave blank to find it automatically.", "bad": False}
    assert "Found automatically" in W.setup_prefs(placed())["hint"]
    assert W.setup_prefs(placed(city_source="typed"), {"result": "found", "label": "Perth, Australia"})[
        "hint"] == "Checked: Perth, Australia."
    p = W.setup_prefs(cfg_with(city="Xyzzy", city_source="typed"), {"query": "Xyzzy", "result": "not_found"})
    assert p["bad"] and "Couldn't find Xyzzy" in p["hint"]
    p = W.setup_prefs(cfg_with(city="Paris", city_source="typed", temp_unit="C"))
    assert p["hint"] == "Will look up Paris after setup." and p["unit"] == "C"


def test_save_setup_writes_config(data_dir, monkeypatch):
    p = str(data_dir / "config.json")
    real_load, real_save = config.load_config, config.save_config
    monkeypatch.setattr(config, "load_config", lambda: real_load(p))
    monkeypatch.setattr(config, "save_config", lambda cfg: real_save(cfg, p))
    assert W.save_setup("Xyzzyqqville", "C") == ("typed", "Xyzzyqqville", "C")
    saved = json.loads((data_dir / "config.json").read_text())
    assert (saved["city"], saved["city_source"], saved["temp_unit"], saved["lat"]) == ("Xyzzyqqville", "typed",
                                                                                      "C", None)
    assert W.save_setup(None, "F") == ("same", "Xyzzyqqville", "F")
