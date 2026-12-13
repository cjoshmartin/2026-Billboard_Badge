"""The to-do list's layout (R1). Pure: no lvgl, host-tested.

Plan 4.3 and the design README, "Main screen" and "Light month":

* Groups in order: OVERDUE (due before `today`, oldest first), TODAY, one group
  per later day, then ANYTIME for undated tasks (D-26). Overdue is worked out
  from the `today` passed in, never stored, so an offline screen re-buckets.
* A task is a block: its 30 px row, then one 24 px indented row per open
  checklist item (D-25). A block is never split at the bottom edge.
* A group header is only drawn when its first block fits under it.
* When a block doesn't fit, or wouldn't leave room for the `+ N more in
  TickTick` line while tasks remain, the list stops there and that line says
  how many tasks weren't shown (checklist items aren't counted). ANYTIME only
  shows when there's room, like everything else; its tasks count in N.
* Titles are cut with "..." by measured width (fonts.text_width).
* Wrapping (R4, D-48): the list is first laid out with one-line titles,
  exactly as above. The height left over (above `+ N more`, or above the
  footer when every task shows) is spare. Going down the list, each title or
  item that was cut gets a second line (WRAP_H px) while the spare height
  lasts. The line breaks at a word (mid-word when the first word alone is too
  wide), the second line hangs under the first line's text and runs to the
  right edge, and it's cut with "..." if it still doesn't fit. Never a third
  line. Wrapping only uses spare height, so the same tasks show as before and
  `+ N more` never changes.
"""

from cal import contracts as C
from cal.screens import fonts as F
from cal.screens import month as M

# Geometry from docs/design/tools/make_mockups.py (draw_list)
X0 = 24  # left edge of the list
X1 = 360  # right edge (LIST_W 384 - PAD 24)
TOP = 66  # first row under the title
BOTTOM = 614  # H - PAD - 34: the footer starts below
ROW_H = 30  # task row
ITEM_H = 24  # checklist item row
GROUP_GAP = 6
GROUP_H = GROUP_GAP + ROW_H  # 6 px gap, then the 30 px header
MORE_H = ROW_H  # the "+ N more in TickTick" line
BANNER_H = 40  # the offline bar and its gap
TEXT_X = X0 + 26  # titles start after the 16 px checkbox
ITEM_X = X0 + 26  # checklist item box
ITEM_TEXT_X = ITEM_X + 20
MAX_ITEMS = 6  # at most this many item rows per task; the last says "+ N more items"
BANG_W = 18  # room the red "!" takes
WRAP_H = 21  # a title's or item's second line: 16 px text 21 px apart, clear of the 18 px time (R4, D-48)


def hhmm_12(minutes, clock_24h=False):
    """Minutes after midnight -> '3:30 PM' (D-6), or '15:30'."""
    h, m = divmod(minutes % 1440, 60)
    if clock_24h:
        return "%d:%02d" % (h, m)
    return "%d:%02d %s" % ((h + 11) % 12 + 1, m, "AM" if h < 12 else "PM")


def short_date(y, m, d):
    """'Nov 28'"""
    return "%s %d" % (M.MON_ABBR[m - 1], d)


def day_label(y, m, d):
    """'SUN DEC 13'"""
    return "%s %s %d" % (M.WEEKDAYS[M.weekday(y, m, d)], M.MON_ABBR[m - 1].upper(), d)


def today_label(today):
    return "TODAY " + F.DOT + " " + day_label(*today)


def sort_stable(tasks):
    """contracts.sort_tasks(), but stable on MicroPython too: its list.sort()
    isn't stable, so equal keys (ANYTIME tasks, say) would lose the source's
    order there, and the render hash would differ from the host's."""
    keyed = [(C.task_sort_key(t), i) for i, t in enumerate(tasks)]
    keyed.sort()
    return [tasks[i] for _, i in keyed]


def groups(today, tasks):
    """[(kind, label, [tasks])] in display order. kind: overdue, today, day, anytime."""
    today_s = C.format_date(*today[:3])
    over, now, anytime = [], [], []
    later = []  # [(due, [tasks])]
    for t in sort_stable(tasks):
        due = t.get("due")
        if due is None:
            anytime.append(t)
        elif due < today_s:
            over.append(t)
        elif due == today_s:
            now.append(t)
        else:
            if not later or later[-1][0] != due:
                later.append((due, []))
            later[-1][1].append(t)
    out = []
    if over:
        out.append(("overdue", "OVERDUE", over))
    if now:
        out.append(("today", today_label(today), now))
    for due, ts in later:
        out.append(("day", day_label(*C.parse_date(due)), ts))
    if anytime:
        out.append(("anytime", "ANYTIME", anytime))
    return out


def meta_text(task, overdue, clock_24h=False):
    """The right-hand text: the due date for overdue tasks, else the time (or '')."""
    if overdue:
        return short_date(*C.parse_date(task["due"]))
    if task.get("time"):
        return hhmm_12(C.parse_hhmm(task["time"]), clock_24h)
    return ""


def item_rows(task):
    """The checklist item rows to draw under a task (D-25), capped at MAX_ITEMS."""
    items = [F.clean(i) for i in task.get("items") or []]
    if len(items) > MAX_ITEMS:
        rest = len(items) - (MAX_ITEMS - 1)
        items = items[:MAX_ITEMS - 1] + ["+ %d more items" % rest]
    return items


def task_room(meta_w, bang):
    """The width the title's first line has, left of the time/date and the "!"."""
    return X1 - TEXT_X - meta_w - (BANG_W if bang else 0)


def task_row(task, overdue, clock_24h=False):
    """One task's row: (title cut to fit, meta, bang) with the cut by measured width."""
    meta = meta_text(task, overdue, clock_24h)
    mw = F.text_width(meta, F.META) + 8 if meta else 0
    bang = task.get("priority") == C.PRIORITY_HIGH
    title = F.cut(F.clean(task["title"]), F.TASK, task_room(mw, bang))
    return title, meta, bang, mw


def _fits(s, style, w, n):
    """The longest n' <= n with text_width(s[:n']) <= w (binary search)."""
    lo, hi = 0, n
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if F.text_width(s[:mid], style) <= w:
            lo = mid
        else:
            hi = mid - 1
    return lo


def wrap(s, style, room1, room2):
    """`s` (clean()ed) on at most two lines: (line1, line2), line2 None when
    `s` fits `room1`. Line 1 breaks after the last whole word that fits
    `room1`, or mid-word when even the first word doesn't; line 2 is the rest,
    cut with "..." to `room2`."""
    if F.text_width(s, style) <= room1:
        return s, None
    n = _fits(s, style, room1, len(s))  # the most characters line 1 can hold
    cut = s.rfind(" ", 0, n + 1)  # the last space within them (s[n] may be the space)
    if cut > 0 and s[:cut].rstrip():
        line1, rest = s[:cut].rstrip(), s[cut:].lstrip()
    else:  # one word wider than the line: break inside it
        n = max(n, 1)
        line1, rest = s[:n], s[n:].lstrip()
    if not rest:
        return line1, None
    return line1, F.cut(rest, style, room2)


def fit(today, tasks, top=TOP, bottom=BOTTOM, clock_24h=False, wrap_titles=True):
    """The rows that fit between `top` and `bottom`, as a list of

        ("group", y, label, kind)
        ("task", y, title, meta, bang, overdue, mw, line2)
        ("item", y, text, overdue, line2)
        ("more", y, n)
        ("empty", y)

    plus the number of tasks shown. `y` is each row's top. `line2` (R4, D-48)
    is the second line of a wrapped title or item, or None; a row with one is
    WRAP_H taller. `wrap_titles=False` gives the one-line layout (no line2
    field), the one wrapping starts from."""
    gs = groups(today, tasks)
    total = sum(len(g[2]) for g in gs)
    rows = []
    shown = 0
    y = top
    stop = False
    for kind, label, ts in gs:
        header = False
        overdue = kind == "overdue"
        for t in ts:
            items = item_rows(t)
            block = ROW_H + ITEM_H * len(items)
            need = block + (0 if header else GROUP_H)
            if total - shown - 1 > 0:
                need += MORE_H
            if y + need > bottom:
                stop = True
                break
            if not header:
                rows.append(("group", y, label, kind))
                y += GROUP_H
                header = True
            title, meta, bang, mw = task_row(t, overdue, clock_24h)
            rows.append(("task", y, title, meta, bang, overdue, mw, F.clean(t["title"])))
            y += ROW_H
            for it in items:
                rows.append(("item", y, F.cut(it, F.ITEM, X1 - ITEM_TEXT_X), overdue, it))
                y += ITEM_H
            shown += 1
        if stop:
            break
    if shown < total:
        rows.append(("more", y, total - shown))
        spare = bottom - MORE_H - y
    else:
        spare = bottom - y
        if total == 0:
            rows.append(("empty", y))
    if not wrap_titles:
        return [r[:-1] if r[0] in ("task", "item") else r for r in rows], shown
    return _wrap_rows(rows, spare), shown


def _wrap_rows(rows, spare):
    """Give cut titles and items a second line, top first, while `spare` px last
    (the one-line rows carry their full text last; it's replaced by line2)."""
    out = []
    dy = 0
    for r in rows:
        kind = r[0]
        if kind == "task":
            _, y, title, meta, bang, overdue, mw, full = r
            line2 = None
            if spare >= WRAP_H and title != full:  # it was cut
                title, line2 = wrap(full, F.TASK, task_room(mw, bang), X1 - TEXT_X)
            out.append(("task", y + dy, title, meta, bang, overdue, mw, line2))
        elif kind == "item":
            _, y, text, overdue, full = r
            line2 = None
            if spare >= WRAP_H and text != full:
                text, line2 = wrap(full, F.ITEM, X1 - ITEM_TEXT_X, X1 - ITEM_TEXT_X)
            out.append(("item", y + dy, text, overdue, line2))
        else:
            out.append((kind, r[1] + dy) + tuple(r[2:]))
            continue
        if line2 is not None:
            spare -= WRAP_H
            dy += WRAP_H
    return out
