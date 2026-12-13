"""C-1 to C-7 (cal/contracts.py) against P0's fixtures."""

import copy
import glob
import os

import pytest

from cal import contracts as C

FIXTURES = os.path.join(os.path.dirname(__file__), "fixtures")
TASK_FIXTURES = sorted(os.path.basename(p)[:-5] for p in glob.glob(os.path.join(FIXTURES, "tasks_*.json")))


def test_all_task_fixtures_present():
    for name in ("tasks_dec2026", "tasks_empty", "tasks_overflow", "tasks_long_titles",
                 "tasks_month_6_rows", "tasks_light_month"):
        assert name in TASK_FIXTURES


@pytest.mark.parametrize("name", TASK_FIXTURES)
def test_task_fixture_is_valid_c1(fixture, name):
    doc = fixture(name)
    assert C.tasks_errors(doc) == []
    assert C.validate_tasks(doc) is doc


def test_fixture_sizes(fixture):
    assert len(fixture("tasks_dec2026")["tasks"]) == 15
    assert fixture("tasks_empty")["tasks"] == []
    assert len(fixture("tasks_overflow")["tasks"]) == 60
    light = fixture("tasks_light_month")["tasks"]
    assert sum(1 for t in light if t["due"] is None) == 3


def test_dec2026_matches_the_mockup(fixture):
    tasks = fixture("tasks_dec2026")["tasks"]
    by_title = {t["title"]: t for t in tasks}
    assert by_title["Renew car registration"]["due"] == "2026-11-28"
    assert by_title["Renew car registration"]["priority"] == 5
    assert by_title["Pick up dry cleaning"]["time"] == "15:30"
    assert by_title["Ship calendar PR"]["items"] == ["Write the tests", "Update the README"]
    assert tasks[0]["title"] == "Renew car registration"  # overdue, oldest first


def test_month_6_rows_really_needs_six_rows(fixture):
    doc = fixture("tasks_month_6_rows")
    from cal.source_demo import days_from_civil

    # 1 Aug 2027: weekday with Monday = 0
    first_wd = (days_from_civil(2027, 8, 1) + 3) % 7  # 1970-01-01 was a Thursday (3)
    rows = (first_wd + C.days_in_month(2027, 8) + 6) // 7
    assert first_wd == 6 and rows == 6
    assert all(t["due"] is None or t["due"] <= "2027-08-31" for t in doc["tasks"])


def test_config_default_fixture(fixture):
    cfg = fixture("config_default")
    assert cfg == C.CONFIG_DEFAULTS
    assert C.config_errors(cfg) == []


def test_secrets_and_status_fixtures(fixture):
    assert C.secrets_errors(fixture("secrets_example")) == []
    assert C.status_errors(fixture("status_example")) == []
    assert C.status_errors(fixture("status_offline")) == []


def _good(fixture):
    return copy.deepcopy(fixture("tasks_dec2026"))


@pytest.mark.parametrize("mutate, needle", [
    (lambda d: d.update(v=2), "v must be"),
    (lambda d: d.update(fetched_at="noon"), "fetched_at"),
    (lambda d: d["tasks"][0].update(due="2026-02-30"), "due"),
    (lambda d: d["tasks"][0].update(due="12/12/2026"), "due"),
    (lambda d: d["tasks"][0].update(time="3:30 PM"), "time"),
    (lambda d: d["tasks"][0].update(priority=2), "priority"),
    (lambda d: d["tasks"][0].update(priority=True), "priority"),
    (lambda d: d["tasks"][0].update(title=""), "title"),
    (lambda d: d["tasks"][0].update(items=[""]), "items"),
    (lambda d: d["tasks"][0].update(color="red"), "unknown field"),
    (lambda d: d["tasks"][0].pop("list"), "missing"),
    (lambda d: d["tasks"][1].update(id=d["tasks"][0]["id"]), "duplicate id"),
    (lambda d: d["tasks"].reverse(), "out of order"),
    (lambda d: d["tasks"].extend(copy.deepcopy(d["tasks"][-1:]) * 200), "at most 200"),
])
def test_bad_tasks_docs_are_refused(fixture, mutate, needle):
    doc = _good(fixture)
    mutate(doc)
    errs = C.tasks_errors(doc)
    assert any(needle in e for e in errs), errs
    with pytest.raises(C.ContractError):
        C.validate_tasks(doc)


def test_time_needs_a_due_date(fixture):
    doc = _good(fixture)
    doc["tasks"][-1].update(due=None, time="10:00")
    assert any("time without a due date" in e for e in C.tasks_errors(doc))


def test_sort_order_plan_4_3():
    def t(title, due, time=None, prio=0):
        return {"id": title, "title": title, "due": due, "time": time, "priority": prio,
                "list": "Inbox", "items": []}

    shuffled = [
        t("undated", None),
        t("later", "2026-12-20"),
        t("today p0 all-day", "2026-12-12"),
        t("today p0 at 9", "2026-12-12", "09:00"),
        t("today p0 at 8", "2026-12-12", "08:00"),
        t("today p5", "2026-12-12", None, 5),
        t("today p3", "2026-12-12", "23:00", 3),
        t("overdue newer", "2026-12-01"),
        t("overdue oldest", "2026-10-01"),
    ]
    assert [x["title"] for x in C.sort_tasks(shuffled)] == [
        "overdue oldest", "overdue newer", "today p5", "today p3", "today p0 at 8",
        "today p0 at 9", "today p0 all-day", "later", "undated"]


def test_sort_is_stable_for_ties():
    a = {"id": "a", "title": "a", "due": "2026-12-12", "time": None, "priority": 0, "list": "", "items": []}
    b = dict(a, id="b", title="b")
    assert [x["id"] for x in C.sort_tasks([b, a])] == ["b", "a"]


@pytest.mark.parametrize("s, ok", [
    ("2026-12-12", True), ("2024-02-29", True), ("2026-02-29", False), ("2026-13-01", False),
    ("2026-1-01", False), ("1969-12-31", False), ("abcd-ef-gh", False), (None, False), (20261212, False),
])
def test_parse_date(s, ok):
    assert (C.parse_date(s) is not None) == ok


@pytest.mark.parametrize("s, mins", [("00:00", 0), ("23:59", 1439), ("12:30", 750), ("24:00", None),
                                     ("9:00", None), ("09:60", None), ("", None)])
def test_parse_hhmm(s, mins):
    assert C.parse_hhmm(s) == mins


@pytest.mark.parametrize("key, value, needle", [
    ("wake_times", ["07:00", "00:05"], "wake_times"),
    ("wake_times", [], "wake_times"),
    ("week_start", 7, "week_start"),
    ("clock_24h", 0, "clock_24h"),
    ("low_battery_pct", 101, "low_battery_pct"),
    ("task_source", "google", "task_source"),
    ("tz_name", "", "tz_name"),
])
def test_bad_config_refused(key, value, needle):
    cfg = dict(C.CONFIG_DEFAULTS)
    cfg[key] = value
    assert any(needle in e for e in C.config_errors(cfg))


def test_secrets_validation_never_echoes_values():
    sec = {"v": 1, "wifi": [{"ssid": "", "psk": "hunter2-secret"}], "ap_password": "1234", "ticktick": {}}
    errs = C.secrets_errors(sec)
    assert len(errs) == 2
    assert not any("hunter2" in e or "1234" in e for e in errs)


def test_status_validation():
    st = {"offline_since": None, "battery_pct": 50, "updated_at": 1, "next_wake": "18:00", "changed_at": None}
    assert C.status_errors(st) == []
    assert C.status_errors(dict(st, next_wake="6 PM"))
    assert C.status_errors(dict(st, battery_pct=150))
    assert C.status_errors({k: v for k, v in st.items() if k != "updated_at"})


@pytest.mark.parametrize("rc, wr, name", [
    (4, 4, "timer"), (4, 2, "button"), (4, 3, "button"), (4, 0, "reset"),
    (1, 0, "power_on"), (2, 0, "reset"), (5, 0, "reset"), (3, 0, "reset"),
])
def test_wake_name(rc, wr, name):
    assert C.wake_name(rc, wr) == name
    assert name in C.WAKE_REASONS


def test_c5_c6_c7_names():
    assert C.WIFI_REASONS[0] == "ok"
    for r in ("wrong_password", "not_found", "timeout", "no_ip", "no_saved_network"):
        assert r in C.WIFI_REASONS
    assert C.PORTAL_RESULTS == ("joined", "timeout")
    assert C.RTC_KEYS == ("failed_wakes", "render_hash", "low_batt_shown")
    assert issubclass(C.AuthError, Exception) and issubclass(C.FetchError, Exception)
    assert C.STATUS_KEYS == ("offline_since", "battery_pct", "updated_at", "next_wake", "changed_at")
