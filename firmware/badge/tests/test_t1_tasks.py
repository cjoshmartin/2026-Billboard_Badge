"""T1 cal/tasks.py: TickTick JSON -> C-1 (plan 4.3, D-25, D-26, D-46) against
T0's fixtures, and the date rules."""

import json
import os

import pytest

from cal import contracts as C
from cal import tasks, tz

FX = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", "ticktick")
TODAY = (2026, 12, 13, 12, 0, 6)  # T0's expected.json: 13 Dec 2026 ...
MATAMOROS = tz.posix_for("America/Matamoros")  # ... with America/Matamoros as the badge's zone
NEW_YORK = tz.posix_for("America/New_York")
PERTH = tz.posix_for("Australia/Perth")
ZONES = tasks.zone_rules(tz.posix_for, MATAMOROS)


def load(name):
    with open(os.path.join(FX, name + ".json")) as f:
        return json.load(f)


def projects():
    return load("project-data")["requests"][0]["response"]


def raw_of(name):
    out = []
    for r in load(name)["requests"]:
        resp = r["response"]
        if r["path"] == "/open/v1/project":
            continue
        if isinstance(resp, dict) and isinstance(resp.get("tasks"), list):
            out += resp["tasks"]
        elif isinstance(resp, list):
            out += resp
    return out


def convert(raw, today=TODAY, rule=MATAMOROS, projs=None):
    names, ranks = tasks.lists(projects() if projs is None else projs)
    return tasks.convert(raw, names, ranks, today, rule, tasks.zone_rules(tz.posix_for, rule))


EXPECTED = load("expected")
TITLES = {t["id"]: t["title"][:3] for t in EXPECTED["tasks"]}

# What T0 measured each call misses (findings, phase 3): the rest must match exactly
MISSES = {
    "project-data": [],
    "filter-all": [],
    "filter": ["S07"],  # with dates: undated tasks never come back
    "undone": ["S03", "S07"],  # 14-day windows: old overdue, undated
    "search": sorted(TITLES.values()),  # [] without keywords
    "search-all": sorted(TITLES.values()),
}


def test_fixture_tz_and_today_are_what_expected_json_assumes():
    for name in MISSES:
        doc = load(name)
        assert doc["tz"] == "America/Matamoros" and doc["today"] == "2026-12-13"


@pytest.mark.parametrize("name", ["project-data", "filter-all"])
def test_complete_fixtures_give_expected_json_exactly(name):
    out = convert(raw_of(name))
    assert out == EXPECTED["tasks"]
    assert tasks.make_doc(out, EXPECTED["fetched_at"]) == EXPECTED


@pytest.mark.parametrize("name", sorted(MISSES))
def test_every_fixture_gives_expected_json_for_what_it_returned(name):
    out = convert(raw_of(name))
    got = [t["id"] for t in out]
    assert sorted(TITLES[i] for i in TITLES if i not in got) == MISSES[name]
    assert out == [t for t in EXPECTED["tasks"] if t["id"] in got]  # same fields, same order


def test_subtask_goes_into_its_parent_after_checklist_items():
    s09 = [t for t in convert(raw_of("filter-all")) if t["title"].startswith("S09")][0]
    assert s09["items"] == ["open item", "S15 child task of 9"]  # "ticked item" (done) hidden
    assert not [t for t in convert(raw_of("filter-all")) if t["title"].startswith("S15")]


# ---------------------------------------------------------------- dates


def task(**kw):
    t = {"id": kw.pop("id", "t1"), "title": "T", "projectId": "p1", "status": 0, "kind": "TEXT",
         "priority": 0, "isAllDay": False, "timeZone": "America/Matamoros", "sortOrder": 0}
    t.update(kw)
    return t


@pytest.mark.parametrize("s,epoch", [
    ("2026-12-13T06:00:00.000+0000", 1797141600),
    ("2026-12-13T06:00:00+0000", 1797141600),
    ("2026-12-13T14:00:00+0800", 1797141600),
    ("2026-12-13T14:00:00.5+08:00", 1797141600),
    ("2026-12-13T00:00:00-0600", 1797141600),
    ("2026-12-13T06:00:00Z", 1797141600),
    (None, None),
    ("", None),
])
def test_parse_tt(s, epoch):
    assert tasks.parse_tt(s) == epoch


@pytest.mark.parametrize("s", ["2026-12-13", "2026-13-01T00:00:00+0000", "2026-02-30T00:00:00+0000",
                               "2026-12-13T06:00:00+00", "garbage", 12])
def test_parse_tt_refuses(s):
    with pytest.raises(ValueError):
        tasks.parse_tt(s)


def test_all_day_tokyo_task_seen_from_new_york_keeps_its_date():
    # TickTick stores Tokyo's all-day 14 Dec as midnight Tokyo = 13 Dec 15:00 UTC (T0, task S10)
    t = task(dueDate="2026-12-13T15:00:00.000+0000", isAllDay=True, timeZone="Asia/Tokyo")
    assert tasks.local_due(t, NEW_YORK, tasks.zone_rules(tz.posix_for, NEW_YORK)) == ("2026-12-14", None)
    assert tasks.local_due(t, NEW_YORK) == ("2026-12-13", None)  # the badge's zone would be wrong


def test_all_day_tasks_in_two_zones_on_a_badge_in_one_of_them():
    # a profile in America/Matamoros, the badge in Australia/Perth, tasks in both zones
    zr = tasks.zone_rules(tz.posix_for, PERTH)
    prof = task(dueDate="2026-12-20T06:00:00.000+0000", isAllDay=True, timeZone="America/Matamoros")
    here = task(dueDate="2026-12-19T16:00:00.000+0000", isAllDay=True, timeZone="Australia/Perth")
    assert tasks.local_due(prof, PERTH, zr) == ("2026-12-20", None)
    assert tasks.local_due(here, PERTH, zr) == ("2026-12-20", None)


def test_timed_task_uses_the_badge_zone():
    t = task(dueDate="2026-12-14T00:00:00.000+0000", timeZone="Asia/Tokyo")  # 9:00 Tokyo (S14)
    assert tasks.local_due(t, MATAMOROS, ZONES) == ("2026-12-13", "18:00")
    assert tasks.local_due(t, PERTH, ZONES) == ("2026-12-14", "08:00")


def test_timed_last_day_of_month_2330_shows_and_0030_on_the_1st_does_not():
    last = task(id="a", dueDate="2027-01-01T04:30:00.000+0000", timeZone="America/New_York")  # 31 Dec 23:30 EST
    first = task(id="b", dueDate="2027-01-01T05:30:00.000+0000", timeZone="America/New_York")  # 1 Jan 00:30 EST
    out = convert([last, first], rule=NEW_YORK)
    assert [(t["id"], t["due"], t["time"]) for t in out] == [("a", "2026-12-31", "23:30")]


def test_all_day_last_day_of_month_shows_and_the_1st_does_not():
    a = task(id="a", dueDate="2026-12-31T06:00:00.000+0000", isAllDay=True)
    b = task(id="b", dueDate="2027-01-01T06:00:00.000+0000", isAllDay=True)
    assert [t["id"] for t in convert([a, b])] == ["a"]


def test_february_in_a_leap_year():
    a = task(id="a", dueDate="2028-02-29T06:00:00.000+0000", isAllDay=True)
    b = task(id="b", dueDate="2028-03-01T06:00:00.000+0000", isAllDay=True)
    assert [t["id"] for t in convert([a, b], today=(2028, 2, 10))] == ["a"]


def test_start_date_is_used_when_there_is_no_due_date():
    t = task(startDate="2026-12-20T06:00:00.000+0000", isAllDay=True)
    assert tasks.local_due(t, MATAMOROS, ZONES) == ("2026-12-20", None)


def test_unknown_zone_falls_back_to_the_badge_zone():
    t = task(dueDate="2026-12-20T06:00:00.000+0000", isAllDay=True, timeZone="Mars/Olympus_Mons")
    assert tasks.local_due(t, MATAMOROS, ZONES) == ("2026-12-20", None)


# ---------------------------------------------------------------- what shows


def test_rules_open_notes_overdue_undated():
    raw = [
        task(id="open", dueDate="2026-12-20T06:00:00+0000", isAllDay=True),
        task(id="done", status=2, dueDate="2026-12-20T06:00:00+0000", isAllDay=True),
        task(id="abandoned", status=-1, dueDate="2026-12-20T06:00:00+0000", isAllDay=True),
        task(id="note", kind="NOTE", dueDate="2026-12-20T06:00:00+0000", isAllDay=True),
        task(id="old", dueDate="2025-03-01T06:00:00+0000", isAllDay=True),  # overdue from any month (D-4)
        task(id="undated"),  # ANYTIME (D-26)
        task(id="next", dueDate="2027-01-02T06:00:00+0000", isAllDay=True),
    ]
    out = convert(raw)
    assert [t["id"] for t in out] == ["old", "open", "undated"]
    assert out[2]["due"] is None and out[2]["time"] is None


def test_order_priority_time_and_list():
    projs = [{"id": "pA", "name": "A"}, {"id": "pB", "name": "B"}]
    d = "2026-12-15T06:00:00+0000"
    raw = [
        task(id="inbox", projectId="inbox123", dueDate=d, isAllDay=True),
        task(id="b", projectId="pB", dueDate=d, isAllDay=True),
        task(id="a", projectId="pA", dueDate=d, isAllDay=True),
        task(id="hi", projectId="pB", dueDate=d, isAllDay=True, priority=5),
        task(id="timed", projectId="pB", dueDate="2026-12-15T20:00:00+0000"),
        task(id="mid", projectId="pB", dueDate=d, isAllDay=True, priority=3),
    ]
    out = convert(raw, projs=projs)
    assert [t["id"] for t in out] == ["hi", "mid", "timed", "a", "b", "inbox"]
    assert [t["list"] for t in out][-3:] == ["A", "B", "Inbox"]


def test_nested_subtasks_go_one_level_under_the_top_shown_parent():
    raw = [
        task(id="p", title="Parent", dueDate="2026-12-15T06:00:00+0000", isAllDay=True,
             items=[{"title": "check", "status": 0}, {"title": "ticked", "status": 1}]),
        task(id="c1", title="Child", parentId="p", sortOrder=2),
        task(id="g1", title="Grandchild", parentId="c1", sortOrder=1),
        task(id="c2", title="Late child", parentId="p", sortOrder=3, dueDate="2027-02-01T06:00:00+0000", isAllDay=True),
    ]
    out = convert(raw)
    assert [t["id"] for t in out] == ["p"]
    assert out[0]["items"] == ["check", "Grandchild", "Child", "Late child"]


def test_subtask_of_a_hidden_parent_is_an_ordinary_task():
    raw = [
        task(id="p", title="Next month", dueDate="2027-01-15T06:00:00+0000", isAllDay=True),
        task(id="c", title="Child now", parentId="p", dueDate="2026-12-15T06:00:00+0000", isAllDay=True),
        task(id="c2", title="Child undated", parentId="p"),
        task(id="orphan", title="Parent done (not returned)", parentId="gone"),
    ]
    out = convert(raw)
    assert [t["id"] for t in out] == ["c", "c2", "orphan"]


def test_a_parent_cycle_cannot_hang():
    raw = [task(id="x", parentId="y"), task(id="y", parentId="x")]
    assert len(convert(raw)) == 2


def test_odd_values_are_made_safe():
    raw = [
        task(id="p", title="  ", priority=4, dueDate="2026-12-15T06:00:00+0000", isAllDay=True,
             items=[{"title": "", "status": 0}, {"title": " ok ", "status": 0}]),
        task(id="bad", dueDate="tomorrow"),  # skipped, the rest still show
        {"title": "no id"},
        "junk",
    ]
    names, ranks = tasks.lists(projects())
    out, counts = tasks.convert_counts(raw, names, ranks, TODAY, MATAMOROS, ZONES)
    assert out == [{"id": "p", "title": tasks.UNTITLED, "due": "2026-12-15", "time": None, "priority": 0,
                    "list": "", "items": ["ok"]}]
    assert counts["skipped"] == 3
    tasks.make_doc(out, 1797155465)  # valid C-1


def test_cap_200_keeps_the_first_in_order():
    raw = [task(id="u%03d" % i) for i in range(150)]
    raw += [task(id="d%03d" % i, dueDate="2026-12-%02dT06:00:00+0000" % (1 + i % 28), isAllDay=True)
            for i in range(100)]
    names, ranks = tasks.lists(projects())
    out, counts = tasks.convert_counts(raw, names, ranks, TODAY, MATAMOROS, ZONES)
    assert len(out) == C.TASKS_MAX and counts["cut"] == 50
    assert sum(1 for t in out if t["due"]) == 100  # dated first, ANYTIME cut
    tasks.make_doc(out, 1797155465)


def test_write_is_atomic(tmp_path):
    p = str(tmp_path / "tasks.json")
    doc = tasks.make_doc(convert(raw_of("project-data")), 1797155465)
    tasks.write(doc, p)
    with open(p) as f:
        assert json.load(f) == EXPECTED
    assert not os.path.exists(p + ".tmp")


def test_no_cpython_only_imports():
    src = open(tasks.__file__).read() + open(os.path.join(os.path.dirname(tasks.__file__), "ticktick.py")).read()
    for bad in ("import datetime", "from datetime", "zoneinfo", "import typing", "dataclass", "urllib", "requests"):
        assert bad not in src
