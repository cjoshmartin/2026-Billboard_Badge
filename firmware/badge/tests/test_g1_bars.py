"""G1 (D-55): the event bars across the month grid (cal/screens/bars.py).

Bars never touch a day number (its ink), a task square or "+", or the weather
box; at most 2 lanes (1 in a 6-row month); "+N" counts what's hidden; a bar
across today is set off in white; events=None draws exactly what it did."""

import json
import os
import random

import pytest

import r1_golden
from cal import events as E
from cal import screens
from cal.screens import bars as B
from cal.screens import fonts as F
from cal.screens import month as M
from cal.screens import ops as O

FX = os.path.join(os.path.dirname(__file__), "fixtures")
DEC12 = (2026, 12, 12)


def _fx(name):
    with open(os.path.join(FX, name + ".json")) as f:
        return json.load(f)


def _overlap(a, b):
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    return ax < bx + bw and bx < ax + aw and ay < by + bh and by < ay + ah


def _inside(a, b):
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    return bx <= ax and by <= ay and ax + aw <= bx + bw and ay + ah <= by + bh


def random_events(y, m, n, rnd):
    """n made-up multi-day events touching (y, m), some from last month or into the next."""
    a = E.days_from_civil(y, m, 1)
    out = []
    for i in range(n):
        s = a + rnd.randint(-6, 33)
        ln = rnd.choice((2, 2, 3, 3, 4, 5, 7, 9, 14, 40))
        out.append({"id": "r%d" % i, "title": rnd.choice(("Trip", "Conference in the hills", "Visit", "Camp",
                                                          "A very long event title that needs cutting")),
                    "start": E.iso(s), "end": E.iso(s + ln - 1), "cal": 0})
    return E.finish(out)


def _grid_and_bars(y, m, today, evs, week_start=0):
    grid = M.grid_ops(y, m, today, [], week_start)
    return grid, B.ops(y, m, today, E.for_month(evs, y, m), week_start)


def _number_inks(grid):
    return [B.ink_box(op) for op in grid if op[0] == "text" and op[4] == F.DAY]


MONTHS = [(y, m) for y in range(2026, 2032) for m in range(1, 13)]


@pytest.mark.parametrize("y,m", MONTHS)
def test_bars_stay_in_their_band_every_month(y, m):
    rnd = random.Random(y * 100 + m)
    today = (y, m, rnd.randint(1, 28))
    evs = random_events(y, m, 25, rnd)
    sq = M.grid_ops(y, m, today, [{"due": "%04d-%02d-%02d" % (y, m, d), "priority": 0}
                                  for d in range(1, 29) for _ in range(5)], 0)
    marks = [op[1:5] for op in sq if op[0] == "box" and (op[3], op[4]) in ((10, 10), (8, 2), (2, 8))]
    assert marks  # the task squares and "+" are there to check against
    grid, bops = _grid_and_bars(y, m, today, evs)
    nums = _number_inks(grid)
    rows = len(M.weeks(y, m))
    L = B.layout(y, m, E.for_month(evs, y, m))
    assert L["lanes"] == (1 if rows == 6 else 2)
    assert max((ln for _, ln in L["placed"] if ln is not None), default=0) < L["lanes"]
    for op in bops:
        box = B.ink_box(op) if op[0] == "text" else op[1:5]
        x, yy, w, h = box
        assert M.GX0 <= x and x + w <= M.GX0 + 7 * M.CW and M.GRID_TOP <= yy, op
        assert yy + h <= M.GRID_BOTTOM and not _overlap(box, M.WEATHER_BOX), op
        for n in nums:
            assert not _overlap(box, n), (op, n)
        if op[-1] == "event" or op[5] == O.WHITE:
            for mk in marks:
                assert not _overlap(box, mk), (op, mk)
        # nothing crosses a row line
        r = (yy - M.GRID_TOP) // L["ch"]
        assert yy + h <= M.GRID_TOP + (r + 1) * L["ch"], op


@pytest.mark.parametrize("y,m", MONTHS[:24])
def test_more_counts_hidden_pieces(y, m):
    rnd = random.Random(m)
    evs = random_events(y, m, 30, rnd)
    fm = E.for_month(evs, y, m)
    L = B.layout(y, m, fm)
    hidden = sum(1 for _, ln in L["placed"] if ln is None)
    assert sum(n for _, n in L["more"].values()) == hidden
    _, bops = _grid_and_bars(y, m, (y, m, 1), evs)
    texts = [op for op in bops if op[0] == "text" and op[3].startswith("+")]
    assert len(texts) == len(L["more"])
    # lanes never double-book a day
    seen = set()
    for p, ln in L["placed"]:
        if ln is None:
            continue
        for c in range(p[1], p[2] + 1):
            assert (p[0], ln, c) not in seen
            seen.add((p[0], ln, c))


def test_labels_sit_inside_their_bar():
    evs = _fx("events/events_dec2026")["events"]
    _, bops = _grid_and_bars(2026, 12, DEC12, evs)
    reds = [op[1:5] for op in bops if op[0] == "box" and op[5] == O.RED]
    for op in bops:
        if op[0] == "text" and op[-1] == "event":
            x, y, w, h = B.ink_box(op)
            cap = (x, y, w, F._m.LINE[F.key(B.LABEL)][2] - F._m.LINE[F.key(B.LABEL)][1])
            assert any(_inside(cap, r) for r in reds), op
            assert op[5] == O.WHITE


def test_wrap_and_labels_at_each_row_start():
    evs = [{"id": "a", "title": "Long trip", "start": "2026-12-04", "end": "2026-12-16", "cal": 0}]
    L = B.layout(2026, 12, E.for_month(evs, 2026, 12))
    assert [(p[0], p[1], p[2], p[4], p[5]) for p, _ in L["placed"]] == [
        (0, 4, 6, True, False), (1, 0, 6, False, False), (2, 0, 2, False, True)]
    _, bops = _grid_and_bars(2026, 12, DEC12, evs)
    assert [op[3] for op in bops if op[0] == "text"] == ["Long trip"] * 3
    bx = [op for op in bops if op[0] == "box" and op[5] == O.RED]
    assert bx[0][1] == M.GX0 + 4 * M.CW + B.INSET  # starts here (a Friday): inset
    assert bx[0][1] + bx[0][3] == M.GX0 + 7 * M.CW  # carries on: flush with the grid's edge
    assert bx[1][1] == M.GX0 and bx[2][1] + bx[2][3] == M.GX0 + 3 * M.CW - B.INSET


def test_from_last_month_and_into_next_are_flush():
    evs = [{"id": "a", "title": "Across", "start": "2026-11-29", "end": "2027-01-02", "cal": 0}]
    L = B.layout(2026, 12, E.for_month(evs, 2026, 12))
    first, last = L["placed"][0][0], L["placed"][-1][0]
    assert first[1] == 1 and not first[4]  # the 1st is a Tuesday; no inset start
    assert last[2] == 3 and not last[5]  # the 31st is a Thursday; no inset end


def test_bar_across_today_is_set_off_in_white():
    evs = [{"id": "a", "title": "Across today", "start": "2026-12-10", "end": "2026-12-13", "cal": 0},
           {"id": "b", "title": "Ends today", "start": "2026-12-11", "end": "2026-12-12", "cal": 0}]
    _, bops = _grid_and_bars(2026, 12, DEC12, evs)
    tx = M.GX0 + 5 * M.CW  # Saturday the 12th
    whites = [op for op in bops if op[0] == "box" and op[5] == O.WHITE]
    assert len(whites) == 5  # above and below each bar, and the gap after the one that ends today
    for w in whites:
        assert tx + 2 <= w[1] and w[1] + w[3] <= tx + M.CW - 2 and w[6] == "today"
    ends = [op for op in bops if op[0] == "box" and op[5] == O.RED][1]
    assert ends[1] + ends[3] == tx + M.CW - B.INSET_TODAY


def test_more_marker_beside_its_day_number():
    evs = _fx("events/events_dec2026")["events"]
    grid, bops = _grid_and_bars(2026, 12, DEC12, evs)
    (more,) = [op for op in bops if op[0] == "text" and op[3] == "+1"]
    num = [op for op in grid if op[0] == "text" and op[3] == "11"][0]
    assert more[1] == num[1] + F.text_width("11", F.DAY) + B.MORE_GAP
    others = [B.ink_box(op) for op in grid + bops if op[0] == "text" and op is not more]
    assert not any(_overlap(B.ink_box(more), o) for o in others)
    assert more[1] + F.text_width("+1", B.MORE) < num[1] + M.CW - 2  # inside its own cell


def test_no_events_changes_nothing():
    base = r1_golden.cases()[0][2]
    a = screens.calendar_ops(*base)
    assert screens.calendar_ops(*base, events=None) == a
    assert screens.calendar_ops(*base, events=[]) == a
    other_month = [{"id": "a", "title": "Later", "start": "2027-01-10", "end": "2027-01-12", "cal": 0}]
    assert screens.calendar_ops(*base, events=other_month) == a


def test_events_change_the_hash():
    base = r1_golden.cases()[0][2]
    evs = _fx("events/events_dec2026")["events"]
    h0 = O.render_hash(screens.calendar_ops(*base))
    h1 = O.render_hash(screens.calendar_ops(*base, events=evs))
    h2 = O.render_hash(screens.calendar_ops(*base, events=[dict(evs[1], title="Renamed")]))
    assert len({h0, h1, h2}) == 3


def test_six_row_band_fits_one_lane():
    assert B.band(M.cell_height(6)) == (B.BAND_TOP, 1, B.LANE_H)
    assert B.band(M.cell_height(5))[1] == 2 and B.band(M.cell_height(4))[1] == 2


def test_week_start_sunday_still_fits():
    evs = _fx("events/events_dec2026")["events"]
    grid, bops = _grid_and_bars(2026, 12, DEC12, evs, week_start=6)
    nums = _number_inks(grid)
    for op in bops:
        box = B.ink_box(op) if op[0] == "text" else op[1:5]
        assert not any(_overlap(box, n) for n in nums)


def test_titles_are_cleaned_and_cut():
    evs = [{"id": "a", "title": "Café \U0001F389 trip with a much longer name than fits", "start": "2026-12-14",
            "end": "2026-12-15", "cal": 0}]
    _, bops = _grid_and_bars(2026, 12, DEC12, evs)
    (t,) = [op for op in bops if op[0] == "text"]
    assert t[3].startswith("Cafe trip") and t[3].endswith("...")
    bar = [op for op in bops if op[0] == "box" and op[5] == O.RED][0]
    assert F.text_width(t[3], B.LABEL) <= bar[3] - 2 * B.PAD
