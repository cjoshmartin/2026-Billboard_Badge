"""G1: tools/gcal_link.py (the Mac side of the secret link) and readlog's v4 lines."""

import json
import os
import stat
import sys

import pytest

TOOLS = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))),
                     "tools")
sys.path.insert(0, TOOLS)

import gcal_link as G  # noqa: E402

LINK = "https://calendar.google.com/calendar/ical/someone%40example.com/private-0123456789abcdef0123456789abcdef/basic.ics"
ICS = os.path.join(os.path.dirname(__file__), "fixtures", "events", "ics")


def test_clean_link():
    assert G.clean_link(LINK) == (LINK, None)
    assert G.clean_link(" webcal://" + LINK[8:] + "\n") == (LINK, None)
    assert G.clean_link("") == (None, None)
    for bad in ("https://example.com/x.ics", LINK.replace("private-0123456789abcdef0123456789abcdef", "public"),
                LINK.replace("private-", ""), LINK[:-4]):
        link, why = G.clean_link(bad)
        assert link is None and why
    assert "share link" in G.clean_link("https://calendar.google.com/calendar/u/0?cid=c29tZW9uZUBleGFtcGxlLmNvbQ")[1]
    assert "public address" in G.clean_link(LINK.replace("private-0123456789abcdef0123456789abcdef", "public"))[1]


def test_shape_never_holds_the_secret():
    s = G.shape(LINK)
    assert "someone" not in s and "0123456789abcdef" not in s and "private-<32 chars>" in s


def test_env_file_is_private(tmp_path, monkeypatch):
    p = tmp_path / "gcal.env"
    monkeypatch.setenv("GCAL_ENV", str(p))
    G.save_env({"GCAL_ICS_URL_1": LINK, "GCAL_SAVED_AT": "2026-12-15T00:00:00+00:00"})
    assert stat.S_IMODE(os.stat(p).st_mode) == 0o600
    assert G.saved_links() == [LINK]
    os.chmod(p, 0o644)
    G.load_env()
    assert stat.S_IMODE(os.stat(p).st_mode) == 0o600


def test_status_masks(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("GCAL_ENV", str(tmp_path / "gcal.env"))
    G.save_env({"GCAL_ICS_URL_1": LINK, "GCAL_ICS_URL_2": LINK.replace("someone", "x")})
    G.cmd_status(None)
    out = capsys.readouterr().out
    assert "2 link(s)" in out and "private-0" not in out and "someone" not in out


def test_merge_secrets_keeps_the_rest():
    raw = json.dumps({"v": 1, "wifi": [{"ssid": "Home", "psk": "pw123456"}], "ap_password": "12345678",
                      "ticktick": {"access_token": "t" * 36}}).encode()
    out = json.loads(G.merge_secrets(raw, G.gcal_object([LINK], 1797000000)))
    assert out["gcal"] == {"urls": [LINK], "saved_at": 1797000000} and out["wifi"][0]["ssid"] == "Home"
    assert out["ticktick"]["access_token"] == "t" * 36
    assert "gcal" not in json.loads(G.merge_secrets(json.dumps(out).encode(), None))
    with pytest.raises(SystemExit):
        G.gcal_object([])


def test_stats_of_counts_without_titles():
    with open(os.path.join(ICS, "basic.ics")) as f:
        s = G.stats_of(f.read())
    # 8 multi-day all-day: the badge's 7 (with DURATION) plus the cancelled one, counted here too
    assert (s["vevents"], s["multi_day_all_day"], s["timed"], s["cancelled"]) == (10, 8, 1, 1)
    assert "Ski trip" not in json.dumps(s)


def test_on_lan():
    assert G.on_lan("192.168.1.20") and G.on_lan("10.0.0.5") and G.on_lan("127.0.0.1")
    assert not G.on_lan("8.8.8.8") and not G.on_lan("nonsense")


def test_readlog_reads_v1_to_v4():
    import readlog

    v3 = "3," + ",".join([""] * 15) + ",,,missing,800,badge-2"
    v4 = "4," + ",".join([""] * 15) + ",,,same,800,badge-3,ok,2100"
    a, b = readlog.parse_wakes("\n".join([v3, v4]))
    assert a["events"] == "" and a["ev_ms"] is None
    assert b["events"] == "ok" and b["ev_ms"] == 2100 and b["fw"] == "badge-3"
