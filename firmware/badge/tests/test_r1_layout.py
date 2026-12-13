"""R1: the to-do list's layout (cal/screens/layout.py) and fonts (cal/screens/fonts.py)."""

import pytest

from cal.screens import fonts as F
from cal.screens import layout as L

DEC12 = (2026, 12, 12)


def task(title, due, time=None, priority=0, items=(), tid=None):
    return {"id": tid or title, "title": title, "due": due, "time": time, "priority": priority,
            "list": "Inbox", "items": list(items)}


def kinds(rows):
    return [r[0] for r in rows]


def row_bottom(row):
    k, y = row[0], row[1]
    h = {"group": L.GROUP_H, "task": L.ROW_H, "item": L.ITEM_H, "more": L.MORE_H, "empty": L.ROW_H}[k]
    if k in ("task", "item") and row[-1]:  # R4: a second line
        h += L.WRAP_H
    return y + h


def check_invariants(rows, tasks, bottom=L.BOTTOM):
    """No orphan header, items never split from their task, nothing past the bottom,
    and `+ N more` counts exactly the tasks not shown."""
    for i, r in enumerate(rows):
        if r[0] == "group":
            assert i + 1 < len(rows) and rows[i + 1][0] == "task", "orphan header %r" % (r,)
        assert row_bottom(r) <= bottom, "row past the bottom edge: %r" % (r,)
    shown = [r for r in rows if r[0] == "task"]
    order = _shown_tasks(tasks)  # tasks in display order: the k-th task row is order[k]
    i = k = 0
    while i < len(rows):
        if rows[i][0] == "task":
            j = i + 1
            while j < len(rows) and rows[j][0] == "item":
                j += 1
            t = order[k]
            assert j - i - 1 == len(L.item_rows(t)), "items split from %r" % (t["title"],)
            k += 1
            i = j
        else:
            assert rows[i][0] != "item", "an item row without its task"
            i += 1
    more = [r for r in rows if r[0] == "more"]
    if len(shown) < len(tasks):
        assert len(more) == 1 and rows[-1][0] == "more"
        assert more[0][2] == len(tasks) - len(shown)
    else:
        assert not more


def _shown_tasks(tasks):
    out = []
    for kind, label, ts in L.groups(DEC12, tasks):
        out += ts
    return out


def test_empty_list():
    rows, shown = L.fit(DEC12, [])
    assert rows == [("empty", L.TOP)] and shown == 0


def test_one_task():
    rows, shown = L.fit(DEC12, [task("Call Mom", "2026-12-12")])
    assert kinds(rows) == ["group", "task"] and shown == 1
    assert rows[0][2] == "TODAY " + F.DOT + " SAT DEC 12"


def test_main_fixture_matches_screen_01(fixture):
    tasks = fixture("tasks_dec2026")["tasks"]
    rows, shown = L.fit(DEC12, tasks)
    check_invariants(rows, tasks)
    assert shown == 9 and rows[-1] == ("more", 528, 6)  # "+ 6 more in TickTick", as in the mockup
    labels = [r[2] for r in rows if r[0] == "group"]
    assert labels == ["OVERDUE", "TODAY " + F.DOT + " SAT DEC 12", "SUN DEC 13", "MON DEC 14"]
    assert "ANYTIME" not in labels


def test_overflow_shows_plus_n_more(fixture):
    tasks = fixture("tasks_overflow")["tasks"]
    assert len(tasks) == 60
    rows, shown = L.fit(DEC12, tasks)
    check_invariants(rows, tasks)
    assert rows[-1][0] == "more" and rows[-1][2] == 60 - shown
    assert shown == 10 and rows[-1][2] == 50
    assert "ANYTIME" not in [r[2] for r in rows if r[0] == "group"]  # matches screen-01: no room


def test_light_month_shows_anytime(fixture):
    tasks = fixture("tasks_light_month")["tasks"]
    rows, shown = L.fit(DEC12, tasks)
    check_invariants(rows, tasks)
    labels = [r[2] for r in rows if r[0] == "group"]
    assert labels[-1] == "ANYTIME" and shown == 8  # matches screen-07
    assert [r[2] for r in rows if r[0] == "item"] == ["Write the tests", "Update the README"]


def test_long_titles_are_cut_with_dots(fixture):
    tasks = fixture("tasks_long_titles")["tasks"]
    rows, _ = L.fit(DEC12, tasks)
    check_invariants(rows, tasks)
    titles = [r for r in rows if r[0] == "task"]
    cut = [r for r in titles if r[2].endswith(F.ELLIPSIS)]
    assert len(cut) >= 4
    for r in titles:
        _, _, title, meta, bang, overdue, mw = r[:7]  # R4 added line2
        room = L.X1 - L.TEXT_X - mw - (L.BANG_W if bang else 0)
        assert F.text_width(title, F.TASK) <= room
    for r in rows:
        if r[0] == "item":
            assert F.text_width(r[2], F.ITEM) <= L.X1 - L.ITEM_TEXT_X
    # accents, the em dash and the emoji, drawn in ASCII
    assert any(r[2].startswith("Cafe with Zoe and Jose") for r in titles)


@pytest.mark.parametrize("top", range(L.TOP, 400, 2))
def test_items_never_split_at_the_bottom(top):
    tasks = [task("Task %d" % i, "2026-12-%02d" % (12 + i // 3), items=["Item a", "Item b", "Item c"][: i % 4],
                  tid="t%d" % i) for i in range(20)]
    rows, shown = L.fit(DEC12, tasks, top=top)
    check_invariants(rows, tasks)


def test_header_never_orphaned_and_more_line_fits():
    # one task per day: every header carries one block; try many start heights
    tasks = [task("Day task %d" % i, "2026-12-%02d" % (13 + i), tid="d%d" % i) for i in range(18)]
    for top in range(L.TOP, 300):
        rows, _ = L.fit(DEC12, tasks, top=top)
        check_invariants(rows, tasks)


def test_items_are_capped():
    t = task("Pack", "2026-12-12", items=["i%d" % i for i in range(10)])
    rows = L.item_rows(t)
    assert len(rows) == L.MAX_ITEMS and rows[-1] == "+ 5 more items"
    assert len(L.item_rows(task("x", None, items=["a"] * L.MAX_ITEMS))) == L.MAX_ITEMS


def test_items_not_counted_in_more():
    tasks = [task("T%d" % i, "2026-12-12", items=["a", "b", "c"], tid=str(i)) for i in range(30)]
    rows, shown = L.fit(DEC12, tasks)
    assert rows[-1] == ("more", rows[-1][1], 30 - shown)


def test_overdue_is_computed_from_today():
    # the same saved list, a day later (offline): yesterday's task moves to OVERDUE
    tasks = [task("A", "2026-12-12"), task("B", "2026-12-13")]
    g12 = [(k, [t["title"] for t in ts]) for k, _, ts in L.groups((2026, 12, 12), tasks)]
    g13 = [(k, [t["title"] for t in ts]) for k, _, ts in L.groups((2026, 12, 13), tasks)]
    assert g12 == [("today", ["A"]), ("day", ["B"])]
    assert g13 == [("overdue", ["A"]), ("today", ["B"])]


def test_group_order_and_meta():
    tasks = [task("Later", "2026-12-20"), task("Undated", None), task("Old", "2026-11-02", time="08:00"),
             task("Now timed", "2026-12-12", time="00:30"), task("Now", "2026-12-12", priority=5)]
    gs = L.groups(DEC12, tasks)
    assert [g[0] for g in gs] == ["overdue", "today", "day", "anytime"]
    assert [t["title"] for t in gs[1][2]] == ["Now", "Now timed"]  # priority 5 first
    assert gs[2][1] == "SUN DEC 20"
    assert L.meta_text(tasks[2], True) == "Nov 2"  # overdue: the date, not the time
    assert L.meta_text(tasks[3], False) == "12:30 AM"


def test_sort_is_stable_on_ties():
    tasks = [task("Undated %d" % i, None, tid=str(i)) for i in range(10)]
    assert [t["title"] for t in L.sort_stable(tasks)] == [t["title"] for t in tasks]


@pytest.mark.parametrize("mins,want", [(0, "12:00 AM"), (30, "12:30 AM"), (720, "12:00 PM"), (1080, "6:00 PM"),
                                       (555, "9:15 AM"), (1439, "11:59 PM")])
def test_12_hour_clock(mins, want):
    assert L.hhmm_12(mins) == want


def test_clean():
    assert F.clean("Café ☕ with Zoë and José 🎉 — bring the crème brûlée") == \
        "Cafe with Zoe and Jose - bring the creme brulee"
    assert F.clean("Order 1000 × 0603 10 kΩ resistors (±1 %) and the µF caps") == \
        "Order 1000 x 0603 10 kOhm resistors (+/-1 %) and the uF caps"
    assert F.clean("🎉🎉") == "?"
    assert F.clean("“Quotes” ‘and’ dashes – ok…") == '"Quotes" \'and\' dashes - ok...'
    assert F.clean("日本語 tasks") == "tasks"
    for ch in F.clean("Straße Œuvre Łódź naïve"):
        assert 32 <= ord(ch) < 127


def test_cut():
    s = "Supercalifragilisticexpialidociousantidisestablishmentarianism"
    c = F.cut(s, F.TASK, 120)
    assert c.endswith("...") and F.text_width(c, F.TASK) <= 120
    assert F.cut("Short", F.TASK, 300) == "Short"
    assert F.cut("Hello world", F.TASK, 0) == ""


def test_text_width_kerning():
    # 'T' + 'o' kerns tighter than the two advances (values measured from LVGL)
    assert F.text_width("To", (24, 0)) < F.text_width("T", (24, 0)) + F.text_width("o", (24, 0))
    assert F.text_width("", F.TITLE) == 0
    assert F.text_width("A", (32, 2)) == F.text_width("A", (32, 0)) + 2


def test_every_style_is_a_size_the_badge_has():
    """The flashed firmware only has BOARD_SIZES; anything else crashes on the badge.
    R3: or a runtime font (size, 0, face) with its file and a built-in fallback."""
    import sys
    sys.path.insert(0, __import__("os").path.dirname(__file__))
    import r1_golden
    from cal.screens import ops as O

    styles = {v for k, v in vars(F).items() if k.isupper() and isinstance(v, tuple) and len(v) in (2, 3)
              and isinstance(v[0], int) and isinstance(v[1], int)}
    for name, call, args in r1_golden.cases():
        styles |= {op[4] for op in r1_golden.ops_for(call, args) if op[0] == "text"}
    for style in styles:
        if len(style) == 3:
            assert (style[0], style[2]) in F.FILES and F.FALLBACK[style[0]] in F.BOARD_SIZES, style
        else:
            assert style[0] in F.BOARD_SIZES, style
