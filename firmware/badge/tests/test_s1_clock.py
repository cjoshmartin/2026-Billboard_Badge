"""S1: cal/clock.py: next_wake across midnight, month, year and DST; NTP parsing."""

import struct

import pytest

from cal import clock, tz

NY = "EST5EDT,M3.2.0,M11.1.0"
SYDNEY = "AEST-10AEDT,M10.1.0,M4.1.0/3"
WAKES = ["00:05", "07:00", "12:00", "18:00"]


@pytest.fixture(autouse=True)
def _log_to_tmp(tmp_path, monkeypatch):
    from cal import log

    monkeypatch.setattr(log, "path", str(tmp_path / "log.txt"))
    monkeypatch.setattr(log, "echo", False)


def L(y, m, d, hh, mm, ss=0, rule=NY):
    """A local New York time as a Unix instant."""
    return tz.local_to_utc(y, m, d, hh, mm, ss, rule)


def nw(t, rule=NY, wakes=WAKES):
    return clock.next_wake(t, wakes, rule)


def local(t, rule=NY):
    return tz.utc_to_local(t, rule)[:5]


def test_2359_to_0005_next_day():
    assert local(nw(L(2026, 12, 12, 23, 59))) == (2026, 12, 13, 0, 5)


def test_after_1800_goes_to_0005():
    assert local(nw(L(2026, 12, 12, 18, 0, 30))) == (2026, 12, 13, 0, 5)
    assert local(nw(L(2026, 12, 12, 18, 0, 0))) == (2026, 12, 13, 0, 5)


def test_ordinary_steps():
    assert local(nw(L(2026, 12, 12, 0, 6))) == (2026, 12, 12, 7, 0)
    assert local(nw(L(2026, 12, 12, 7, 0, 5))) == (2026, 12, 12, 12, 0)
    assert local(nw(L(2026, 12, 12, 9, 30))) == (2026, 12, 12, 12, 0)
    assert local(nw(L(2026, 12, 12, 12, 1))) == (2026, 12, 12, 18, 0)


def test_early_window():
    # a timer wake up to 2 min early does its update and skips to the next wake time
    assert local(nw(L(2026, 12, 12, 17, 58, 30))) == (2026, 12, 13, 0, 5)
    assert local(nw(L(2026, 12, 12, 17, 58, 0))) == (2026, 12, 13, 0, 5)  # exactly 2 min: on time
    assert local(nw(L(2026, 12, 12, 17, 57, 59))) == (2026, 12, 12, 18, 0)  # more than 2 min early
    assert local(nw(L(2026, 12, 12, 17, 50))) == (2026, 12, 12, 18, 0)
    # early_s=0: strictly after now
    assert local(clock.next_wake(L(2026, 12, 12, 17, 59), WAKES, NY, early_s=0)) == (2026, 12, 12, 18, 0)


def test_month_and_year_ends():
    assert local(nw(L(2026, 12, 31, 18, 1))) == (2027, 1, 1, 0, 5)
    assert local(nw(L(2026, 12, 31, 23, 59, 59))) == (2027, 1, 1, 0, 5)
    assert local(nw(L(2026, 11, 30, 20, 0))) == (2026, 12, 1, 0, 5)
    assert local(nw(L(2028, 2, 28, 19, 0))) == (2028, 2, 29, 0, 5)  # leap day
    assert local(nw(L(2027, 2, 28, 19, 0))) == (2027, 3, 1, 0, 5)


def test_dst_nights_new_york():
    # Spring forward, Sun 8 Mar 2026 (2:00 -> 3:00): the night is an hour shorter
    t = L(2026, 3, 7, 18, 1)
    w = nw(t)
    assert local(w) == (2026, 3, 8, 0, 5)
    w2 = nw(w + 1)
    assert local(w2) == (2026, 3, 8, 7, 0)
    assert w2 - w == 7 * 3600 - 5 * 60 - 3600  # 00:05 EST -> 07:00 EDT
    assert tz.utc_offset(w2, NY) == -4 * 3600
    # Fall back, Sun 1 Nov 2026 (2:00 -> 1:00): an hour longer
    w = nw(L(2026, 10, 31, 18, 1))
    assert local(w) == (2026, 11, 1, 0, 5)
    w2 = nw(w + 1)
    assert local(w2) == (2026, 11, 1, 7, 0)
    assert w2 - w == 7 * 3600 - 5 * 60 + 3600
    # 2027's nights too
    assert local(nw(nw(L(2027, 3, 13, 18, 1)) + 1)) == (2027, 3, 14, 7, 0)
    assert local(nw(nw(L(2027, 11, 6, 18, 1)) + 1)) == (2027, 11, 7, 7, 0)


def test_dst_wake_in_the_gap_and_the_overlap():
    wakes = ["01:30", "02:30"]
    # 2:30 doesn't exist on 8 Mar 2026: it's at 3:30 EDT, right after the jump
    w = nw(L(2026, 3, 8, 1, 31), NY, wakes)
    assert local(w) == (2026, 3, 8, 3, 30)
    # 1:30 happens twice on 1 Nov 2026: one wake, the first (EDT) one
    w = nw(L(2026, 11, 1, 0, 0), NY, wakes)
    assert local(w) == (2026, 11, 1, 1, 30) and tz.utc_offset(w, NY) == -4 * 3600
    w2 = nw(w + 1, NY, wakes)
    assert local(w2) == (2026, 11, 1, 2, 30)  # the second 1:30 is skipped


def test_southern_dst_night():
    # Sydney springs forward Sun 4 Oct 2026 2:00 -> 3:00
    w = nw(L(2026, 10, 3, 18, 1, rule=SYDNEY), SYDNEY)
    assert local(w, SYDNEY) == (2026, 10, 4, 0, 5)
    assert local(nw(w + 1, SYDNEY), SYDNEY) == (2026, 10, 4, 7, 0)


def test_every_wake_is_on_a_wake_time_for_a_year():
    t = L(2026, 1, 1, 0, 0)
    end = L(2028, 1, 1, 0, 0)
    n = 0
    while t < end:
        w = nw(t)
        assert w > t + clock.EARLY_S
        assert "%02d:%02d" % local(w)[3:5] in WAKES
        assert w - t <= 8 * 3600  # 18:00 -> 00:05 is the longest gap (+1 h at fall back)
        t = w
        n += 1
    assert n == 4 * 730 + 1  # the last one is 00:05 on 1 Jan 2028


def test_next_wake_reads_config(data_dir, monkeypatch):
    from cal import config
    from cal import contracts as C

    cfg = config.default_config()
    cfg["wake_times"] = ["06:30"]
    cfg["tz_posix"] = "IST-5:30"
    cfg["tz_name"] = "Asia/Kolkata"
    p = str(data_dir / "config.json")
    with open(p, "w") as f:
        import json

        json.dump(cfg, f)
    monkeypatch.setattr(C, "CONFIG_PATH", p)
    monkeypatch.setattr(config.load_config, "__defaults__", (p,))
    assert clock.rule() == "IST-5:30"
    w = clock.next_wake(tz.join(2026, 12, 12, 0, 0))  # 05:30 IST
    assert tz.utc_to_local(w, "IST-5:30")[:5] == (2026, 12, 12, 6, 30)
    assert clock.hhmm(w) == "06:30"


def test_rule_prefers_the_name_over_a_stale_posix():
    # what the badge had: a setup saved Chicago before S1, tz_posix still New York's default
    cfg = {"tz_name": "America/Chicago", "tz_posix": "EST5EDT,M3.2.0,M11.1.0"}
    assert clock.rule(cfg) == "CST6CDT,M3.2.0,M11.1.0"


def test_rule_falls_back():
    assert clock.rule({"tz_posix": "EST5EDT,M3.2.0,M11.1.0", "tz_name": "x"}) == NY
    assert clock.rule({"tz_posix": "", "tz_name": "Europe/London"}) == "GMT0BST,M3.5.0/1,M10.5.0"
    assert clock.rule({"tz_posix": "garbage", "tz_name": "Nowhere"}) == "UTC0"
    assert clock.rule({"tz_posix": None, "tz_name": None}) == "UTC0"


def test_local_now_shape():
    t = tz.join(2026, 12, 12, 20, 0, 0)  # 15:00 EST, a Saturday
    assert clock.local_now(t, NY) == (2026, 12, 12, 15, 0, 5)


def test_early_by():
    assert clock.early_by(1000, 880) == 120
    assert clock.early_by(1000, 1300) == -300


def _reply(unix_s, frac=0, mode=4, stratum=2):
    pkt = bytearray(48)
    pkt[0] = (4 << 3) | mode
    pkt[1] = stratum
    pkt[40:48] = struct.pack("!II", unix_s + 2208988800, frac)
    return bytes(pkt)


def test_parse_reply():
    t = 1797094831
    assert clock.parse_reply(_reply(t)) == t * 1000
    assert clock.parse_reply(_reply(t, 1 << 31), rtt_ms=40) == t * 1000 + 500 + 20
    with pytest.raises(OSError):
        clock.parse_reply(_reply(t, mode=3))
    with pytest.raises(OSError):
        clock.parse_reply(_reply(t, stratum=0))  # kiss-of-death
    with pytest.raises(OSError):
        clock.parse_reply(b"\x24" * 20)


def test_sync_tries_servers_in_turn(monkeypatch):
    calls = []
    t = 1797094831000

    def query(host, timeout_s):
        calls.append(host)
        if len(calls) < 4:
            raise OSError("timeout")
        return t, 30

    set_to = []
    monkeypatch.setattr(clock, "ntp_query", query)
    monkeypatch.setattr(clock, "set_rtc", lambda ms: set_to.append(ms))
    assert clock.sync() is True
    assert calls == list(clock.NTP_SERVERS) + [clock.NTP_SERVERS[0]]
    assert abs(set_to[0] - t) < 50


def test_sync_gives_up(monkeypatch):
    def query(host, timeout_s):
        raise OSError("no route")

    monkeypatch.setattr(clock, "ntp_query", query)
    monkeypatch.setattr(clock, "set_rtc", lambda ms: pytest.fail("set without a reply"))
    assert clock.sync() is False


def test_sync_rejects_old_time(monkeypatch):
    monkeypatch.setattr(clock, "ntp_query", lambda h, timeout_s: (946684800000, 10))
    monkeypatch.setattr(clock, "set_rtc", lambda ms: pytest.fail("set to 2000"))
    assert clock.sync() is False


def test_is_set():
    assert not clock.is_set(946684800 + 3600)
    assert clock.is_set(1797094831)
