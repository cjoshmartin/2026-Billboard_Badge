"""G1 setup page: /calendar (paste the Google Calendar secret link), how it
closes the portal, and that the link never reaches a page or the log."""

import json

from cal import config
from test_t1_portal import env, req, wifi_saved  # noqa: F401  (T1's portal harness)

LINK = "https://calendar.google.com/calendar/ical/someone%40example.com/private-0123456789abcdef0123456789abcdef/basic.ics"
LINK2 = LINK.replace("someone", "another")


def test_choose_page_links_to_the_calendar_step(env):  # noqa: F811
    _, _, page = req(env, "GET", "/")
    assert 'href="/calendar"' in page and "Google Calendar link" in page


def test_paste_saves_c3_gcal_and_done_closes_the_portal(env):  # noqa: F811
    wifi_saved(env)
    code, _, page = req(env, "GET", "/calendar")
    assert code == 200 and 'name="link1"' in page and 'action="/calendar"' in page
    code, head, _ = req(env, "POST", "/calendar", {"link1": " webcal://" + LINK[8:] + "\n", "link2": LINK2})
    assert code == 303 and "Location: /calendar" in head
    sec = config.load_secrets()
    assert sec["gcal"] == {"urls": [LINK, LINK2], "saved_at": None}
    assert sec["wifi"][0]["ssid"] == "Home"
    _, _, page = req(env, "GET", "/calendar")
    assert "Saved" in page and "2 calendar links" in page and 'action="/done"' in page
    assert LINK not in page and "private-" not in page
    req(env, "POST", "/done", {})
    assert env.state == "done" and env.finished(990, 600) == "joined"
    assert not any("private-" in line for line in env.logs)


def test_a_bad_or_public_link_saves_nothing(env):  # noqa: F811
    wifi_saved(env)
    for bad in ("copied the wrong thing", LINK.replace("private-0123456789abcdef0123456789abcdef", "public"), ""):
        code, _, page = req(env, "POST", "/calendar", {"link1": bad})
        assert code == 400 and "isn't a calendar link" in page
        assert "private-" not in page
    assert "gcal" not in config.load_secrets()
    req(env, "POST", "/done", {})
    assert env.state == "idle"


def test_form_says_how_many_are_saved_but_never_shows_them(env):  # noqa: F811
    req(env, "POST", "/calendar", {"link1": LINK})
    env.gcal_saved = 0  # a later visit
    _, _, page = req(env, "GET", "/calendar")
    assert "1 calendar link saved" in page and "private-" not in page


def test_json_post(env):  # noqa: F811
    wifi_saved(env)
    code, _, out = req(env, "POST", "/calendar", {"link1": LINK}, {"content-type": "application/json",
                                                                   "accept": "application/json"})
    assert code == 200 and json.loads(out) == {"state": "calendar", "saved": True, "can_finish": True}


def test_two_links_fit_the_request_limit(env):  # noqa: F811
    from cal.portal import http, pages

    body = "&".join("%s=%s" % (k, pages.quote(v)) for k, v in (("link1", LINK), ("link2", LINK2)))
    assert len(body) < http.MAX_BODY


def test_calendar_page_fits_the_page_budget(env):  # noqa: F811
    _, _, page = req(env, "GET", "/calendar")
    assert len(page.encode()) < 8 * 1024
