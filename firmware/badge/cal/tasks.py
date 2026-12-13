"""TickTick's JSON -> the calendar's task list (C-1), plan section 4.3. Pure.

No machine/network imports: runs on MicroPython and under pytest (T1).

    names, ranks = tasks.lists(projects)          # GET /open/v1/project
    shown = tasks.convert(raw, names, ranks, (2026, 12, 13), badge_rule, zone_rule)
    doc = tasks.make_doc(shown, fetched_at)       # validated C-1
    tasks.write(doc)                              # /data/tasks.json, atomically

The rules (plan 4.3, D-3, D-4, D-25, D-26, D-46):
* shown: status 0 (open) and kind isn't NOTE, and due on or before the last
  day of today's month (so every overdue task too), or undated (ANYTIME).
* due date: dueDate, else startDate, with or without ".000" milliseconds.
  All-day -> the date in the TASK's own zone (TickTick stores midnight in that
  zone). Timed -> the date and "HH:MM" in the BADGE's zone.
* items: the open checklist items (status 0) in TickTick's order, then the
  open subtasks (parentId) of a shown task, one level whatever the depth,
  ordered by sortOrder. A subtask whose parent isn't shown is an ordinary task.
* order: contracts.task_sort_key (overdue oldest first, today, later days,
  ANYTIME; priority 5, 3, 1, 0; timed before all-day, by time), then ties by
  list (the order of GET /open/v1/project, Josh's sidebar, Inbox after them),
  then the order TickTick returned them in. That's what T0's expected.json
  holds, whichever call produced the tasks.
* at most 200 tasks (C-1), the first 200 in that order.

`badge_rule` and the rules `zone_rule(name)` returns are POSIX TZ strings
(cal/tz.py); `zone_rule(name)` returns None for a zone it doesn't know, and the
badge's zone is used instead.
"""

from cal import contracts as C
from cal import tz

INBOX_NAME = "Inbox"
UNTITLED = "(no title)"

# ---------------------------------------------------------------- dates


def parse_tt(s):
    """TickTick's date string -> Unix seconds, or None for null/empty.

    "2026-12-13T06:00:00.000+0000", "2026-12-13T06:00:00+0000", any +HHMM or
    +HH:MM offset, or "Z". Raises ValueError for anything else."""
    if s is None:
        return None
    if not isinstance(s, str):
        raise ValueError("date is not a string")
    s = s.strip()
    if not s:
        return None
    if len(s) < 19 or s[4] != "-" or s[7] != "-" or s[10] != "T" or s[13] != ":" or s[16] != ":":
        raise ValueError("unknown TickTick date %r" % s)
    try:
        y, mo, d = int(s[0:4]), int(s[5:7]), int(s[8:10])
        hh, mi, ss = int(s[11:13]), int(s[14:16]), int(s[17:19])
    except ValueError:
        raise ValueError("unknown TickTick date %r" % s)
    rest = s[19:]
    if rest.startswith("."):  # milliseconds (or any fraction): dropped
        i = 1
        while i < len(rest) and rest[i].isdigit():
            i += 1
        rest = rest[i:]
    if rest in ("Z", "z", ""):
        off = 0
    elif rest[0] in "+-" and len(rest) in (5, 6):
        digits = rest[1:].replace(":", "")
        if len(digits) != 4 or not digits.isdigit():
            raise ValueError("unknown TickTick date %r" % s)
        off = (int(digits[:2]) * 60 + int(digits[2:])) * 60
        if rest[0] == "-":
            off = -off
    else:
        raise ValueError("unknown TickTick date %r" % s)
    if not (1 <= mo <= 12 and 1 <= d <= tz.days_in_month(y, mo) and hh < 24 and mi < 60 and ss < 61):
        raise ValueError("unknown TickTick date %r" % s)
    return tz.join(y, mo, d, hh, mi, ss) - off


def local_due(task, badge_rule, zone_rule=None):
    """(due "YYYY-MM-DD" or None, time "HH:MM" or None) after plan 4.3."""
    t = parse_tt(task.get("dueDate") or task.get("startDate"))
    if t is None:
        return None, None
    if task.get("isAllDay"):
        rule = None
        if zone_rule and task.get("timeZone"):
            rule = zone_rule(task["timeZone"])
        lt = tz.utc_to_local(t, rule or badge_rule)
        return C.format_date(lt[0], lt[1], lt[2]), None
    lt = tz.utc_to_local(t, badge_rule)
    return C.format_date(lt[0], lt[1], lt[2]), "%02d:%02d" % (lt[3], lt[4])


def month_end(today):
    """"YYYY-MM-DD" of the last day of today's month; today = (y, m, d, ...)."""
    return C.format_date(today[0], today[1], C.days_in_month(today[0], today[1]))


def zone_rules(lookup, badge_rule):
    """A cached zone_rule(name) over `lookup` (tz.posix_for): one tzdata read per
    zone per fetch. Unknown or unparsable zones give None (-> the badge's zone)."""
    cache = {}

    def zone_rule(name):
        if name not in cache:
            rule = None
            try:
                rule = lookup(name)
                if rule:
                    tz.rule_of(rule)
            except Exception:
                rule = None
            cache[name] = rule
        return cache[name]

    return zone_rule


# ---------------------------------------------------------------- lists


def lists(projects):
    """GET /open/v1/project's list -> ({id: name}, {id: rank}). The Inbox isn't
    in it; it ranks after every list (rank_of)."""
    names, ranks = {}, {}
    for i, p in enumerate(projects or []):
        if isinstance(p, dict) and isinstance(p.get("id"), str):
            names[p["id"]] = p.get("name") if isinstance(p.get("name"), str) else ""
            ranks[p["id"]] = i
    return names, ranks


def is_inbox(pid):
    return isinstance(pid, str) and pid.startswith("inbox")


def list_name(pid, names):
    if is_inbox(pid):
        return INBOX_NAME
    return names.get(pid, "")


def rank_of(pid, ranks):
    if is_inbox(pid):
        return len(ranks)
    return ranks.get(pid, len(ranks) + 1)


# ---------------------------------------------------------------- tasks


def is_open(task):
    return isinstance(task, dict) and task.get("status", 0) == 0


def _title(s):
    s = s.strip() if isinstance(s, str) else ""
    return s or UNTITLED


def _priority(p):
    return p if p in C.PRIORITIES and isinstance(p, int) and not isinstance(p, bool) else 0


def _sort_order(task):
    so = task.get("sortOrder")
    return so if isinstance(so, (int, float)) and not isinstance(so, bool) else 0


def open_items(task):
    """Titles of the open checklist items, in TickTick's order (D-25)."""
    out = []
    for it in task.get("items") or []:
        if isinstance(it, dict) and it.get("status", 0) == 0:
            t = it.get("title")
            if isinstance(t, str) and t.strip():
                out.append(t.strip())
    return out


def shows(task, last_day, badge_rule, zone_rule=None):
    """True if plan 4.3 shows this task (dated this month or before, or undated)."""
    if not is_open(task) or task.get("kind") == "NOTE":
        return False
    due, _ = local_due(task, badge_rule, zone_rule)
    return due is None or due <= last_day


def to_c1(task, names, badge_rule, zone_rule=None):
    due, hhmm = local_due(task, badge_rule, zone_rule)
    return {"id": task["id"], "title": _title(task.get("title")), "due": due, "time": hhmm,
            "priority": _priority(task.get("priority", 0)), "list": list_name(task.get("projectId"), names),
            "items": open_items(task)}


def convert(raw, names, ranks, today, badge_rule, zone_rule=None, cap=C.TASKS_MAX):
    """TickTick tasks (any call's list) -> C-1 task dicts, sorted, at most `cap`.
    A task whose dates can't be read is skipped: one bad task mustn't hide the rest."""
    return convert_counts(raw, names, ranks, today, badge_rule, zone_rule, cap)[0]


def convert_counts(raw, names, ranks, today, badge_rule, zone_rule=None, cap=C.TASKS_MAX):
    """convert(), plus {"raw", "shown", "subtasks", "skipped", "cut"} for the log."""
    last = month_end(today)
    by_id = {}
    order = []
    skipped = 0
    for t in raw or []:
        if not isinstance(t, dict) or not isinstance(t.get("id"), str) or not t["id"]:
            skipped += 1
            continue
        if t["id"] in by_id:  # the per-list fallback can't return one twice, but be safe
            continue
        by_id[t["id"]] = t
        order.append(t)

    shown = set()
    for t in order:
        try:
            if shows(t, last, badge_rule, zone_rule):
                shown.add(t["id"])
        except ValueError:
            skipped += 1

    def top_shown_ancestor(t):
        anc, cur, seen = None, t, {t["id"]}
        while cur.get("parentId") and cur["parentId"] in by_id:
            cur = by_id[cur["parentId"]]
            if cur["id"] in seen:
                return None  # a parent cycle (corrupt data): show it as an ordinary task
            seen.add(cur["id"])
            if cur["id"] in shown:
                anc = cur["id"]
        return anc

    out, children, index = {}, {}, {}
    for i, t in enumerate(order):
        if t["id"] not in shown and not is_open(t):
            continue
        anc = top_shown_ancestor(t) if t.get("parentId") else None
        if anc and is_open(t):
            children.setdefault(anc, []).append(t)
            continue
        if t["id"] in shown:
            out[t["id"]] = to_c1(t, names, badge_rule, zone_rule)
            index[t["id"]] = i
    n_sub = 0
    for anc, kids in children.items():
        if anc in out:
            kids = sorted(kids, key=_sort_order)
            titles = [_title(k.get("title")) for k in kids]
            out[anc]["items"] += titles
            n_sub += len(titles)

    # contract order, then list, then TickTick's order (decorated: MicroPython's sort isn't stable)
    keyed = []
    for tid, c1 in out.items():
        t = by_id[tid]
        keyed.append((C.task_sort_key(c1), rank_of(t.get("projectId"), ranks), index[tid], tid))
    keyed.sort()
    result = [out[k[3]] for k in keyed]
    cut = max(0, len(result) - cap)
    if cut:
        result = result[:cap]
    return result, {"raw": len(order), "shown": len(result), "subtasks": n_sub, "skipped": skipped, "cut": cut}


# ---------------------------------------------------------------- C-1 document


def make_doc(task_list, fetched_at):
    """A validated C-1 document (the tasks are already in order: kept as they are)."""
    return C.validate_tasks({"v": C.TASKS_VERSION, "fetched_at": int(fetched_at), "tasks": list(task_list)})


def write(doc, path=C.TASKS_PATH):
    """Write tasks.json atomically (a temp file, then rename). main.py does
    this on every good fetch; this is for tools and tests."""
    from cal import config

    C.validate_tasks(doc)
    config._write_json(path, doc)
    return doc
