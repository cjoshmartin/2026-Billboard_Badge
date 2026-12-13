"""X1: the setup page's City and °F/°C fields, and the captive probes answered
"online" after Connect (the iPhone sheet's Done button, D-44)."""

import pytest

from cal import config, log
from cal import weather as W
from cal.portal import http, netlist, pages
from cal import portal
from test_w1_portal import SCAN, Clock, code, location, req

SAVED_IP = {"city": "Perth", "unit": "F", "hint": "Found automatically. Type another city to change it.",
            "bad": False}


@pytest.fixture(autouse=True)
def quiet(monkeypatch):
    monkeypatch.setattr(log, "echo", False)
    monkeypatch.setattr(log, "flush", lambda: None)


def make(join_result="ok", prefs=None, cfg=None):
    calls = []
    cfg = cfg if cfg is not None else config.default_config()

    async def join_fn(ssid, psk, timeout):
        calls.append(("join", ssid))
        return join_result

    def save_fn(ssid, psk, tz, posix):
        calls.append(("save", ssid))

    def wx_save_fn(city, unit):
        what = W.apply_setup(cfg, city, unit)
        calls.append(("wx", city, unit))
        return what, cfg.get("city"), cfg["temp_unit"]

    s = portal.Session("192.168.4.1", netlist.build(SCAN), join_fn=join_fn, save_fn=save_fn, clock=Clock(),
                       join_delay=0, prefs=prefs or W.setup_prefs(cfg), wx_save_fn=wx_save_fn)
    s.calls, s.cfg = calls, cfg
    return s


# ---------------------------------------------------------------- the fields


def test_network_page_has_city_and_units_blank_by_default():
    _, body = req(make(), "GET", "/", query="s=Martin-Home")
    assert 'name="city" value=""' in body and 'placeholder="Leave blank to find it automatically"' in body
    assert "Leave blank to find it automatically." in body
    assert 'name="unit" value="F" checked' in body and 'name="unit" value="C">' in body


def test_network_page_shows_the_saved_city_and_unit():
    _, body = req(make(prefs=dict(SAVED_IP, unit="C")), "GET", "/", query="other=1")
    assert 'name="city" value="Perth"' in body and "Found automatically" in body
    assert 'name="unit" value="C" checked' in body


def test_unknown_city_is_reported_on_the_page():
    cfg = config.default_config()
    cfg.update(city="Xyzzyqqville", city_source="typed")
    prefs = W.setup_prefs(cfg, {"query": "Xyzzyqqville", "result": "not_found"})
    _, body = req(make(prefs=prefs, cfg=cfg), "GET", "/", query="s=Martin-Home")
    assert '<p class="h bad">Couldn&#39;t find Xyzzyqqville.' in body


def test_city_is_escaped():
    prefs = dict(SAVED_IP, city='<script>x</script>"')
    _, body = req(make(prefs=prefs), "GET", "/", query="s=Martin-Home")
    assert "<script>x" not in body and "&lt;script&gt;x&lt;/script&gt;&quot;" in body


def test_typed_city_and_celsius_save_with_the_wifi():
    s = make()
    head, _ = req(s, "POST", "/connect", b"ssid=Martin-Home&psk=right-password&tz=Australia%2FPerth"
                                         b"&city=Paris%2C+Texas&unit=C")
    assert code(head) == 303 and s.state == "connected"
    assert s.calls == [("join", "Martin-Home"), ("save", "Martin-Home"), ("wx", "Paris, Texas", "C")]
    assert (s.cfg["city"], s.cfg["city_source"], s.cfg["lat"], s.cfg["temp_unit"]) == ("Paris, Texas", "typed",
                                                                                      None, "C")
    _, body = req(s, "GET", "/")
    assert "Will look up Paris, Texas after setup, in &deg;C." in body
    assert '<button class="btn" type="submit">Done</button>' in body  # the page's own Done stays


def test_blank_city_means_automatic():
    s = make()
    req(s, "POST", "/connect", b"ssid=Martin-Home&psk=right-password&city=&unit=F")
    assert s.calls[-1] == ("wx", "", "F")
    _, body = req(s, "GET", "/")
    assert "The weather finds your city by itself after setup, in &deg;F." in body


def test_unchanged_city_keeps_the_ip_guess():
    cfg = config.default_config()
    cfg.update(city="Perth", lat=-32.0, lon=115.9, city_source="ip")
    s = make(cfg=cfg, prefs=W.setup_prefs(cfg))
    req(s, "POST", "/connect", b"ssid=Martin-Home&psk=right-password&city=Perth&unit=F")
    assert (cfg["city_source"], cfg["lat"]) == ("ip", -32.0)
    _, body = req(s, "GET", "/")
    assert "Weather for Perth, in &deg;F." in body


def test_wifi_failure_saves_no_weather_and_keeps_the_entry():
    s = make("wrong_password")
    req(s, "POST", "/connect", b"ssid=Martin-Home&psk=wrong-password&city=Paris&unit=C")
    assert [c[0] for c in s.calls] == ["join"]
    assert s.cfg["city"] is None and s.cfg["temp_unit"] == "F"
    _, body = req(s, "GET", "/")
    assert 'type="hidden" name="city" value="Paris"' in body and 'name="unit" value="C"' in body


def test_a_failing_weather_save_still_connects():
    s = make()

    def boom(city, unit):
        raise OSError("flash full")

    s.wx_save_fn = boom
    req(s, "POST", "/connect", b"ssid=Martin-Home&psk=right-password&city=Paris")
    assert s.state == "connected"


def test_old_form_without_weather_fields_changes_nothing():
    s = make()
    req(s, "POST", "/connect", b"ssid=Martin-Home&psk=right-password")
    assert s.calls[-1] == ("wx", None, None) and s.cfg["city"] is None and s.cfg["temp_unit"] == "F"


def test_body_with_the_weather_fields_fits_the_limit():
    body = ("ssid=%s&psk=%s&tz=America%%2FArgentina%%2FBuenos_Aires&hidden=1&city=%s&unit=C"
            % ("S" * 32, "p" * 63, "%E2%80%94" * 64)).encode()
    assert len(body) < http.MAX_BODY


# ---------------------------------------------------------------- probes (D-44)

APPLE = ("/hotspot-detect.html", "/library/test/success.html")


@pytest.mark.parametrize("path", APPLE + ("/generate_204", "/gen_204", "/connecttest.txt"))
def test_probes_redirect_before_connect(path):
    s = make("wrong_password")
    head, _ = req(s, "GET", path, headers={"host": "captive.apple.com"})
    assert code(head) == 302 and location(head) == "http://192.168.4.1/"
    req(s, "POST", "/connect", b"ssid=Martin-Home&psk=wrong-password")  # a failed join: still captive
    assert s.state == "failed"
    head, _ = req(s, "GET", path)
    assert code(head) == 302 and s.probes_ok == 0


@pytest.mark.parametrize("path", APPLE)
def test_apple_probe_gets_success_after_connect(path):
    s = make()
    req(s, "POST", "/connect", b"ssid=Martin-Home&psk=right-password")
    head, body = req(s, "GET", path, headers={"host": "captive.apple.com",
                                              "user-agent": "CaptiveNetworkSupport-481.0.1 wispr"})
    assert code(head) == 200 and "text/html" in head
    assert body == "<HTML><HEAD><TITLE>Success</TITLE></HEAD><BODY>Success</BODY></HTML>\n"
    assert s.probes_ok == 1
    req(s, "POST", "/done")
    head, body = req(s, "GET", path)
    assert code(head) == 200 and "Success" in body


@pytest.mark.parametrize("path", ["/generate_204", "/gen_204"])
def test_android_probe_gets_204_after_connect(path):
    s = make()
    req(s, "POST", "/connect", b"ssid=Martin-Home&psk=right-password")
    head, body = req(s, "GET", path, headers={"host": "connectivitycheck.gstatic.com"})
    assert code(head) == 204 and body == "" and "Content-Length: 0" in head


def test_other_os_probes_after_connect():
    s = make()
    req(s, "POST", "/connect", b"ssid=Martin-Home&psk=right-password")
    assert req(s, "GET", "/connecttest.txt")[1] == "Microsoft Connect Test"
    assert req(s, "GET", "/ncsi.txt")[1] == "Microsoft NCSI"
    assert req(s, "GET", "/success.txt")[1] == "success\n"
    head, _ = req(s, "GET", "/some/page")  # anything else still goes to the page
    assert code(head) == 302


def test_portal_closes_by_itself_after_connect():
    s = make()
    req(s, "POST", "/connect", b"ssid=Martin-Home&psk=right-password")
    req(s, "GET", "/hotspot-detect.html")
    s.clock.t += portal.DONE_AFTER_S
    assert s.finished(0, 10 ** 6) == "joined"


def test_assets_still_under_budget():
    import os

    www = os.path.join(os.path.dirname(pages.__file__), "www")
    assert sum(os.path.getsize(os.path.join(www, f)) for f in os.listdir(www)) <= 16 * 1024
