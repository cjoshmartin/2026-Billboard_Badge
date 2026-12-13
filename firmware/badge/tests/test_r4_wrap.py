"""R4 (D-48): long task titles and items wrap onto a second line, only into
spare height, so no task that showed with one-line titles is ever hidden."""

import glob
import json
import os
import random

import pytest

import r1_golden
from cal import screens
from cal.screens import fonts as F
from cal.screens import layout as L
from cal.screens import ops as O
from cal.screens import todo

DEC12 = (2026, 12, 12)
FIXTURES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures")


def task(title, due="2026-12-14", time=None, priority=0, items=(), tid=None):
    return {"id": tid or title, "title": title, "due": due, "time": time, "priority": priority,
            "list": "Inbox", "items": list(items)}


def height(row):
    k = row[0]
    h = {"group": L.GROUP_H, "task": L.ROW_H, "item": L.ITEM_H, "more": L.MORE_H, "empty": L.ROW_H}[k]
    if k in ("task", "item") and row[-1]:
        h += L.WRAP_H
    return h


def check(today, tasks, top=L.TOP, bottom=L.BOTTOM):
    """Every R4 rule for one list; returns the wrapped rows."""
    one, n1 = L.fit(today, tasks, top, bottom, wrap_titles=False)
    rows, n = L.fit(today, tasks, top, bottom)
    # the same tasks show, and "+ N more" is unchanged
    assert n == n1
    assert [r for r in rows if r[0] == "more"] == [] or [r[2] for r in rows if r[0] == "more"] == \
        [r[2] for r in one if r[0] == "more"]
    assert [r[0] for r in rows] == [r[0] for r in one]
    # rows stack without gaps or overlap, and nothing passes the bottom
    y = rows[0][1]
    for r in rows:
        assert r[1] == y, r
        y += height(r)
    assert y <= bottom
    # text fits its line; a wrapped row's two lines hold the whole text (or its
    # start, when line 2 ends in dots); once a cut row stays on one line, no
    # later row wraps (top first)
    full = []  # the full text of every task and item row, in order
    for kind, label, ts in L.groups(today, tasks):
        for t in ts:
            full.append(F.clean(t["title"]))
            full += L.item_rows(t)
    k = 0
    wrapped = cut_left = 0
    for r, o in zip(rows, one):
        if r[0] not in ("task", "item"):
            continue
        whole = full[k]
        k += 1
        line2 = r[-1]
        if r[0] == "task":
            style, room1, room2 = F.TASK, L.task_room(r[6], r[4]), L.X1 - L.TEXT_X
        else:
            style, room1 = F.ITEM, L.X1 - L.ITEM_TEXT_X
            room2 = room1
        assert F.text_width(r[2], style) <= room1, r
        if line2 is None:
            assert r[2] == o[2]  # as with one-line titles
            if o[2] != whole:
                cut_left += 1
            continue
        assert not cut_left, "wrapped below a cut row that didn't: %r" % (r,)
        wrapped += 1
        assert o[2] != whole  # only cut rows wrap
        assert not r[2].endswith(F.ELLIPSIS)  # line 1 is never cut
        assert F.text_width(line2, style) <= room2, r
        sep = " " if whole.startswith(r[2] + " ") else ""
        if line2.endswith(F.ELLIPSIS):
            assert whole.startswith(r[2] + sep + line2[:-len(F.ELLIPSIS)].rstrip()), (r, whole)
        else:
            assert r[2] + sep + line2 == whole, (r, whole)
    return rows, wrapped, cut_left


def _fixtures():
    out = []
    for p in sorted(glob.glob(os.path.join(FIXTURES, "tasks_*.json"))):
        name = os.path.basename(p)[:-5]
        today = (2027, 8, 14) if name == "tasks_month_6_rows" else DEC12
        out.append((name, today))
    return out


@pytest.mark.parametrize("name,today", _fixtures())
@pytest.mark.parametrize("top", [L.TOP, L.TOP + L.BANNER_H])  # with and without the OFFLINE bar
def test_every_fixture(fixture, name, today, top):
    check(today, fixture(name)["tasks"], top)


def test_frozen_fixtures_look_as_before(fixture):
    """The frozen fixtures have no spare height for their cut titles, or no cut
    titles: R1's and R3's screens are unchanged (their goldens didn't move)."""
    for name in ("tasks_dec2026", "tasks_overflow", "tasks_long_titles", "tasks_light_month"):
        rows, wrapped, _ = check(DEC12, fixture(name)["tasks"])
        assert wrapped == 0, name


def test_ticktick_real_shaped():
    with open(os.path.join(FIXTURES, "ticktick", "expected.json")) as f:
        tasks = json.load(f)["tasks"]
    rows, wrapped, cut_left = check((2026, 12, 13), tasks)
    w = [r for r in rows if r[0] == "task" and r[-1]]
    assert [(r[2], r[-1]) for r in w] == [("S14 other zone timed 9:00", "(Asia/Tokyo)")]
    assert rows[-1] == ("more", 558 + L.WRAP_H, 2)  # the same 2 as with one-line titles


def test_ticktick_converted_fixtures():
    """T1's raw API replies, through cal/tasks.py, laid out on their day."""
    import test_t1_tasks as T

    for name in ("filter", "filter-all", "project-data", "search", "search-all", "undone"):
        check((2026, 12, 13), T.convert(T.raw_of(name)))


def test_no_spaces_breaks_mid_word():
    long = "Supercalifragilisticexpialidociousantidisestablishmentarianism"
    rows, wrapped, _ = check(DEC12, [task(long, "2026-12-12", "08:15")])
    r = rows[1]
    title, line2 = r[2], r[-1]
    assert title + line2 == long  # nothing lost, no hyphen, no dots
    assert F.text_width(title, F.TASK) <= L.task_room(r[6], r[4])
    # far too long for two lines: the second is cut with dots
    rows, _, _ = check(DEC12, [task(long * 3, "2026-12-12")])
    r = rows[1]
    assert (long * 3).startswith(r[2] + r[-1][:-len(F.ELLIPSIS)]) and r[-1].endswith(F.ELLIPSIS)
    assert F.text_width(r[-1], F.TASK) <= L.X1 - L.TEXT_X


def test_wrap_function():
    room = 150
    assert L.wrap("Call Mom", F.TASK, room, 300) == ("Call Mom", None)
    a, b = L.wrap("Email the landlord about the heater and the tap", F.TASK, room, 300)
    assert F.text_width(a, F.TASK) <= room and " " not in b[:1] and not a.endswith(" ")
    assert (a + " " + b) == "Email the landlord about the heater and the tap"
    # a first word wider than line 1 breaks inside it, the rest goes on
    a, b = L.wrap("Xxxxxxxxxxxxxxxxxxxxxxxxxxxx yes", F.TASK, room, 300)
    assert F.text_width(a, F.TASK) <= room and a + b == "Xxxxxxxxxxxxxxxxxxxxxxxxxxxx yes"
    # never a third line: line 2 is cut
    a, b = L.wrap("word " * 60, F.TASK, room, 300)
    assert b.endswith(F.ELLIPSIS) and F.text_width(b, F.TASK) <= 300


def test_all_wrap_when_everything_fits():
    tasks = r1_golden.r4_wrap_tasks()
    rows, wrapped, cut_left = check(DEC12, tasks)
    assert wrapped == 6 and cut_left == 0  # 5 titles and the checklist item
    assert not any(r[0] == "more" for r in rows)


def test_top_ones_wrap_when_space_runs_out():
    tasks = r1_golden.r4_some_tasks()
    rows, wrapped, cut_left = check(DEC12, tasks)
    assert wrapped == 2 and cut_left == 4
    assert rows[-1] == ("more", 534 + 2 * L.WRAP_H, 4)


def test_main_screen_sample():
    dec = json.load(open(os.path.join(FIXTURES, "tasks_dec2026.json")))["tasks"]
    rows, wrapped, _ = check(DEC12, r1_golden.r4_main_tasks(dec))
    assert wrapped == 1 and rows[1][2:] == ("Renew car registration", "Nov 28", True, True, 72,
                                            "and book the emissions test")
    assert rows[-1] == ("more", 528 + L.WRAP_H, 6)  # "+ 6 more" as before


def test_subtask_items_wrap_in_their_width():
    t = task("Ship it", items=["A checklist item with more words than the item column holds",
                               "Short"])
    rows, wrapped, _ = check(DEC12, [t])
    item = rows[2]
    assert item[0] == "item" and item[-1] and F.text_width(item[2], F.ITEM) <= L.X1 - L.ITEM_TEXT_X
    assert item[2] + " " + item[-1] == t["items"][0]
    assert rows[3] == ("item", item[1] + L.ITEM_H + L.WRAP_H, "Short", False, None)


@pytest.mark.parametrize("seed", range(300))
def test_random_lists_never_lose_a_task(seed):
    rnd = random.Random(seed)
    words = ["call", "the", "bank", "about", "Supercalifragilisticexpialidocious", "renew", "registration",
             "a", "pick", "up", "groceries", "and", "dry", "cleaning", "WWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWW"]
    tasks = []
    for i in range(rnd.randint(0, 25)):
        title = " ".join(rnd.choice(words) for _ in range(rnd.randint(1, 14)))
        items = [" ".join(rnd.choice(words) for _ in range(rnd.randint(1, 10)))
                 for _ in range(rnd.choice([0, 0, 0, 1, 2, 8]))]
        due = rnd.choice([None, "2026-11-20", "2026-12-12", "2026-12-%02d" % rnd.randint(13, 31)])
        tasks.append(task(title, due, rnd.choice([None, "09:00", "23:59"]), rnd.choice([0, 1, 3, 5]),
                          items, tid="r%d" % i))
    check(DEC12, tasks, rnd.choice([L.TOP, L.TOP + L.BANNER_H, rnd.randint(L.TOP, 300)]))


def _texts(ops):
    return [op for op in ops if op[0] == "text"]


def _overlap(a, b):
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    return ax < bx + bw and bx < ax + aw and ay < by + bh and by < ay + ah


@pytest.mark.parametrize("name,call,args", [c for c in r1_golden.cases() if c[0].startswith("r4-")],
                         ids=[c[0] for c in r1_golden.cases() if c[0].startswith("r4-")])
def test_second_lines_stay_in_the_list(name, call, args):
    """No clipping, and nothing reaches the divider and calendar, the weather
    box or the footer; second lines keep the row's colour."""
    ops = r1_golden.ops_for(call, args)
    for offline in (False, True):
        if offline:
            ops = screens.calendar_ops(args[0], args[1], args[2], r1_golden._fx("status_offline"),
                                       footer="updated", weather=None)
        texts = _texts(ops)
        foot = [op for op in texts if op[2] >= todo.FOOT_Y - 2]
        body = [op for op in texts if op not in foot and op[1] < 384 and op[2] > 60]
        for op in body:
            x, y, w, h = O.bbox(op)
            assert x + w <= 384 - 2 and x + w <= L.X1 + 2, op  # left of the divider
            assert y + h <= todo.FOOT_Y - 10, op  # above the footer's rule
        for i in range(len(texts)):
            for j in range(i + 1, len(texts)):
                if "!" in (texts[i][3], texts[j][3]):
                    continue
                assert not _overlap(O.bbox(texts[i]), O.bbox(texts[j])), (texts[i], texts[j])


def test_wrap_keeps_overdue_red():
    ops = r1_golden.ops_for(*r1_golden.r4_cases(r1_golden._fx("status_example"),
                                                r1_golden._fx("tasks_dec2026")["tasks"])[0][1:])
    line2 = [op for op in ops if op[0] == "text" and op[3] == "and book the emissions test"]
    assert line2 and line2[0][5] == O.RED and line2[0][6] == "overdue"
    assert line2[0][1] == L.TEXT_X  # hangs under the title
