"""R1: the month grid (cal/screens/month.py)."""

import calendar as pycal
import datetime as dt

import pytest

from cal.screens import month as M
from cal.screens import ops as O


def task(due, priority=0, tid=None):
    return {"id": tid or str(due) + str(priority), "title": "t", "due": due, "time": None,
            "priority": priority, "list": "Inbox", "items": []}


def test_december_2026_five_rows_starts_tuesday():
    w = M.weeks(2026, 12)
    assert len(w) == 5
    assert w[0] == [0, 1, 2, 3, 4, 5, 6]  # Tuesday 1 December
    assert w[-1] == [28, 29, 30, 31, 0, 0, 0]
    assert M.weekday(2026, 12, 12) == 5  # Saturday


def test_six_row_month():
    w = M.weeks(2027, 8)  # 1 August 2027 is a Sunday
    assert len(w) == 6 and w[0] == [0, 0, 0, 0, 0, 0, 1] and w[-1][:2] == [30, 31]
    assert M.cell_height(6) == 77 and M.cell_height(5) == 92  # R3: room for the weather box


def test_february_2027():
    w = M.weeks(2027, 2)  # starts Monday, 28 days: only 4 rows
    assert w == [[1, 2, 3, 4, 5, 6, 7], [8, 9, 10, 11, 12, 13, 14], [15, 16, 17, 18, 19, 20, 21],
                 [22, 23, 24, 25, 26, 27, 28]]
    assert len(M.weeks(2028, 2)) == 5 and M.weeks(2028, 2)[-1][1] == 29  # leap year


@pytest.mark.parametrize("y,m", [(y, m) for y in (2026, 2027, 2028, 2100) for m in range(1, 13)])
def test_weeks_match_python_calendar(y, m):
    assert M.weeks(y, m) == pycal.Calendar(firstweekday=0).monthdayscalendar(y, m)


def test_weekday_matches_datetime():
    d = dt.date(2025, 1, 1)
    for i in range(800):
        x = d + dt.timedelta(days=i)
        assert M.weekday(x.year, x.month, x.day) == x.weekday()
        assert M.civil_from_days(M.days_from_civil(x.year, x.month, x.day)) == (x.year, x.month, x.day)


def _today_box(ops):
    return [o for o in ops if o[0] == "box" and o[5] == O.RED and o[6] == "today"]


def test_today_in_first_cell():
    ops = M.grid_ops(2027, 2, (2027, 2, 1), [])
    (b,) = _today_box(ops)
    assert (b[1], b[2]) == (M.GX0 + 2, M.GRID_TOP + 3)
    g = M.grid(2027, 2, (2027, 2, 1), [])
    assert [c for c in g["cells"] if c[3]] == [(0, 0, 1, True, [], False)]


def test_today_in_last_cell():
    ops = M.grid_ops(2027, 2, (2027, 2, 28), [])
    (b,) = _today_box(ops)
    ch = M.cell_height(4)
    assert (b[1], b[2]) == (M.GX0 + 6 * M.CW + 2, M.GRID_TOP + 3 * ch + 3)
    assert b[1] + b[3] <= M.GX0 + 7 * M.CW and b[2] + b[4] <= M.GRID_TOP + 4 * ch


def test_squares_colors_and_plus():
    today = (2026, 12, 12)
    tasks = [task("2026-12-09"), task("2026-12-12", 5), task("2026-12-12"), task("2026-12-18", 5),
             task("2026-12-20")] + [task("2026-12-22", tid="b%d" % i) for i in range(6)] + [task(None)]
    sq = M.squares(2026, 12, today, tasks)
    assert sq[9] == ["overdue"] and sq[18] == ["priority"] and sq[20] == ["black"]
    assert sq[12] == ["priority", "black"]
    g = M.grid(2026, 12, today, tasks)
    cell = {c[2]: c for c in g["cells"]}
    assert cell[22][4] == ["black"] * 4 and cell[22][5] is True  # 4 squares, then "+"
    assert cell[12][3] is True
    ops = M.grid_ops(2026, 12, today, tasks)
    # today's squares are white on the red cell
    tc = [o for o in ops if o[0] == "box" and o[3] == 10 and o[6] == "today"]
    assert len(tc) == 2 and all(o[5] == O.WHITE for o in tc)
    red_sq = [o for o in ops if o[0] == "box" and o[3] == 10 and o[5] == O.RED]
    assert sorted(o[6] for o in red_sq) == ["overdue", "priority"]


def test_other_months_tasks_not_in_grid():
    sq = M.squares(2026, 12, (2026, 12, 12), [task("2026-11-28", 5), task("2027-01-02")])
    assert sq == {}
