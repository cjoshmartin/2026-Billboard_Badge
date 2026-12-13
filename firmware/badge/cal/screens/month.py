"""The month grid (R1). Pure: no lvgl, host-tested.

Week starts Monday (D-6; config week_start 0 = Monday, as MicroPython's
localtime() weekday). 5 or 6 rows. Today's cell is red with white ink; each
open task due that day gets a small square, up to 4, then "+" (design README).
A square is red when its task is overdue or priority 5 (D-7).
"""

from cal import contracts as C
from cal.screens import fonts as F
from cal.screens import ops as O

MONTHS = ("JANUARY", "FEBRUARY", "MARCH", "APRIL", "MAY", "JUNE", "JULY", "AUGUST",
          "SEPTEMBER", "OCTOBER", "NOVEMBER", "DECEMBER")
MON_ABBR = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
WEEKDAYS = ("MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN")
WD_ABBR = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
MAX_SQUARES = 4


def days_from_civil(y, m, d):
    """Days since 1970-01-01 (proleptic Gregorian)."""
    y -= m <= 2
    era = (y if y >= 0 else y - 399) // 400
    yoe = y - era * 400
    doy = (153 * (m + (-3 if m > 2 else 9)) + 2) // 5 + d - 1
    doe = yoe * 365 + yoe // 4 - yoe // 100 + doy
    return era * 146097 + doe - 719468


def civil_from_days(z):
    z += 719468
    era = (z if z >= 0 else z - 146096) // 146097
    doe = z - era * 146097
    yoe = (doe - doe // 1460 + doe // 36524 - doe // 146096) // 365
    y = yoe + era * 400
    doy = doe - (365 * yoe + yoe // 4 - yoe // 100)
    mp = (5 * doy + 2) // 153
    d = doy - (153 * mp + 2) // 5 + 1
    m = mp + (3 if mp < 10 else -9)
    return (y + (m <= 2), m, d)


def weekday(y, m, d):
    """0 = Monday ... 6 = Sunday (1970-01-01 was a Thursday)."""
    return (days_from_civil(y, m, d) + 3) % 7


def weeks(year, month, week_start=0):
    """The month as rows of 7 day numbers, 0 for the cells outside it."""
    first = (weekday(year, month, 1) - week_start) % 7
    n = C.days_in_month(year, month)
    cells = [0] * first + list(range(1, n + 1))
    while len(cells) % 7:
        cells.append(0)
    return [cells[i:i + 7] for i in range(0, len(cells), 7)]


def weekday_names(week_start=0):
    return tuple(WEEKDAYS[(week_start + i) % 7] for i in range(7))


def squares(year, month, today, tasks):
    """{day: [color, ...]} for the tasks due in (year, month), in list order.

    color is "overdue", "priority" (both red) or "black"; today's squares
    are drawn white by the caller."""
    today_s = C.format_date(*today[:3])
    prefix = "%04d-%02d-" % (year, month)
    out = {}
    for t in tasks:
        due = t.get("due")
        if not due or not due.startswith(prefix):
            continue
        day = int(due[8:10])
        if due < today_s:
            kind = "overdue"
        elif t.get("priority") == C.PRIORITY_HIGH:
            kind = "priority"
        else:
            kind = "black"
        out.setdefault(day, []).append(kind)
    return out


def grid(year, month, today, tasks, week_start=0):
    """Everything the grid draws, as plain data:

    {"title": "DECEMBER", "year": "2026", "weekdays": (...), "rows": n,
     "cells": [(row, col, day, is_today, [colors...], more), ...]}
    `more` is True when the day has more than MAX_SQUARES tasks ("+")."""
    sq = squares(year, month, today, tasks)
    cells = []
    wk = weeks(year, month, week_start)
    for r, week in enumerate(wk):
        for c, day in enumerate(week):
            if not day:
                continue
            colors = sq.get(day, [])
            is_today = (year, month, day) == tuple(today[:3])
            cells.append((r, c, day, is_today, colors[:MAX_SQUARES], len(colors) > MAX_SQUARES))
    return {"title": MONTHS[month - 1], "year": str(year), "weekdays": weekday_names(week_start),
            "rows": len(wk), "cells": cells}


# Geometry from docs/design/tools/make_mockups.py (draw_month)
GX0 = 416  # LIST_W + PAD + 8
GY0 = 24
GX1 = 936
GY1 = 648
CW = (GX1 - GX0) // 7  # 74
GRID_TOP = GY0 + 62 + 26  # 112: under the weekday names and the 3 px rule
GRID_W = CW * 7 + 1
# R3: the bottom of the right-hand side is kept free for X1's weather box (D-43):
# WEATHER_BOX = x 416..934, y 584..647, 64 px high. The grid's rows shrink to
# stay above GRID_BOTTOM (8 px over the box) in every month, 6-row ones too;
# the day numbers keep their size.
WEATHER_H = 64
WEATHER_BOX = (GX0, GY1 - WEATHER_H, GRID_W, WEATHER_H)
GRID_BOTTOM = WEATHER_BOX[1] - 8  # 576


def cell_height(rows):
    """96 px for 4 rows, 92 for 5, 77 for 6."""
    return min(96, (GRID_BOTTOM - GRID_TOP) // rows)


def grid_ops(year, month, today, tasks, week_start=0):
    """The right-hand side: month title, weekday names, the grid."""
    g = grid(year, month, today, tasks, week_start)
    out = [O.text(GX0, GY0 - 6, g["title"], F.MONTH)]
    out.append(O.text(GX0 + F.text_width(g["title"] + " ", F.MONTH), GY0 - 6, g["year"], F.YEAR))
    for i, wd in enumerate(g["weekdays"]):
        out.append(O.text(GX0 + i * CW + 8, GY0 + 62, wd, F.WEEKDAY))
    out.append(O.box(GX0, GRID_TOP - 1, GRID_W, 3))
    ch = cell_height(g["rows"])
    for r, c, day, is_today, colors, more in g["cells"]:
        cx, cy = GX0 + c * CW, GRID_TOP + r * ch
        ink, why = (O.WHITE, "today") if is_today else (O.BLACK, "")
        if is_today:
            out.append(O.box(cx + 2, cy + 3, CW - 4, ch - 5, O.RED, "today"))
        out.append(O.text(cx + 8, cy + 6, str(day), F.DAY, ink, why))
        for k, kind in enumerate(colors):
            if is_today:
                col, w = O.WHITE, "today"
            elif kind == "black":
                col, w = O.BLACK, ""
            else:
                col, w = O.RED, kind
            out.append(O.box(cx + 9 + k * 14, cy + ch - 22, 10, 10, col, w))
        if more:  # a drawn 8 x 8 "+": the font's is too small to read at 14 px
            px, py = cx + 63, cy + ch - 21
            out.append(O.box(px, py + 3, 8, 2, ink, why))
            out.append(O.box(px + 3, py, 2, 8, ink, why))
    for r in range(g["rows"]):
        out.append(O.box(GX0, GRID_TOP + (r + 1) * ch, GRID_W, 1))
    return out
