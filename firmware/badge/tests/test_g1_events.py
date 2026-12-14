"""G1 (D-55): cal/events.py, the streaming .ics parser, recurrence, C-9 and the
wake's update step. Synthetic fixtures only (tests/fixtures/events/ics/):
made-up titles, Etc/UTC."""

import json
import os
import random

import pytest

from cal import contracts as C
from cal import events as E

ICS = os.path.join(os.path.dirname(__file__), "fixtures", "events", "ics")
TODAY = (2026, 12, 14)
LINK = "https://calendar.google.com/calendar/ical/someone%40example.com/private-0123456789abcdef0123456789abcdef/basic.ics"


def _ics(name):
    with open(os.path.join(ICS, name + ".ics"), "rb") as f:
        return f.read()


def _spans(evs):
    return [(e["start"], e["end"], e["title"]) for e in evs]


# ---------------------------------------------------------------- what counts as an event


def test_basic_keeps_only_multi_day_all_day_events_in_the_window():
    evs, p = E.parse_text(_ics("basic"), TODAY)
    assert _spans(evs) == [
        ("2026-11-28", "2026-12-02", "Ski trip"),  # from last month: DTEND 20261203 is exclusive
        ("2026-12-05", "2026-12-06", "Weekend with alarm"),  # its VALARM's DTSTART is ignored
        ("2026-12-09", "2026-12-11", "Design conference"),
        ("2026-12-19", "2026-12-20", "Café wörkshop , ; done there"),  # TEXT escapes undone
        ("2026-12-24", "2027-01-03", "Winter holiday break at the lake house with everyone"),
        ("2026-12-29", "2026-12-31", "Duration event"),  # DURATION:P3D
    ]
    s = p.stats()
    assert (s["vevents"], s["timed"], s["single_day"], s["cancelled"], s["outside"]) == (10, 1, 1, 1, 1)
    C.validate_events({"v": 1, "fetched_at": 0, "from": "2026-12-01", "to": "2027-01-31", "events": evs})


def test_lf_only_feed_is_the_same():
    a, _ = E.parse_text(_ics("basic"), TODAY)
    b, _ = E.parse_text(_ics("basic_lf"), TODAY)
    assert a == b


@pytest.mark.parametrize("size", [1, 2, 7, 74, 75, 76, 512, 4096])
def test_chunk_boundaries_dont_matter(size):
    """Bytes arrive in any pieces (TLS records, the gunzipper): a line, a fold
    or a UTF-8 character split across two pieces gives the same events."""
    want, _ = E.parse_text(_ics("basic"), TODAY)
    raw = _ics("basic")
    lo, hi = E.window(TODAY)
    p = E.Parser(lo, hi)
    for i in range(0, len(raw), size):
        p.feed(raw[i:i + size])
    assert p.close() == want


def test_random_chunks_recurring():
    want, _ = E.parse_text(_ics("recurring"), TODAY)
    raw = _ics("recurring")
    rnd = random.Random(5)
    for _ in range(20):
        lo, hi = E.window(TODAY)
        p = E.Parser(lo, hi)
        i = 0
        while i < len(raw):
            n = rnd.randint(1, 300)
            p.feed(raw[i:i + n])
            i += n
        assert p.close() == want


def test_window_is_this_month_and_next():
    assert [E.iso(d) for d in E.window((2026, 12, 14))] == ["2026-12-01", "2027-01-31"]
    assert [E.iso(d) for d in E.window((2027, 1, 31))] == ["2027-01-01", "2027-02-28"]
    assert [E.iso(d) for d in E.window((2028, 1, 5))] == ["2028-01-01", "2028-02-29"]


def _one(body, today=TODAY):
    text = "BEGIN:VCALENDAR\r\nVERSION:2.0\r\nBEGIN:VEVENT\r\n%s\r\nEND:VEVENT\r\nEND:VCALENDAR\r\n" % body
    return E.parse_text(text, today)[0]


def test_dtend_is_exclusive_two_days_minimum():
    assert _one("DTSTART;VALUE=DATE:20261214\r\nDTEND;VALUE=DATE:20261215\r\nSUMMARY:One") == []
    assert _spans(_one("DTSTART;VALUE=DATE:20261214\r\nDTEND;VALUE=DATE:20261216\r\nSUMMARY:Two")) == [
        ("2026-12-14", "2026-12-15", "Two")]
    assert _one("DTSTART;VALUE=DATE:20261214\r\nSUMMARY:No end") == []  # a date alone is one day


def test_timed_and_floating_datetimes_are_ignored():
    assert _one("DTSTART:20261214T090000Z\r\nDTEND:20261218T090000Z\r\nSUMMARY:Timed") == []
    assert _one("DTSTART:20261214T090000\r\nDTEND:20261218T090000\r\nSUMMARY:Floating") == []
    assert _one("DTSTART;VALUE=DATE:20261214\r\nDTEND:20261218T090000Z\r\nSUMMARY:Mixed") == []


def test_no_value_param_but_a_date_counts_as_all_day():
    assert len(_one("DTSTART:20261214\r\nDTEND:20261217\r\nSUMMARY:Bare dates")) == 1


def test_duration_forms():
    assert E.dur_days("P3D") == 3 and E.dur_days("P1W") == 7 and E.dur_days("P1W2D") == 9
    assert E.dur_days("PT36H") == 0 and E.dur_days("P1DT12H") == 0 and E.dur_days("-P2D") == 0
    assert E.dur_days("P2DT0H0M0S") == 2


def test_cancelled_and_missing_title():
    assert _one("DTSTART;VALUE=DATE:20261214\r\nDTEND;VALUE=DATE:20261217\r\nSTATUS:CANCELLED") == []
    (e,) = _one("DTSTART;VALUE=DATE:20261214\r\nDTEND;VALUE=DATE:20261217")
    assert e["title"] == "Event"


def test_long_title_is_cut_to_the_contract():
    (e,) = _one("DTSTART;VALUE=DATE:20261214\r\nDTEND;VALUE=DATE:20261217\r\nSUMMARY:" + "word " * 60)
    assert len(e["title"]) <= C.EVENT_TITLE_MAX


def test_quoted_param_with_a_colon():
    (e,) = _one('DTSTART;VALUE=DATE:20261214\r\nDTEND;VALUE=DATE:20261217\r\n'
                'SUMMARY;ALTREP="cid:part1.0001@example.invalid":Quoted')
    assert e["title"] == "Quoted"


def test_not_a_calendar():
    with pytest.raises(C.FetchError):
        E.parse_text(b"<html><body>Not found</body></html>\n", TODAY)
    lo, hi = E.window(TODAY)
    p = E.Parser(lo, hi)
    with pytest.raises(C.FetchError):
        p.feed(b"x" * (E.MAX_PHYS + 10))


def test_caps_kept_events_and_candidates():
    body = "".join("BEGIN:VEVENT\r\nDTSTART;VALUE=DATE:202612%02d\r\nDTEND;VALUE=DATE:202612%02d\r\n"
                   "UID:c%d@example.invalid\r\nSUMMARY:Event %03d\r\nEND:VEVENT\r\n" % (1 + i % 20, 3 + i % 20, i, i)
                   for i in range(300))
    evs, p = E.parse_text("BEGIN:VCALENDAR\r\n" + body + "END:VCALENDAR\r\n", TODAY)
    assert len(evs) == C.EVENTS_MAX
    assert p.stats()["dropped"] == 300 - E.MAX_CANDIDATES


def test_same_event_in_two_calendars_shows_once():
    evs = [{"id": "a", "title": "Trip", "start": "2026-12-03", "end": "2026-12-05", "cal": 0},
           {"id": "b", "title": "Trip", "start": "2026-12-03", "end": "2026-12-05", "cal": 1}]
    assert len(E.finish(evs)) == 1


# ---------------------------------------------------------------- recurrence


def test_recurring_fixture():
    evs, p = E.parse_text(_ics("recurring"), TODAY)
    got = {}
    for e in evs:
        got.setdefault(e["title"], []).append((e["start"], e["end"]))
    assert got["Yearly cabin trip"] == [("2026-12-30", "2027-01-01")]
    assert got["Every other week course"] == [("2026-12-01", "2026-12-02"), ("2026-12-15", "2026-12-16"),
                                              ("2026-12-29", "2026-12-30"), ("2027-01-12", "2027-01-13"),
                                              ("2027-01-26", "2027-01-27")]
    assert got["Weekend shifts"] == [("2026-12-04", "2026-12-05"), ("2026-12-18", "2026-12-19")]  # EXDATE 11th
    assert "Leap day festival" not in got  # 2028 next
    assert got["Monthly market"] == [("2026-12-15", "2026-12-16"), ("2027-01-15", "2027-01-16")]
    # weekly COUNT=4 from Dec 7: the 14th moved to the 16th..18th, the 21st cancelled
    assert got["Moved block"] == [("2026-12-07", "2026-12-08"), ("2026-12-28", "2026-12-29")]
    assert got["Moved block (moved)"] == [("2026-12-16", "2026-12-18")]
    assert "Second Tuesday thing" not in got and p.stats()["rrule_skipped"] == 1
    assert got["Mon and Wed pairs"] == [("2026-12-02", "2026-12-03"), ("2026-12-07", "2026-12-08"),
                                        ("2026-12-09", "2026-12-10"), ("2026-12-14", "2026-12-15"),
                                        ("2026-12-16", "2026-12-17")]
    assert len(got["Daily long thing"]) == 6


def _d(s):
    return E.parse_ymd(s)


@pytest.mark.parametrize("rule", [
    "FREQ=YEARLY", "FREQ=YEARLY;INTERVAL=3", "FREQ=YEARLY;COUNT=4", "FREQ=YEARLY;UNTIL=20290101",
    "FREQ=MONTHLY", "FREQ=MONTHLY;INTERVAL=5", "FREQ=MONTHLY;COUNT=40",
    "FREQ=WEEKLY", "FREQ=WEEKLY;INTERVAL=3", "FREQ=WEEKLY;COUNT=300", "FREQ=WEEKLY;BYDAY=MO,TH",
    "FREQ=WEEKLY;BYDAY=SA,SU;INTERVAL=2;COUNT=200", "FREQ=DAILY;INTERVAL=9", "FREQ=DAILY;COUNT=5000",
    "FREQ=DAILY;INTERVAL=13;UNTIL=20270115T000000Z",
])
@pytest.mark.parametrize("start", ["20200131", "20200229", "20240710", "20261130"])
def test_occurrences_match_dateutil(rule, start):
    """The expansion agrees with python-dateutil's rrule over the window."""
    du = pytest.importorskip("dateutil.rrule")
    from datetime import date

    s0 = _d(start)
    if "BYDAY" in rule and "COUNT" in rule:  # dateutil wants WKST=MO to match ours
        rule += ";WKST=MO"
    try:
        r = E.parse_rrule(rule, s0)
    except E.Unsupported:
        pytest.skip("unsupported")
    length = 3
    lo, hi = E.window((2026, 12, 14))
    got = E.occurrences(r, s0, length, lo, hi)
    y, m, d = E.civil_from_days(s0)
    want = []
    rr = du.rrulestr("RRULE:" + rule.replace("T000000Z", ""), dtstart=__import__("datetime").datetime(y, m, d))
    for dt in rr:
        n = E.days_from_civil(dt.year, dt.month, dt.day)
        if n > hi:
            break
        if n + length - 1 >= lo:
            want.append(n)
    assert got == want


def test_unsupported_rules():
    s0 = _d("20261201")
    for rule in ("FREQ=MONTHLY;BYDAY=2TU", "FREQ=YEARLY;BYMONTH=3", "FREQ=WEEKLY;BYSETPOS=1",
                 "FREQ=HOURLY", "FREQ=YEARLY;BYWEEKNO=20", "INTERVAL=2"):
        with pytest.raises(E.Unsupported):
            E.parse_rrule(rule, s0)
    assert E.parse_rrule("FREQ=YEARLY;BYMONTH=12;BYMONTHDAY=1", s0)["freq"] == "YEARLY"


def test_huge_daily_series_is_quick():
    r = E.parse_rrule("FREQ=DAILY", _d("19000101"))
    lo, hi = E.window(TODAY)
    out = E.occurrences(r, _d("19000101"), 2, lo, hi)
    assert len(out) == 63 and E.iso(out[0]) == "2026-11-30"  # 2-day spans touching Dec 1 .. Jan 31


# ---------------------------------------------------------------- the grid's view and demo mode


def test_for_month_clips_to_the_month():
    evs, _ = E.parse_text(_ics("basic"), TODAY)
    fm = E.for_month(evs, 2026, 12)
    assert fm[0] == (1, 2, "Ski trip", True, False)
    assert fm[-2] == (24, 31, "Winter holiday break at the lake house with everyone", False, True)
    assert E.for_month(evs, 2027, 1)[0][:2] == (1, 3)


def test_demo_events_are_made_up_and_valid():
    evs = E.demo_events((2026, 12, 12))
    assert [e["title"] for e in evs] == ["Conference", "Family visit"]
    assert _spans(evs)[0] == ("2026-12-14", "2026-12-16", "Conference")
    for d in range(1, 32):
        doc = {"v": 1, "fetched_at": 0, "from": "2026-12-01", "to": "2027-01-31",
               "events": E.demo_events((2026, 12, d))}
        assert C.events_errors(doc) == []


# ---------------------------------------------------------------- the link (C-3 gcal)


def test_clean_link():
    assert E.clean_link(LINK) == LINK
    assert E.clean_link("  webcal://" + LINK[8:] + " ") == LINK
    assert E.clean_link('"' + LINK + '"') == LINK
    assert E.clean_link(LINK.replace("private-", "")) is None
    assert E.clean_link(LINK.replace("private-0123456789abcdef0123456789abcdef", "public")) is None
    assert E.clean_link("https://evil.example/calendar/ical/x/private-0123456789abcdef/basic.ics") is None
    assert E.clean_link(LINK + "x") is None and E.clean_link(None) is None


def test_save_links_and_secrets_contract(tmp_path, monkeypatch):
    from cal import config, log

    p = str(tmp_path / "secrets.json")
    monkeypatch.setattr(log, "path", str(tmp_path / "log.txt"))
    assert E.save_links([LINK, LINK], 1797000000, path=p) == 1
    sec = config.load_secrets(p)
    assert sec["gcal"] == {"urls": [LINK], "saved_at": 1797000000}
    assert E.connected(sec) and E.urls(sec) == [LINK]
    assert LINK in config.secret_values(sec)  # so log.py masks it
    with pytest.raises(ValueError):
        E.save_links(["https://example.com/x.ics"], path=p)
    E.save_links([], path=p)
    assert "gcal" not in config.load_secrets(p)
    assert C.gcal_errors({"urls": ["http://x"]}) and C.gcal_errors({"urls": [LINK] * 4})
    assert not C.gcal_connected({"urls": []}) and C.gcal_connected({"urls": [LINK], "saved_at": None})
    log.flush()
    assert LINK not in open(str(tmp_path / "log.txt")).read() if os.path.exists(str(tmp_path / "log.txt")) else True


# ---------------------------------------------------------------- update(): the wake's step


class Fake:
    """A fetcher: feeds fixture bytes, or raises."""

    def __init__(self, plan):
        self.plan = plan  # [bytes or Exception] per link, in order
        self.calls = []

    def __call__(self, url, parser, deadline, feed_wdt=None):
        self.calls.append(url)
        x = self.plan[len(self.calls) - 1]
        if isinstance(x, Exception):
            parser.feed(b"BEGIN:VCALENDAR\r\n")
            raise x
        for i in range(0, len(x), 1000):
            parser.feed(x[i:i + 1000])
            if feed_wdt:
                feed_wdt()
        return {"status": 200, "gzip": True, "bytes": parser.bytes}


@pytest.fixture
def files(tmp_path, monkeypatch):
    from cal import log

    monkeypatch.setattr(log, "path", str(tmp_path / "log.txt"))
    return tmp_path


def _sec(*links):
    return {"v": 1, "wifi": [], "ap_password": None, "ticktick": {}, "gcal": {"urls": list(links), "saved_at": None}}


def test_update_no_link(files):
    r = E.update(TODAY, 1797000000, sec=_sec(), path=str(files / "e.json"), fetcher=Fake([]))
    assert r["did"] == "none" and not os.path.exists(str(files / "e.json"))


def test_update_writes_c9(files):
    path = str(files / "e.json")
    fed = []
    r = E.update(TODAY, 1797000000, sec=_sec(LINK), path=path, fetcher=Fake([_ics("basic")]),
                 feed_wdt=lambda: fed.append(1))
    assert r["did"] == "ok" and r["n"] == 6 and fed
    doc = json.load(open(path))
    assert C.events_errors(doc) == [] and (doc["from"], doc["to"]) == ("2026-12-01", "2027-01-31")


def test_update_failure_keeps_the_last_good(files):
    path = str(files / "e.json")
    E.update(TODAY, 1797000000, sec=_sec(LINK), path=path, fetcher=Fake([_ics("basic")]))
    before = open(path).read()
    for exc in (C.FetchError("HTTP 404"), E.TooBig("bigger than 4096 KB"), OSError(-202)):
        r = E.update(TODAY, 1797003600, sec=_sec(LINK), path=path, fetcher=Fake([exc]))
        assert r["did"] in ("failed", "toobig") and open(path).read() == before
    assert E.update(TODAY, 1, sec=_sec(LINK), path=path, fetcher=Fake([E.TooBig("x")]))["did"] == "toobig"


def test_update_partial_keeps_the_failed_links_old_events(files):
    path = str(files / "e.json")
    link2 = LINK.replace("someone", "another")
    E.update(TODAY, 1797000000, sec=_sec(LINK, link2), path=path,
             fetcher=Fake([_ics("basic"), _ics("recurring")]))
    both = json.load(open(path))["events"]
    assert {e["cal"] for e in both} == {0, 1}
    one = (b"BEGIN:VCALENDAR\r\nBEGIN:VEVENT\r\nDTSTART;VALUE=DATE:20261222\r\nDTEND;VALUE=DATE:20261224\r\n"
           b"UID:n1@example.invalid\r\nSUMMARY:New one\r\nEND:VEVENT\r\nEND:VCALENDAR\r\n")
    r = E.update(TODAY, 1797003600, sec=_sec(LINK, link2), path=path,
                 fetcher=Fake([C.FetchError("HTTP 500"), one]))
    assert r["did"] == "partial"
    doc = json.load(open(path))
    assert [e for e in doc["events"] if e["cal"] == 0] == [e for e in both if e["cal"] == 0]  # last good
    assert [e["title"] for e in doc["events"] if e["cal"] == 1] == ["New one"]  # replaced


def test_update_never_raises_and_never_logs_the_link(files, monkeypatch):
    from cal import log

    class Boom(Exception):
        def __repr__(self):
            return "Boom(%s)" % LINK  # even an error that repeats the link

    path = str(files / "e.json")
    r = E.update(TODAY, 1797000000, sec=_sec(LINK), path=path, fetcher=Fake([Boom()]))
    assert r["did"] == "failed"
    log.flush()
    text = open(str(files / "log.txt")).read()
    assert "link failed" in text and LINK not in text and "private-" not in text


def test_load_events_ignores_a_corrupt_file(files):
    p = files / "e.json"
    p.write_text('{"v": 1, "events": [}')
    assert E.load_events(str(p)) is None
    p.write_text(json.dumps({"v": 1, "fetched_at": 0, "from": "2026-12-01", "to": "2027-01-31",
                             "events": [{"id": "x", "title": "One day", "start": "2026-12-03",
                                         "end": "2026-12-03", "cal": 0}]}))
    assert E.load_events(str(p)) is None


def test_filtered_url_and_the_fallback(files):
    lo, hi = E.window(TODAY)
    u = E.filtered(LINK, lo, hi)
    assert u == LINK + "?start-min=2026-11-29T00:00:00Z&start-max=2027-02-02T00:00:00Z"
    fake = Fake([C.FetchError("HTTP 400"), _ics("basic")])
    r = E.update(TODAY, 1797000000, sec=_sec(LINK), path=str(files / "e.json"), fetcher=fake)
    assert r["did"] == "ok" and fake.calls == [u, LINK]  # Google refused the range: the whole feed
    fake = Fake([_ics("basic")])
    E.update(TODAY, 1797000000, sec=_sec(LINK), path=str(files / "e.json"), fetcher=fake)
    assert fake.calls == [u]
    for err in ("HTTP 500", "HTTP 404"):  # a server error, a wrong or reset link: not retried
        fake = Fake([C.FetchError(err)])
        assert E.update(TODAY, 1, sec=_sec(LINK), path=str(files / "e.json"), fetcher=fake)["did"] == "failed"
        assert fake.calls == [u]


# ---------------------------------------------------------------- the contract


def test_fixtures_are_c9():
    d = os.path.join(os.path.dirname(__file__), "fixtures", "events")
    for n in sorted(os.listdir(d)):
        if n.endswith(".json"):
            assert C.events_errors(json.load(open(os.path.join(d, n)))) == [], n


def test_c9_rejects():
    good = {"v": 1, "fetched_at": 1, "from": "2026-12-01", "to": "2027-01-31",
            "events": [{"id": "a", "title": "T", "start": "2026-12-03", "end": "2026-12-04", "cal": 0}]}
    assert C.events_errors(good) == []
    for k, v in (("v", 2), ("fetched_at", -1), ("from", "2026-13-01"), ("events", {})):
        assert C.events_errors(dict(good, **{k: v}))
    bad_ev = [dict(good["events"][0], end="2026-12-03"), dict(good["events"][0], cal=5),
              dict(good["events"][0], title=""), dict(good["events"][0], extra=1)]
    for e in bad_ev:
        assert C.events_errors(dict(good, events=[e]))
    order = [dict(good["events"][0], start="2026-12-05", end="2026-12-06"), good["events"][0]]
    assert C.events_errors(dict(good, events=order))
    assert C.events_errors(dict(good, events=good["events"] * 41))


def test_no_tuple_startswith_in_g1_modules():
    """MicroPython's str.startswith takes no tuple (C1 was bitten)."""
    import re

    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for rel in ("cal/events.py", "cal/screens/bars.py"):
        src = open(os.path.join(here, rel)).read()
        assert not re.search(r"\.(starts|ends)with\(\(", src), rel


def test_fixtures_have_no_real_data():
    """Synthetic only: made-up UIDs on example.invalid, Etc/UTC, no Google ids."""
    for n in os.listdir(ICS):
        t = open(os.path.join(ICS, n), encoding="utf-8").read()
        assert "@google.com" not in t and "calendar.google.com" not in t
        assert "X-WR-TIMEZONE:Etc/UTC" in t
        for line in t.splitlines():
            if line.startswith("UID:"):
                assert line.endswith("@example.invalid"), line
