"""W1 setup portal: HTTP parsing and limits, routes, the page's states, escaping,
the size budget, the connect flow (saved only after an IP) and the timeout."""

import asyncio
import json
import os

import pytest

from cal import config, contracts as C, log, wifi
from cal import portal
from cal.portal import http, netlist, pages

# A fake scan() with hostile and odd SSIDs (brief: "<script> ... shown escaped")
SCAN = [
    ("<script>alert(1)</script>", -40, 3, 6),
    ("Martin-Home", -48, 3, 11),
    ("Martin-Home", -70, 3, 1),
    ("", -50, 3, 7),  # hidden
    ('Café "Libre" & <Co>', -60, 0, 1),  # open
    ("Office-8021X", -62, 5, 6),
    ("WPA3-only", -64, 6, 6),
    ("Guest's net", -90, 4, 3),
]
WWW = os.path.join(os.path.dirname(pages.__file__), "www")
BUDGET = 16 * 1024


@pytest.fixture(autouse=True)
def quiet(monkeypatch):
    monkeypatch.setattr(log, "echo", False)
    monkeypatch.setattr(log, "flush", lambda: None)


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


def make(join_result="ok", tz_fn=None, saved=None, scan=SCAN):
    clock = Clock()
    calls = []

    async def join_fn(ssid, psk, timeout):
        calls.append(("join", ssid, psk))
        return join_result

    def save_fn(ssid, psk, tz, posix):
        calls.append(("save", ssid, psk, tz, posix))

    s = portal.Session("192.168.4.1", netlist.build(scan), join_fn=join_fn, save_fn=save_fn,
                       tz_fn=tz_fn, clock=clock, join_delay=0)
    s.calls = calls
    return s


def req(sess, method, path, body=b"", headers=None, query=""):
    hdrs = {"host": "192.168.4.1"}
    hdrs.update(headers or {})

    async def go():
        q = http.parse_qs(query)
        head, out = await http.route(sess, method, path, q, hdrs, body)
        await asyncio.sleep(0)  # let a started join run
        if sess.task:
            await sess.task
        return head.decode(), out.decode()

    return asyncio.run(go())


def code(head):
    return int(head.split(" ")[1])


def location(head):
    for line in head.split("\r\n"):
        if line.lower().startswith("location:"):
            return line.split(":", 1)[1].strip()


# ---------------------------------------------------------------- parsing and limits


def test_parse_head_and_query():
    m, p, q, h = http.parse_head(b"GET /?s=Caf%C3%A9+%22Libre%22&x HTTP/1.1\r\nHost: a\r\nAccept: */*")
    assert (m, p, q, h["host"]) == ("GET", "/", {"s": 'Café "Libre"', "x": ""}, "a")


def test_parse_absolute_target():
    assert http.parse_head(b"GET http://captive.apple.com/hotspot-detect.html HTTP/1.0")[1] == "/hotspot-detect.html"


@pytest.mark.parametrize("bad", [b"GARBAGE", b"GET / HTTP/1.1\r\nno-colon-header", b"\xff\xfe / HTTP/1.1"])
def test_parse_head_rejects(bad):
    with pytest.raises(http.BadRequest):
        http.parse_head(bad)


def test_unquote_plus_bad_escapes():
    assert http.unquote_plus("100%+sure%zz%4") == "100% sure%zz%4"


class Reader:
    def __init__(self, data):
        self.data = data

    async def read(self, n):
        out, self.data = self.data[:n], self.data[n:]
        return out


def read(data):
    return asyncio.run(http.read_request(Reader(data)))


def test_read_request_with_body():
    m, p, q, h, body = read(b"POST /connect HTTP/1.1\r\nContent-Length: 9\r\n\r\nssid=Home")
    assert (m, p, body) == ("POST", "/connect", b"ssid=Home")


def test_head_too_big_is_431():
    with pytest.raises(http.BadRequest) as e:
        read(b"GET / HTTP/1.1\r\nX: " + b"a" * 3000 + b"\r\n\r\n")
    assert e.value.code == 431


def test_body_too_big_is_413():
    with pytest.raises(http.BadRequest) as e:
        read(b"POST /connect HTTP/1.1\r\nContent-Length: 5000\r\n\r\n")
    assert e.value.code == 413


def test_empty_connection():
    assert read(b"") is None


# ---------------------------------------------------------------- routes


@pytest.mark.parametrize("path", http.PROBES + ("/anything/else", "/favicon.ico"))
def test_probe_routes_redirect_to_the_page(path):
    head, _ = req(make(), "GET", path, headers={"host": "captive.apple.com"})
    assert code(head) == 302 and location(head) == "http://192.168.4.1/"


def test_root_serves_the_page_no_store():
    head, body = req(make(), "GET", "/")
    assert code(head) == 200 and "text/html" in head and "no-store" in head
    assert "Choose Wi-Fi" in body and 'data-state="idle"' in body


def test_head_request_has_no_body():
    head, body = req(make(), "HEAD", "/")
    assert code(head) == 200 and body == ""


def test_networks_json_merged_sorted_capped():
    sess = make(scan=SCAN + [("Net%d" % i, -80 - i, 3, 1) for i in range(20)])
    head, body = req(sess, "GET", "/networks")
    nets = json.loads(body)["networks"]
    names = [n["ssid"] for n in nets]
    assert len(nets) == netlist.MAX and names.count("Martin-Home") == 1 and "" not in names
    assert [n["rssi"] for n in nets] == sorted([n["rssi"] for n in nets], reverse=True)
    home = netlist.find(sess.networks, "Martin-Home")
    assert home["rssi"] == -48 and home["channel"] == 11
    cafe = nets[names.index('Café "Libre" & <Co>')]
    assert cafe["lock"] is False
    assert nets[names.index("Office-8021X")]["refuse"] == "enterprise"
    assert nets[names.index("WPA3-only")]["refuse"] == "wpa3"


def test_status_json():
    head, body = req(make(), "GET", "/status")
    assert "application/json" in head and json.loads(body)["state"] == "idle"


# ---------------------------------------------------------------- escaping


def test_script_ssid_is_escaped_everywhere():
    sess = make()
    for q in ("", "s=%3Cscript%3Ealert(1)%3C%2Fscript%3E"):
        _, body = req(sess, "GET", "/", query=q)
        assert "<script>alert" not in body
        assert "&lt;script&gt;alert(1)&lt;/script&gt;" in body
    # the link carries it percent-encoded
    _, body = req(sess, "GET", "/")
    assert 'href="/?s=%3Cscript%3Ealert%281%29%3C%2Fscript%3E"' in body
    _, body = req(sess, "GET", "/", query="s=Caf%C3%A9+%22Libre%22+%26+%3CCo%3E")
    assert "Café &quot;Libre&quot; &amp; &lt;Co&gt;" in body
    # and after a failed join (the SSID comes back from the phone)
    sess = make("wrong_password")
    req(sess, "POST", "/connect", b"ssid=%3Cscript%3Ealert(1)%3C%2Fscript%3E&psk=password123")
    _, body = req(sess, "GET", "/")
    assert "<script>alert" not in body and "Couldn't join &lt;script&gt;" in body


def test_only_our_script_tag():
    _, body = req(make(), "GET", "/")
    assert body.count("<script") == 1


def test_esc():
    assert pages.esc("<a href='x'>&\"</a>") == "&lt;a href=&#39;x&#39;&gt;&amp;&quot;&lt;/a&gt;"


# ---------------------------------------------------------------- page states and budget


def test_five_states_render():
    sess = make()
    seen = {}
    _, seen["choose"] = req(sess, "GET", "/")
    _, seen["network"] = req(sess, "GET", "/", query="s=Martin-Home")
    sess.state, sess.ssid = "connecting", "Martin-Home"
    _, seen["connecting"] = req(sess, "GET", "/")
    sess.state = "connected"
    _, seen["connected"] = req(sess, "GET", "/")
    sess.state, sess.reason, sess.message = "failed", "wrong_password", pages.message("wrong_password")
    _, seen["failed"] = req(sess, "GET", "/")
    assert "Choose Wi-Fi" in seen["choose"] and "Other network" in seen["choose"]
    assert 'name="psk"' in seen["network"] and 'name="tz"' in seen["network"] and 'list="tzl"' in seen["network"]
    assert "Joining Martin-Home" in seen["connecting"] and 'http-equiv="refresh"' in seen["connecting"]
    assert "<noscript>" in seen["connecting"]  # the refresh is only for no-JS
    assert "Connected" in seen["connected"] and 'action="/done"' in seen["connected"]
    assert "Try again" in seen["failed"] and "The password was wrong." in seen["failed"]
    assert "Nothing was saved." in seen["failed"]
    for html in seen.values():
        assert len(html.encode()) <= BUDGET


def test_open_network_has_no_password_field():
    _, body = req(make(), "GET", "/", query="s=Caf%C3%A9+%22Libre%22+%26+%3CCo%3E")
    assert 'name="psk"' not in body


def test_refused_networks_are_not_links():
    _, body = req(make(), "GET", "/")
    assert "/?s=Office-8021X" not in body and "802.1X: not supported" in body
    _, body = req(make(), "GET", "/", query="s=Office-8021X")
    assert "Choose Wi-Fi" in body


def test_other_network_form_has_ssid_field():
    _, body = req(make(), "GET", "/", query="other=1")
    assert 'name="ssid"' in body and 'name="hidden" value="1"' in body and 'type="hidden" name="ssid"' not in body


def test_tz_field_empty_without_js_and_filled_by_js():
    _, body = req(make(), "GET", "/", query="s=Martin-Home")
    assert 'id="tz" name="tz" value=""' in body
    assert "Intl.DateTimeFormat().resolvedOptions().timeZone" in body


def test_assets_under_budget():
    total = sum(os.path.getsize(os.path.join(WWW, f)) for f in os.listdir(WWW))
    assert total <= BUDGET, "www/ is %d bytes, over the %d budget" % (total, BUDGET)


# ---------------------------------------------------------------- connect flow


def test_wrong_password_fails_and_saves_nothing():
    sess = make("wrong_password")
    head, _ = req(sess, "POST", "/connect", b"ssid=Martin-Home&psk=wrong-password&tz=America%2FChicago")
    assert code(head) == 303 and location(head) == "/"
    assert sess.state == "failed" and sess.reason == "wrong_password"
    assert [c[0] for c in sess.calls] == ["join"]
    _, body = req(sess, "GET", "/")
    assert "The password was wrong." in body and 'value="America/Chicago"' in body


def test_right_password_joins_saves_then_done():
    sess = make("ok", tz_fn=lambda n: "CST6CDT,M3.2.0,M11.1.0" if n == "America/Chicago" else None)
    head, body = req(sess, "POST", "/connect", b'{"ssid": "Martin-Home", "psk": "right-password", "tz": "America/Chicago"}',
                     headers={"content-type": "application/json", "accept": "application/json"})
    assert code(head) == 200 and json.loads(body)["state"] == "connecting"
    assert sess.state == "connected"
    assert sess.calls == [("join", "Martin-Home", "right-password"),
                          ("save", "Martin-Home", "right-password", "America/Chicago", "CST6CDT,M3.2.0,M11.1.0")]
    assert sess.finished(sess.clock(), 600) is None  # waits for /done
    head, _ = req(sess, "POST", "/done")
    assert code(head) == 303 and sess.state == "done"
    assert sess.finished(sess.clock(), 600) == "joined"
    _, body = req(sess, "GET", "/")
    assert "You can close this page" in body


def test_connected_closes_by_itself_after_60_s():
    sess = make("ok")
    req(sess, "POST", "/connect", b"ssid=Martin-Home&psk=right-password")
    sess.clock.t += portal.DONE_AFTER_S - 1
    assert sess.finished(0, 10 ** 6) is None
    sess.clock.t += 1
    assert sess.finished(0, 10 ** 6) == "joined"


def test_hidden_network_path():
    sess = make("ok")
    _, body = req(sess, "GET", "/", query="other=1")
    head, _ = req(sess, "POST", "/connect", b"ssid=SecretNet&psk=hidden-password&hidden=1&tz=")
    assert sess.state == "connected" and sess.hidden
    assert sess.calls[0] == ("join", "SecretNet", "hidden-password")
    assert sess.calls[1] == ("save", "SecretNet", "hidden-password", "", None)


def test_hidden_open_network_needs_no_password():
    sess = make("ok")
    req(sess, "POST", "/connect", b"ssid=OpenHidden&psk=&hidden=1")
    assert sess.state == "connected"


@pytest.mark.parametrize("body, reason", [
    (b"ssid=Martin-Home&psk=short", "bad_password"),
    (b"ssid=Martin-Home&psk=" + b"x" * 65, "bad_password"),
    (b"ssid=Martin-Home&psk=", "need_password"),
    (b"ssid=&psk=password123", "bad_ssid"),
    (b"ssid=" + b"x" * 33 + b"&psk=password123", "bad_ssid"),
    (b"ssid=Office-8021X&psk=password123", "enterprise"),
    (b"ssid=WPA3-only&psk=password123", "wpa3"),
    (b"ssid=Martin-Home&psk=password123&tz=Not%20A%20Zone", "bad_tz"),
    (b"ssid=Martin-Home&psk=password123&tz=Mars/Base", "bad_tz"),  # tz_fn says unknown
])
def test_bad_input_refused_before_joining(body, reason):
    sess = make("ok", tz_fn=lambda n: None if n == "Mars/Base" else "UTC0")
    head, out = req(sess, "POST", "/connect", body, headers={"accept": "application/json"})
    assert code(head) == 400 and json.loads(out)["reason"] == reason
    assert sess.state == "failed" and sess.calls == []


def test_64_hex_psk_is_allowed():
    sess = make("ok")
    req(sess, "POST", "/connect", b"ssid=Martin-Home&psk=" + b"ab" * 32)
    assert sess.state == "connected"


def test_without_s1_tz_is_stored_without_posix():
    sess = make("ok", tz_fn=None)
    req(sess, "POST", "/connect", b"ssid=Martin-Home&psk=right-password&tz=Australia%2FPerth")
    assert sess.calls[1] == ("save", "Martin-Home", "right-password", "Australia/Perth", None)


def test_second_connect_while_connecting_is_409():
    sess = make()
    sess.state = "connecting"
    head, _ = req(sess, "POST", "/connect", b"ssid=Martin-Home&psk=password123", headers={"accept": "application/json"})
    assert code(head) == 409


def test_done_before_connected_is_refused():
    sess = make()
    head, _ = req(sess, "POST", "/done", headers={"accept": "application/json"})
    assert code(head) == 409 and sess.state == "idle"


def test_get_connect_redirects():
    head, _ = req(make(), "GET", "/connect")
    assert code(head) == 302


def test_scan_again_rescans():
    sess = make()
    sess.scan_fn = lambda: [("Fresh", -30, 3, 1)]
    _, body = req(sess, "GET", "/", query="scan=1")
    assert "Fresh" in body and "Martin-Home" not in body


def test_scan_again_after_a_failure_shows_the_list():
    sess = make("wrong_password")
    req(sess, "POST", "/connect", b"ssid=Martin-Home&psk=wrong-password")
    _, body = req(sess, "GET", "/", query="scan=1")
    assert "Choose Wi-Fi" in body
    _, body = req(sess, "GET", "/")
    assert "Try again" in body


# ---------------------------------------------------------------- saving and timeout


def test_save_writes_secrets_and_config(data_dir, monkeypatch):
    sec, cfg = str(data_dir / "secrets.json"), str(data_dir / "config.json")
    monkeypatch.setattr(wifi.save_network, "__defaults__", (sec,))
    monkeypatch.setattr(config.load_config, "__defaults__", (cfg,))
    monkeypatch.setattr(config.save_config, "__defaults__", (cfg,))
    config.save_secrets({"v": 1, "wifi": [{"ssid": "Old", "psk": "old-password"}], "ap_password": "11112222",
                         "ticktick": {}}, sec)
    portal.save("New", "new-password", "Australia/Perth", "AWST-8")
    assert [n["ssid"] for n in config.load_secrets(sec)["wifi"]] == ["New", "Old"]
    c = config.load_config(cfg)
    assert (c["tz_name"], c["tz_posix"]) == ("Australia/Perth", "AWST-8")
    portal.save("New", "new-password", "Europe/Paris", None)  # no S1: posix stays valid (C-2)
    c = config.load_config(cfg)
    assert c["tz_name"] == "Europe/Paris" and c["tz_posix"] == "AWST-8"
    C.validate_config(c)


def test_timeout_without_anyone():
    sess = make()
    t0 = sess.clock()
    sess.clock.t = t0 + 599
    assert sess.finished(t0, 600) is None
    sess.clock.t = t0 + 600
    assert sess.finished(t0, 600) == "timeout"


def test_recent_activity_or_a_join_holds_the_timeout():
    sess = make()
    t0 = sess.clock()
    sess.clock.t = t0 + 590
    sess.touch()
    sess.clock.t = t0 + 620
    assert sess.finished(t0, 600) is None
    sess.clock.t = t0 + 590 + portal.ACTIVE_GRACE_S
    assert sess.finished(t0, 600) == "timeout"
    sess.state = "connecting"
    assert sess.finished(t0, 600) is None


def test_fallback_notice_on_the_page_and_old_networks_kept():
    sess = make("wrong_password")
    sess.notice = "Couldn't reach <Martin-Home> on 3 wakes"
    _, body = req(sess, "GET", "/")
    assert "Couldn&#39;t reach &lt;Martin-Home&gt; on 3 wakes" in body
    req(sess, "POST", "/connect", b"ssid=Martin-Home&psk=wrong-password")
    assert all(c[0] != "save" for c in sess.calls)


def test_psk_never_logged(monkeypatch):
    lines = []
    monkeypatch.setattr(log, "_secrets_loaded", True)
    real = log.format_line
    monkeypatch.setattr(log, "format_line", lambda *a, **k: lines.append(real(*a, **k)) or lines[-1])
    sess = make("wrong_password")
    req(sess, "POST", "/connect", b"ssid=Martin-Home&psk=my-very-secret-pw")
    assert lines and not any("my-very-secret-pw" in l for l in lines)


def test_valid_tz_names():
    assert portal.valid_tz_name("America/Argentina/Buenos_Aires")
    assert portal.valid_tz_name("Etc/GMT+5")
    assert not portal.valid_tz_name("../etc/passwd ")
    assert not portal.valid_tz_name("x" * 65)
