"""S1: cal/tz.py, POSIX TZ rules. Transition instants are written out by hand
(from the published 2026/2027 DST dates), so these tests don't lean on the
host's own time zone database."""

import pytest

from cal import tz

NY = "EST5EDT,M3.2.0,M11.1.0"
LONDON = "GMT0BST,M3.5.0/1,M10.5.0"
LA = "PST8PDT,M3.2.0,M11.1.0"
KOLKATA = "IST-5:30"
LORD_HOWE = "<+1030>-10:30<+11>-11,M10.1.0,M4.1.0"
SYDNEY = "AEST-10AEDT,M10.1.0,M4.1.0/3"
UTC = "UTC0"

H = 3600


def U(y, m, d, hh=0, mm=0, ss=0):
    """A UTC instant."""
    return tz.join(y, m, d, hh, mm, ss)


# ---------------------------------------------------------------- civil helpers


def test_civil_round_trip_and_weekday():
    import calendar
    import datetime as dt

    for days in range(-800, 40000, 37):
        y, m, d = tz.civil_from_days(days)
        assert tz.days_from_civil(y, m, d) == days
        assert dt.date(1970, 1, 1) + dt.timedelta(days=days) == dt.date(y, m, d)
        assert tz.weekday(days) == dt.date(y, m, d).weekday()
    import time

    assert tz.split(1797094831) == tuple(time.gmtime(1797094831))[:6] + (time.gmtime(1797094831).tm_wday, time.gmtime(1797094831).tm_yday)
    assert tz.join(2026, 12, 12, 15, 0, 31) == calendar.timegm((2026, 12, 12, 15, 0, 31))


# ---------------------------------------------------------------- parsing


def test_parse_forms():
    r = tz.parse(NY)
    assert (r.std_name, r.std_off, r.dst_name, r.dst_off) == ("EST", -5 * H, "EDT", -4 * H)
    assert r.start == ("M", 3, 2, 0, 7200) and r.end == ("M", 11, 1, 0, 7200)
    r = tz.parse(KOLKATA)
    assert r.std_off == 5 * H + 30 * 60 and not r.has_dst
    r = tz.parse(LORD_HOWE)
    assert (r.std_name, r.std_off, r.dst_name, r.dst_off) == ("+1030", 37800, "+11", 39600)
    r = tz.parse("<-02>2<-01>,M3.5.0/-1,M10.5.0/0")  # America/Nuuk: negative time
    assert r.start[-1] == -3600 and r.end[-1] == 0
    r = tz.parse("<-04>4<-03>,M9.1.6/24,M4.1.6/24")  # Santiago: /24
    assert r.start[-1] == 24 * H
    r = tz.parse("<+1245>-12:45<+1345>,M9.5.0/2:45,M4.1.0/3:45")  # Chatham
    assert r.std_off == 12 * H + 45 * 60 and r.start[-1] == 2 * H + 45 * 60
    r = tz.parse("EST5EDT")  # no rules: the US ones
    assert r.start == ("M", 3, 2, 0, 7200)
    r = tz.parse("XXX3YYY,J60/2:30:15,300")
    assert r.start == ("J", 60, 2 * H + 30 * 60 + 15) and r.end == ("N", 300, 7200)
    r = tz.parse("ABC+3:15:30")
    assert r.std_off == -(3 * H + 15 * 60 + 30)


@pytest.mark.parametrize("bad", ["", "E5", "EST", "EST5EDT,M3.2", "EST5EDT,M13.1.0,M11.1.0",
                                 "EST5EDT,M3.6.0,M11.1.0", "EST5EDT,M3.2.7,M11.1.0", "<+05", "EST5x",
                                 "EST5EDT,M3.2.0", "EST5EDT,J0,J1", "EST25", None, 5])
def test_parse_rejects(bad):
    with pytest.raises(ValueError):
        tz.parse(bad)


# ---------------------------------------------------------------- zones


def _check(rule, before_after):
    """[(utc instant of a change, offset just before, offset at/after)]"""
    for t, before, after in before_after:
        assert tz.utc_offset(t - 1, rule) == before, (rule, t, "before")
        assert tz.utc_offset(t, rule) == after, (rule, t, "after")


def test_new_york_2026_2027():
    _check(NY, [
        (U(2026, 3, 8, 7), -5 * H, -4 * H),    # 2:00 EST -> 3:00 EDT
        (U(2026, 11, 1, 6), -4 * H, -5 * H),   # 2:00 EDT -> 1:00 EST
        (U(2027, 3, 14, 7), -5 * H, -4 * H),
        (U(2027, 11, 7, 6), -4 * H, -5 * H),
    ])
    assert tz.utc_to_local(U(2026, 12, 12, 17, 0, 3), NY)[:6] == (2026, 12, 12, 12, 0, 3)
    assert tz.utc_to_local(U(2026, 7, 4, 16), NY)[:6] == (2026, 7, 4, 12, 0, 0)


def test_london_2026_2027():
    _check(LONDON, [
        (U(2026, 3, 29, 1), 0, H),
        (U(2026, 10, 25, 1), H, 0),
        (U(2027, 3, 28, 1), 0, H),
        (U(2027, 10, 31, 1), H, 0),
    ])


def test_los_angeles_2026_2027():
    _check(LA, [
        (U(2026, 3, 8, 10), -8 * H, -7 * H),
        (U(2026, 11, 1, 9), -7 * H, -8 * H),
        (U(2027, 3, 14, 10), -8 * H, -7 * H),
        (U(2027, 11, 7, 9), -7 * H, -8 * H),
    ])


def test_kolkata_no_dst():
    off = 5 * H + 30 * 60
    for t in (U(2026, 1, 1), U(2026, 3, 8, 7), U(2026, 7, 1), U(2027, 11, 7, 6), U(2027, 12, 31, 23)):
        assert tz.utc_offset(t, KOLKATA) == off
        assert not tz.is_dst(t, KOLKATA)
    assert tz.utc_to_local(U(2026, 12, 12, 18, 35), KOLKATA)[:5] == (2026, 12, 13, 0, 5)


def test_lord_howe_30_minute_dst():
    _check(LORD_HOWE, [
        (U(2026, 4, 4, 15), 11 * H, 10 * H + 30 * 60),     # 2:00 +11 -> 1:30 +1030, 5 Apr
        (U(2026, 10, 3, 15, 30), 10 * H + 30 * 60, 11 * H),  # 2:00 +1030 -> 2:30 +11, 4 Oct
        (U(2027, 4, 3, 15), 11 * H, 10 * H + 30 * 60),
        (U(2027, 10, 2, 15, 30), 10 * H + 30 * 60, 11 * H),
    ])


def test_sydney_southern_hemisphere():
    _check(SYDNEY, [
        (U(2026, 4, 4, 16), 11 * H, 10 * H),   # 3:00 AEDT -> 2:00 AEST, 5 Apr
        (U(2026, 10, 3, 16), 10 * H, 11 * H),  # 2:00 AEST -> 3:00 AEDT, 4 Oct
        (U(2027, 4, 3, 16), 11 * H, 10 * H),
        (U(2027, 10, 2, 16), 10 * H, 11 * H),
    ])
    assert tz.is_dst(U(2026, 1, 15), SYDNEY) and tz.is_dst(U(2026, 12, 31, 23), SYDNEY)
    assert not tz.is_dst(U(2026, 7, 1), SYDNEY)
    # New Year's Eve: local midnight is 13:00 UTC on the 31st
    assert tz.utc_to_local(U(2026, 12, 31, 13), SYDNEY)[:4] == (2027, 1, 1, 0)


def test_utc():
    for t in (0, U(2026, 3, 8, 7), U(2027, 10, 31, 1)):
        assert tz.utc_offset(t, UTC) == 0
        assert tz.utc_to_local(t, UTC) == tz.split(t)


def test_negative_dst_dublin_and_odd_times():
    dublin = "IST-1GMT0,M10.5.0,M3.5.0/1"  # Irish "winter time" is the DST of this form
    for t in (U(2026, 1, 15), U(2026, 7, 1), U(2026, 3, 29, 1) - 1, U(2026, 3, 29, 1),
              U(2026, 10, 25, 1) - 1, U(2026, 10, 25, 1)):
        assert tz.utc_offset(t, dublin) == tz.utc_offset(t, "GMT0IST,M3.5.0/1,M10.5.0"), t
    nuuk = "<-02>2<-01>,M3.5.0/-1,M10.5.0/0"  # Saturday 22:00 / 24:00 local
    _check(nuuk, [(U(2026, 3, 29, 1) - 0, -2 * H, -1 * H), (U(2026, 10, 25, 1), -1 * H, -2 * H)])
    santiago = "<-04>4<-03>,M9.1.6/24,M4.1.6/24"  # 24:00 on the first Saturday
    _check(santiago, [(U(2026, 9, 6, 4), -4 * H, -3 * H), (U(2026, 4, 5, 3), -3 * H, -4 * H)])


def test_julian_forms():
    # J60 is 1 March in every year; 59 (0-based) is 1 March in a common year, 29 Feb in a leap one
    r = "AAA0BBB,J60/0,J305/0"
    _check(r, [(U(2028, 3, 1), 0, H), (U(2027, 3, 1), 0, H)])
    r = "AAA0BBB,59/0,304/0"
    _check(r, [(U(2028, 2, 29), 0, H), (U(2027, 3, 1), 0, H)])


# ---------------------------------------------------------------- local_to_utc


def test_local_to_utc_plain_and_round_trip():
    for rule in (NY, LONDON, LA, KOLKATA, LORD_HOWE, SYDNEY, UTC):
        for t in range(U(2026, 1, 1), U(2028, 1, 1), 7 * 3600 + 13 * 60):
            lt = tz.utc_to_local(t, rule)
            back = tz.local_to_utc(lt[0], lt[1], lt[2], lt[3], lt[4], lt[5], rule)
            if back != t:  # only the repeated hour may map back to the other instant
                assert back == t - (tz.parse(rule).dst_off - tz.parse(rule).std_off), (rule, t)
    assert tz.local_to_utc(2026, 12, 12, 18, 0, 0, NY) == U(2026, 12, 12, 23)
    assert tz.local_to_utc(2026, 12, 13, 0, 5, 0, KOLKATA) == U(2026, 12, 12, 18, 35)


def test_local_to_utc_gap_moves_forward():
    # 2:30 on 8 Mar 2026 doesn't exist in New York: it's read as EST -> 3:30 EDT
    assert tz.local_to_utc(2026, 3, 8, 2, 30, 0, NY) == U(2026, 3, 8, 7, 30)
    assert tz.utc_to_local(U(2026, 3, 8, 7, 30), NY)[3:5] == (3, 30)
    # Lord Howe's half-hour gap: 2:15 on 4 Oct 2026 -> 2:45 +11
    t = tz.local_to_utc(2026, 10, 4, 2, 15, 0, LORD_HOWE)
    assert tz.utc_to_local(t, LORD_HOWE)[3:5] == (2, 45)
    # Sydney spring forward 4 Oct 2026 2:00 -> 3:00
    t = tz.local_to_utc(2026, 10, 4, 2, 30, 0, SYDNEY)
    assert tz.utc_to_local(t, SYDNEY)[3:5] == (3, 30)


def test_local_to_utc_overlap_takes_the_first():
    # 1:30 on 1 Nov 2026 happens twice in New York: EDT (5:30 UTC) first
    assert tz.local_to_utc(2026, 11, 1, 1, 30, 0, NY) == U(2026, 11, 1, 5, 30)
    # Sydney: 2:30 on 5 Apr 2026 happens twice: AEDT (15:30 UTC on the 4th) first
    assert tz.local_to_utc(2026, 4, 5, 2, 30, 0, SYDNEY) == U(2026, 4, 4, 15, 30)
    # London 25 Oct 2026, 1:30 BST first
    assert tz.local_to_utc(2026, 10, 25, 1, 30, 0, LONDON) == U(2026, 10, 25, 0, 30)


def test_against_zoneinfo_hourly():
    zoneinfo = pytest.importorskip("zoneinfo")
    import datetime as dt

    zones = {"America/New_York": NY, "Europe/London": LONDON, "America/Los_Angeles": LA,
             "Asia/Kolkata": KOLKATA, "Australia/Lord_Howe": LORD_HOWE,
             "Australia/Sydney": SYDNEY, "Etc/UTC": UTC}
    for name, rule in zones.items():
        z = zoneinfo.ZoneInfo(name)
        for t in range(U(2026, 1, 1), U(2028, 1, 1), 1800):
            want = dt.datetime.fromtimestamp(t, z).utcoffset().total_seconds()
            assert tz.utc_offset(t, rule) == want, (name, t)
