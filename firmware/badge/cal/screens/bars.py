"""Multi-day event bars across the month grid (G1, D-55). Pure: no lvgl, host-tested.

Each event (cal/events.py, C-9) is a thin red bar with a white label, spanning
its days like on a wall calendar. It wraps at the week's end and carries on in
the next row; the label is at the start of each row's piece.

Where a bar goes in a cell (rows of 96, 92 or 77 px, R3):

    cy+6   day number (24 px; its digits' ink ends at cy+28)
    cy+30  2 px gap (white inside today's red square)
    cy+32  lane 1, 17 px  ┐ the band: cy+32 .. cy+ch-25
           gap            │ 4-row months: 2 lanes (gap 3)
           lane 2, 17 px  ┘ 5-row: 2 lanes (gap 1); 6-row: 1 lane
    ch-24  2 px gap
    ch-22  the task squares (R1), unchanged

So a bar never touches a day number, a task square or the weather box (the
grid stays above month.GRID_BOTTOM). Lanes are given out row by row, in C-9
order (earliest start, then the longer one): each piece takes the first lane
free over its days. A piece that finds none is hidden, and the row shows
"+N" (N pieces hidden) just right of the day number of the first day where
one is hidden.

Today's cell is a red square already: a bar crossing it keeps its red, and
white gaps all round it inside the square (2 px above and below, 4 px at an
end there) set it off, so the bar and its white label read the same as
anywhere else.

A piece starts 3 px inside its first day when the event starts there, and
flush with the cell edge when it carries on from the row before (or from last
month); the same at its end.
"""

from cal.screens import fonts as F
from cal.screens import month as M
from cal.screens import ops as O

LABEL = (16, 1)  # white on red: the built-in 16 px with faux bold
MORE = (16, 1)
LANE_H = 17
MAX_LANES = 2
GAP = 2  # white above and below a bar inside today's square
INSET = 3  # a bar's end inset from its cell edge where the event starts or ends
INSET_TODAY = 6  # the same inside today's red square, with a white gap between
MORE_GAP = 6  # "+N" this far right of its day's number
PAD = 5  # label from the bar's left end
BAND_TOP = 32  # below the day number's ink (cy+28) and a 2 px gap
BAND_BOTTOM = 24  # rows kept above the next row line: squares at ch-22, 2 px gap
WHY = "event"  # the red reason (D-7 + D-55)


def band(ch):
    """(top offset, lanes, pitch) for a cell `ch` px high."""
    h = ch - BAND_TOP - BAND_BOTTOM - 1  # rows cy+32 .. cy+ch-25
    lanes = MAX_LANES if h >= 2 * LANE_H + 1 else (1 if h >= LANE_H else 0)
    pitch = LANE_H + (min(3, h - 2 * LANE_H) if lanes == 2 else 0)
    return BAND_TOP, lanes, pitch


def cell_of(year, month, day, week_start=0):
    """(row, col) of a day in month.weeks()."""
    first = (M.weekday(year, month, 1) - week_start) % 7
    i = first + day - 1
    return i // 7, i % 7


def pieces(year, month, evs, week_start=0):
    """The events cut into one piece per week row:
    [(row, c1, c2, title, starts_here, ends_here, k)] in C-9 order (k = the
    event's index). `evs` is cal.events.for_month()'s list."""
    out = []
    for k, (d1, d2, title, before, after) in enumerate(evs):
        r1, c1 = cell_of(year, month, d1, week_start)
        r2, c2 = cell_of(year, month, d2, week_start)
        for r in range(r1, r2 + 1):
            a = c1 if r == r1 else 0
            b = c2 if r == r2 else 6
            out.append((r, a, b, title, r == r1 and not before, r == r2 and not after, k))
    return out


def lanes(ps, n_lanes):
    """Give each piece a lane per row: [(piece, lane or None)]."""
    used = {}  # (row, lane) -> last column taken
    out = []
    for p in ps:
        r, a, b = p[0], p[1], p[2]
        got = None
        for ln in range(n_lanes):
            if used.get((r, ln), -1) < a:
                used[(r, ln)] = b
                got = ln
                break
        out.append((p, got))
    return out


def layout(year, month, evs, week_start=0):
    """Plain data for the tests: {"rows", "ch", "lanes", "placed": [(piece, lane)],
    "more": {row: (col, n)}}."""
    rows = len(M.weeks(year, month, week_start))
    ch = M.cell_height(rows)
    _, n_lanes, _ = band(ch)
    placed = lanes(pieces(year, month, evs, week_start), n_lanes)
    more = {}
    for p, ln in placed:
        if ln is None:
            col, n = more.get(p[0], (p[1], 0))
            more[p[0]] = (min(col, p[1]), n + 1)
    return {"rows": rows, "ch": ch, "lanes": n_lanes, "placed": placed, "more": more}


def ops(year, month, today, evs, week_start=0):
    """The bars' ops, drawn after month.grid_ops() (on top of today's square).
    `evs`: cal.events.for_month(); empty -> []."""
    if not evs:
        return []
    L = layout(year, month, evs, week_start)
    ch = L["ch"]
    top, _, pitch = band(ch)
    t_row, t_col = (cell_of(year, month, today[2], week_start)
                    if tuple(today[:2]) == (year, month) else (None, None))
    out = []
    for p, ln in L["placed"]:
        if ln is None:
            continue
        r, a, b, title, starts, ends, _ = p
        cy = M.GRID_TOP + r * ch
        y = cy + top + ln * pitch
        on_today = r == t_row and a <= t_col <= b
        x0 = M.GX0 + a * M.CW + ((INSET_TODAY if on_today and a == t_col else INSET) if starts else 0)
        x1 = M.GX0 + (b + 1) * M.CW - ((INSET_TODAY if on_today and b == t_col else INSET) if ends else 0)
        if on_today:  # set it off inside today's red square: white all round
            tx = M.GX0 + t_col * M.CW + 2
            tw = M.CW - 4
            out.append(O.box(tx, y - GAP, tw, GAP, O.WHITE, "today"))
            out.append(O.box(tx, y + LANE_H, tw, GAP, O.WHITE, "today"))
            if starts and a == t_col:
                out.append(O.box(tx, y, x0 - tx, LANE_H, O.WHITE, "today"))
            if ends and b == t_col:
                out.append(O.box(x1, y, tx + tw - x1, LANE_H, O.WHITE, "today"))
        out.append(O.box(x0, y, x1 - x0, LANE_H, O.RED, WHY))
        label = F.cut(F.clean(title), LABEL, x1 - x0 - 2 * PAD)
        if label:
            out.append(O.text(x0 + PAD, label_y(y), label, LABEL, O.WHITE, WHY))
    first = (M.weekday(year, month, 1) - week_start) % 7
    for r, (col, n) in sorted(L["more"].items()):
        cx, cy = M.GX0 + col * M.CW, M.GRID_TOP + r * ch
        today_cell = (r, col) == (t_row, t_col)
        day = r * 7 + col - first + 1
        x = cx + 8 + F.text_width(str(day), M.F.DAY) + MORE_GAP
        out.append(O.text(x, more_y(cy), "+%d" % n, MORE, O.WHITE if today_cell else O.BLACK,
                          "today" if today_cell else ""))
    return out


def label_y(bar_y):
    """The op y that centres the label's capitals in a LANE_H bar."""
    cap_top, base = F._m.LINE[F.key(LABEL)][1:3]
    cap = base - cap_top
    return bar_y + (LANE_H - cap) // 2 - cap_top - F.y_offset(LABEL)


def more_y(cy):
    """"+N" on the day number's baseline (the number's label y is cy+6)."""
    day_base = cy + 6 + F.y_offset(M.F.DAY) + F._m.LINE[F.key(M.F.DAY)][2]
    return day_base - F._m.LINE[F.key(MORE)][2] - F.y_offset(MORE)


def ink_box(op):
    """(x, y, w, h) a text op can put ink in: from the capitals' top to the
    baseline, plus the descender unless the text is only digits (a day
    number). Tighter than ops.bbox()'s line box, which reaches below the
    digits' baseline: the bars sit in that empty part (tests)."""
    _, x, y, s, style = op[:5]
    lh, cap_top, base = F._m.LINE[F.key(style)]
    top = y + F.y_offset(style) + cap_top
    bottom = y + F.y_offset(style) + (base if s.isdigit() else lh)
    return (x, top, F.text_width(s, style), bottom - top)
