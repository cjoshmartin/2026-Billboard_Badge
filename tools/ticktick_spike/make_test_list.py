#!/usr/bin/env python3
"""Spike phase 3: create (or delete) the spike's own ``Calendar spike`` list.

  make_test_list.py [--tz ZONE] [--dry-run]   create the list and its test tasks
  make_test_list.py --delete                  delete them (end of spike)

Writes only to the list it creates (pre-approved, D-39); ``common.api`` refuses
anything else. The one exception is the optional Inbox test task (#13), made
only when Josh ticked "OK to add one test task to my Inbox" in phase 1; it is
deleted with ``--delete``. Without that OK, Q-4 is answered read-only.

The record of what was made goes to ``findings/raw/test_list.json`` (git-ignored).
"""

import argparse
import sys
from datetime import timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as c  # noqa: E402
import ttdates as td  # noqa: E402

RECORD = c.RAW / "test_list.json"


def user_tz(bearer, override=None):
    if override:
        return override, "flag"
    r = c.api("POST", "/open/v1/preference", bearer)
    if r.status == 200:
        tz = (r.json() or {}).get("timeZone")
        if tz:
            return tz, "preference"
    sys.exit("could not read the user's time zone (HTTP %s); pass --tz" % r.status)


def far_zone(tz, today):
    """A zone far from Josh's, for task 10 (plan: Asia/Tokyo unless that's near)."""
    off = td.local_midnight(today, tz).utcoffset().total_seconds() / 3600
    return "America/Los_Angeles" if abs(off - 9) <= 4 else "Asia/Tokyo"


def build_specs(today, tz):
    """The plan's test tasks, dated relative to ``today`` in ``tz``.

    ``expect`` is what the calendar should do with each: "dated", "anytime" or
    None (must not show). ``due`` is the local date the calendar should print.
    """
    eom = td.month_end(today)
    tomorrow = today + timedelta(days=1)
    first = td.month_start(today)
    last_month_10 = (first - timedelta(days=1)).replace(day=10)
    last_month_25 = (first - timedelta(days=1)).replace(day=25)
    next_month_5 = (eom + timedelta(days=1)).replace(day=5)
    the_28th = today.replace(day=min(28, eom.day))
    next_monday = today + timedelta(days=(7 - today.weekday()) % 7)
    in_two = min(today + timedelta(days=2), eom)
    next_month_3 = (eom + timedelta(days=1)).replace(day=3)
    the_20th = today.replace(day=min(20, eom.day))
    far = far_zone(tz, today)
    z = ZoneInfo(tz)

    def allday(d, zone=tz):
        s = td.to_tt(td.local_midnight(d, zone))
        return {"isAllDay": True, "startDate": s, "dueDate": s, "timeZone": zone}

    def timed(d, hh, mm, zone=tz):
        from datetime import datetime
        s = td.to_tt(datetime(d.year, d.month, d.day, hh, mm, tzinfo=ZoneInfo(zone)))
        return {"isAllDay": False, "startDate": s, "dueDate": s, "timeZone": zone}

    specs = [
        (1, "all-day today", allday(today), "dated", today, None, {}),
        (2, "timed today", timed(today, 15, 30), "dated", today, "15:30", {}),
        (3, "overdue last month", allday(last_month_10), "dated", last_month_10, None, {"priority": 5}),
        (4, "overdue this month", allday(today - timedelta(days=3)), "dated", today - timedelta(days=3), None, {}),
        (5, "later this month", allday(the_28th), "dated", the_28th, None, {"priority": 3}),
        (6, "next month", allday(next_month_5), None, next_month_5, None, {}),
        (7, "no date", {}, "anytime", None, None, {}),
        (8, "weekly recurring", allday(next_monday), "dated" if next_monday <= eom else None, next_monday, None,
         {"repeatFlag": "RRULE:FREQ=WEEKLY;INTERVAL=1;BYDAY=MO"}),
        (9, "with subtasks", allday(tomorrow), "dated" if tomorrow <= eom else None, tomorrow, None,
         {"items": [{"title": "open item", "status": 0}, {"title": "ticked item", "status": 1}]}),
        (10, "other zone all-day (%s)" % far, allday(tomorrow, far), "dated" if tomorrow <= eom else None,
         tomorrow, None, {}),
        (11, "start last month, due this month",
         dict(allday(in_two), startDate=td.to_tt(td.local_midnight(last_month_25, tz))),
         "dated", in_two, None, {}),
        (12, "completed", allday(today), None, today, None, {}),
        (13, "in Inbox", allday(tomorrow), "dated" if tomorrow <= eom else None, tomorrow, None, {}),
        (14, "other zone timed 9:00 (%s)" % far, timed(tomorrow, 9, 0, far), None, None, None, {}),
        # Not in the plan's table: TickTick also has real subtasks (tasks with parentId),
        # besides checklist items. How they come back decides whether D-25 covers them.
        (15, "child task of 9", allday(tomorrow), "dated" if tomorrow <= eom else None, tomorrow, None, {}),
        # Q-8: starts this month, due next month. /task/filter returns it only if it
        # filters on startDate; the calendar must not show it (due is next month).
        (16, "start this month, due next month",
         dict(allday(next_month_3), startDate=td.to_tt(td.local_midnight(the_20th, tz))),
         None, next_month_3, None, {}),
    ]
    out = []
    for n, name, dates, expect, due, hhmm, extra in specs:
        body = {"title": "S%02d %s" % (n, name)}
        body.update(dates)
        body.update(extra)
        spec = {"n": n, "title": body["title"], "body": body, "expect": expect,
                "due": due.isoformat() if due else None, "time": hhmm,
                "complete": n == 12, "inbox": n == 13, "parent_n": 9 if n == 15 else None}
        if n == 14:  # timed in another zone: shown on the user's local date and time
            from datetime import datetime
            loc = datetime(tomorrow.year, tomorrow.month, tomorrow.day, 9, 0, tzinfo=ZoneInfo(far)).astimezone(z)
            spec["due"], spec["time"] = loc.date().isoformat(), loc.strftime("%H:%M")
            spec["expect"] = "dated" if loc.date() <= eom else None
        out.append(spec)
    if tomorrow > eom:
        print("warning: tomorrow is next month; several 'tomorrow' tasks won't show", file=sys.stderr)
    return out


def find_spike_projects(bearer):
    r = c.api("GET", "/open/v1/project", bearer)
    if r.status != 200:
        sys.exit("GET /open/v1/project: HTTP %s" % r.status)
    return [p for p in r.json() if p.get("name") == c.SPIKE_LIST_NAME]


def create(args):
    env = c.load_env()
    bearer = c.token(env)
    if c.read_json(RECORD):
        sys.exit("%s exists: the list was made already (delete it first with --delete)" % RECORD)
    if find_spike_projects(bearer):
        sys.exit("a list named %r already exists in the account but isn't in our record; "
                 "not touching it. Ask Josh." % c.SPIKE_LIST_NAME)
    tz, tz_src = user_tz(bearer, args.tz)
    today = td.today_in(tz)
    answers = c.read_json(c.RAW / "phase1-answers.json", {}) or {}
    inbox_ok = bool(answers.get("inbox_ok")) and not args.no_inbox
    specs = [s for s in build_specs(today, tz) if inbox_ok or not s["inbox"]]
    print("user zone %s (%s), today %s, %d tasks, inbox task %s" % (tz, tz_src, today, len(specs), inbox_ok))
    if args.dry_run:
        for s in specs:
            print(" ", s["n"], s["title"], s["expect"], s["due"], s["time"], s["body"].get("dueDate"))
        return
    r = c.api("POST", "/open/v1/project", bearer,
              body={"name": c.SPIKE_LIST_NAME, "color": "#F18181", "viewMode": "list", "kind": "TASK"})
    if r.status != 200:
        sys.exit("create project: HTTP %s %s" % (r.status, r.body[:200]))
    pid = r.json()["id"]
    record = {"created_at": td.to_tt(td.local_midnight(today, tz)), "tz": tz, "tz_source": tz_src,
              "today": today.isoformat(), "project_id": pid, "tasks": [], "calls": [r.summary()]}
    c.write_json(RECORD, record)  # saved first, so --delete works even if a later step fails
    allow = ("create_inbox_task",) if inbox_ok else ()
    for s in specs:
        body = dict(s["body"], projectId="inbox" if s["inbox"] else pid)
        r = c.api("POST", "/open/v1/task", bearer, body=body, spike_project_id=pid, allow=allow)
        record["calls"].append(r.summary())
        if r.status != 200:
            print("task %d: HTTP %s %s" % (s["n"], r.status, r.body[:200]), file=sys.stderr)
            continue
        made = r.json()
        entry = {k: v for k, v in s.items() if k != "body"}
        entry.update(id=made.get("id"), project_id=made.get("projectId"), sent=body, created=made)
        if s.get("parent_n"):  # docs: parentId is set through Update Task
            parent = next((t for t in record["tasks"] if t["n"] == s["parent_n"]), None)
            if parent:
                upd = {"id": made["id"], "projectId": pid, "parentId": parent["id"]}
                ru = c.api("POST", "/open/v1/task/%s" % made["id"], bearer, body=upd, spike_project_id=pid)
                record["calls"].append(ru.summary())
                entry["parent_status"] = ru.status
                entry["parent_response"] = ru.json() if ru.status == 200 and ru.body else None
        if s["complete"]:
            rc = c.api("POST", "/open/v1/project/%s/task/%s/complete" % (pid, made["id"]), bearer,
                       spike_project_id=pid)
            record["calls"].append(rc.summary())
            entry["completed_status"] = rc.status
        record["tasks"].append(entry)
        c.write_json(RECORD, record)
        print("  made %2d %-42s %s" % (s["n"], s["title"], "(completed)" if s["complete"] else ""))
    print("record: %s" % RECORD)


def add_missing(args):
    """Create spec tasks that aren't in the record yet (e.g. a test added later)."""
    env = c.load_env()
    bearer = c.token(env)
    record = c.read_json(RECORD)
    if not record:
        sys.exit("no record: run without --add-missing first")
    pid = record["project_id"]
    have = {t["n"] for t in record["tasks"]}
    from datetime import date
    for s in build_specs(date.fromisoformat(record["today"]), record["tz"]):
        if s["n"] in have or s["inbox"] or s["complete"] or s.get("parent_n"):
            continue
        body = dict(s["body"], projectId=pid)
        r = c.api("POST", "/open/v1/task", bearer, body=body, spike_project_id=pid)
        record["calls"].append(r.summary())
        if r.status != 200:
            print("task %d: HTTP %s" % (s["n"], r.status), file=sys.stderr)
            continue
        made = r.json()
        entry = {k: v for k, v in s.items() if k != "body"}
        entry.update(id=made.get("id"), project_id=made.get("projectId"), sent=body, created=made)
        record["tasks"].append(entry)
        c.write_json(RECORD, record)
        print("  made %2d %s" % (s["n"], s["title"]))


def delete(args):
    env = c.load_env()
    bearer = c.token(env)
    record = c.read_json(RECORD)
    if not record:
        sys.exit("no record at %s: nothing of ours to delete" % RECORD)
    pid = record["project_id"]
    for t in record["tasks"]:
        if t.get("inbox") and t.get("id") and t.get("project_id"):
            path = "/open/v1/project/%s/task/%s" % (t["project_id"], t["id"])
            r = c.api("DELETE", path, bearer, allow=(("DELETE", path),))
            print("delete inbox test task: HTTP %s" % r.status)
    r = c.api("DELETE", "/open/v1/project/%s" % pid, bearer, spike_project_id=pid)
    print("delete %r: HTTP %s" % (c.SPIKE_LIST_NAME, r.status))
    left = [p for p in find_spike_projects(bearer) if p.get("id") == pid]
    print("still listed: %s" % bool(left))
    if r.status == 200 and not left:
        record["deleted"] = True
        c.write_json(RECORD.with_name("test_list.deleted.json"), record)
        RECORD.unlink()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tz", help="override the user's zone (default: /open/v1/preference)")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--no-inbox", action="store_true", help="skip task 13 even if Josh said yes")
    ap.add_argument("--delete", action="store_true")
    ap.add_argument("--add-missing", action="store_true", help="create tests added since the list was made")
    args = ap.parse_args()
    (delete if args.delete else add_missing if args.add_missing else create)(args)


if __name__ == "__main__":
    main()
