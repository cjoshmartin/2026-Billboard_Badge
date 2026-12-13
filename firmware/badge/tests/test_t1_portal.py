"""T1 setup page: /ticktick (paste the read-only token), how it closes the
portal, and that the token never reaches a page or the log."""

import asyncio
import functools
import json

import pytest

from cal import config, contracts as C, log, portal, ticktick
from cal.portal import http, netlist, pages

TOKEN = "0a1b2c3d-4e5f-6a7b-8c9d-0e1f2a3b4c5d"
PHONE_NOW = 1797155465


@pytest.fixture
def env(monkeypatch, tmp_path):
    lines = []
    monkeypatch.setattr(log, "echo", False)
    monkeypatch.setattr(log, "_buf", lines)
    monkeypatch.setattr(log, "flush", lambda: None)
    monkeypatch.setattr(log, "_secrets_loaded", True)
    monkeypatch.setattr(log, "_secrets", [])
    p = str(tmp_path / "secrets.json")
    load, save = config.load_secrets, config.save_secrets
    monkeypatch.setattr(config, "load_secrets", lambda path=p: load(p))
    monkeypatch.setattr(config, "save_secrets", lambda sec, path=p: save(sec, p))
    from cal import clock

    monkeypatch.setattr(clock, "is_set", lambda *a: False)  # after a RESET the RTC isn't set
    s = portal.Session("192.168.4.1", netlist.build([("Home", -40, 3, 6)]), join_fn=None, save_fn=lambda *a: None,
                       clock=lambda: 1000.0, join_delay=0)
    s.logs = lines
    s.path = p
    return s


def wifi_saved(sess):
    config.save_secrets({"v": 1, "wifi": [{"ssid": "Home", "psk": "pw123456"}], "ap_password": "12345678",
                         "ticktick": {}})


def req(sess, method, path, form=None, headers=None):
    hdrs = {"host": "192.168.4.1"}
    hdrs.update(headers or {})
    body = b""
    if form is not None:
        if "json" in hdrs.get("content-type", ""):
            body = json.dumps(form).encode()
        else:
            body = "&".join("%s=%s" % (k, pages.quote(v)) for k, v in form.items()).encode()
    head, out = asyncio.run(http.route(sess, method, path, {}, hdrs, body))
    return int(head.decode().split(" ")[1]), head.decode(), out.decode()


def test_choose_page_links_to_the_ticktick_step(env):
    _, _, page = req(env, "GET", "/")
    assert 'href="/ticktick"' in page and "TickTick sign-in" in page


def test_paste_saves_c3_and_done_closes_the_portal(env):
    wifi_saved(env)
    code, _, page = req(env, "GET", "/ticktick")
    assert code == 200 and 'name="token"' in page and 'action="/ticktick"' in page
    code, head, _ = req(env, "POST", "/ticktick", {"token": "  Bearer " + TOKEN + "\n", "now": str(PHONE_NOW)})
    assert code == 303 and "Location: /ticktick" in head
    tt = config.load_secrets()["ticktick"]
    assert tt == {"access_token": TOKEN, "scope": "tasks:read", "obtained_at": PHONE_NOW,
                  "expires_at": PHONE_NOW + ticktick.TOKEN_LIFETIME_S}
    assert config.load_secrets()["wifi"][0]["ssid"] == "Home"
    code, _, page = req(env, "GET", "/ticktick")
    assert "Saved" in page and 'action="/done"' in page and TOKEN not in page
    assert env.finished(990, 600) is None
    code, _, _ = req(env, "POST", "/done", {})
    assert env.state == "done" and env.finished(990, 600) == "joined"
    assert not any(TOKEN in line for line in env.logs)


def test_without_saved_wifi_it_sends_you_to_pick_one(env):
    req(env, "POST", "/ticktick", {"token": TOKEN, "now": str(PHONE_NOW)})
    _, _, page = req(env, "GET", "/ticktick")
    assert 'action="/done"' not in page and "pick your Wi-Fi" in page
    req(env, "POST", "/done", {})
    assert env.state == "idle" and env.finished(990, 600) is None


def test_a_bad_paste_saves_nothing(env):
    wifi_saved(env)
    code, _, page = req(env, "POST", "/ticktick", {"token": "copied the wrong thing", "now": "x"})
    assert code == 400 and "isn't a TickTick code" in page
    assert config.load_secrets()["ticktick"] == {}
    req(env, "POST", "/done", {})
    assert env.state == "idle"


def test_json_post_and_no_phone_clock(env):
    wifi_saved(env)
    code, _, out = req(env, "POST", "/ticktick", {"token": TOKEN}, {"content-type": "application/json",
                                                                    "accept": "application/json"})
    assert code == 200 and json.loads(out) == {"state": "ticktick", "saved": True, "can_finish": True}
    assert config.load_secrets()["ticktick"]["obtained_at"] is None


def test_a_join_in_progress_is_not_cut_short(env):
    wifi_saved(env)
    req(env, "POST", "/ticktick", {"token": TOKEN})
    env.state = "connecting"
    assert env.done() is False


def test_ticktick_page_fits_the_page_budget(env):
    _, _, page = req(env, "GET", "/ticktick")
    assert len(page.encode()) < 8 * 1024
