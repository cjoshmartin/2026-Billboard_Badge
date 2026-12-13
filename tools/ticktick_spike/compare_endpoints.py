#!/usr/bin/env python3
"""Spike phase 3: which call(s) return "every open task due this month, plus overdue"? (Q-3)

  compare_endpoints.py [--tz ZONE] [--no-fixtures]   run every method, print the table
  compare_endpoints.py errors                          Q-9: error shapes and headers
  compare_endpoints.py expected                        rebuild expected.json from the fixtures (D-46)

Methods (all read-only; the POST ones are reads by TickTick's design):

  project-data  GET /open/v1/project, then GET /open/v1/project/{id}/data for each
                open TASK list plus ``inbox``; filtered on the client (plan §4.3)
  filter        POST /open/v1/task/filter {status:[0], endDate: end of month}
  filter-all    POST /open/v1/task/filter {status:[0]} (no dates)
  undone        POST /open/v1/task/undone in <=14-day windows over this month, plus
                one window for the 14 days before the 1st (docs: max 14 days)
  search        POST /open/v1/task/search {status:[0], dueTo: end of month}, no keywords
  search-all    POST /open/v1/task/search {status:[0]}

Each method's raw responses go to ``findings/raw/<method>/`` (git-ignored). The
spike list's tasks, scrubbed, become fixtures in
``firmware/badge/tests/fixtures/ticktick/``, plus ``expected.json`` in C-1 shape.
The table (test tasks by number, never titles from real lists) goes to
``findings/compare.md``.
"""

import argparse
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as c  # noqa: E402
import scrub  # noqa: E402
import ttdates as td  # noqa: E402

RECORD = c.RAW / "test_list.json"
CAP = 200  # docs: filter and completed return "at most 200 tasks"


class Run:
    def __init__(self, name):
        self.name = name
        self.calls = []
        self.responses = []  # (label, request, status, json)
        self.tasks = {}
        self.notes = []

    def call(self, bearer, method, path, body=None, query=None, label=None):
        r = c.api(method, path, bearer, body=body, query=query)
        self.calls.append(r.summary())
        try:
            j = r.json()
        except ValueError:
            j = None
        self.responses.append({"label": label or path, "method": method, "path": path,
                               "request": body, "query": query, "status": r.status, "response": j})
        return r.status, j

    def add_tasks(self, tasks):
        if not isinstance(tasks, list):
            return
        if len(tasks) >= CAP:
            self.notes.append("a response had %d tasks: the 200 cap may have cut it" % len(tasks))
        for t in tasks:
            if isinstance(t, dict) and t.get("id"):
                self.tasks.setdefault(t["id"], t)

    @property
    def nbytes(self):
        return sum(x["bytes"] for x in self.calls)

    @property
    def ms(self):
        return sum(x["ms"] for x in self.calls)


def m_project_data(bearer, tz, today):
    run = Run("project-data")
    st, projects = run.call(bearer, "GET", "/open/v1/project")
    if st != 200:
        run.notes.append("project list HTTP %s" % st)
        return run
    skipped = 0
    ids = []
    for p in projects:
        if p.get("closed") or (p.get("kind") or "TASK").upper() != "TASK":
            skipped += 1
            continue
        ids.append(p["id"])
    ids.append("inbox")
    for pid in ids:
        st, data = run.call(bearer, "GET", "/open/v1/project/%s/data" % pid,
                            label="data:" + ("inbox" if pid == "inbox" else "list"))
        if st == 200 and isinstance(data, dict):
            run.add_tasks(data.get("tasks"))
        elif pid == "inbox":
            run.notes.append("inbox data HTTP %s (Q-4)" % st)
    run.notes.append("%d lists read, %d closed/NOTE lists skipped" % (len(ids) - 1, skipped))
    return run


def m_filter(bearer, tz, today, with_dates=True):
    run = Run("filter" if with_dates else "filter-all")
    body = {"status": [0]}
    if with_dates:
        body["endDate"] = td.to_tt(td.end_of_day(td.month_end(today), tz))
    st, j = run.call(bearer, "POST", "/open/v1/task/filter", body)
    run.add_tasks(j if st == 200 else None)
    if st != 200:
        run.notes.append("HTTP %s" % st)
    return run


def m_undone(bearer, tz, today):
    run = Run("undone")
    first, last = td.month_start(today), td.month_end(today)
    windows = [(first - timedelta(days=14), first - timedelta(days=1))]  # overdue, last 14 days only
    d = first
    while d <= last:
        e = min(d + timedelta(days=13), last)
        windows.append((d, e))
        d = e + timedelta(days=1)
    for a, b in windows:
        body = {"startDate": td.to_tt(td.local_midnight(a, tz)), "endDate": td.to_tt(td.end_of_day(b, tz))}
        st, j = run.call(bearer, "POST", "/open/v1/task/undone", body, label="undone %s..%s" % (a, b))
        run.add_tasks(j if st == 200 else None)
    # Q-4 and the docs' 14-day rule, recorded but not counted as part of the method:
    probe = Run("undone-probes")
    body = {"projectIds": ["inbox"], "startDate": td.to_tt(td.local_midnight(first, tz)),
            "endDate": td.to_tt(td.end_of_day(first + timedelta(days=13), tz))}
    st, j = probe.call(bearer, "POST", "/open/v1/task/undone", body, label="undone inbox")
    run.notes.append("projectIds [inbox]: HTTP %s, %s tasks" % (st, len(j) if isinstance(j, list) else "-"))
    body = {"startDate": td.to_tt(td.local_midnight(first, tz)), "endDate": td.to_tt(td.end_of_day(last, tz))}
    st, j = probe.call(bearer, "POST", "/open/v1/task/undone", body, label="undone whole month")
    run.notes.append("one %d-day range: HTTP %s, %s tasks" % ((last - first).days + 1, st,
                                                              len(j) if isinstance(j, list) else "-"))
    run.probe = probe
    return run


def m_search(bearer, tz, today, with_dates=True):
    run = Run("search" if with_dates else "search-all")
    body = {"status": [0]}
    if with_dates:
        body["dueTo"] = td.to_tt(td.end_of_day(td.month_end(today), tz))
    st, j = run.call(bearer, "POST", "/open/v1/task/search", body)
    run.add_tasks(j if st == 200 else None)
    if st != 200:
        run.notes.append("HTTP %s" % st)
    elif isinstance(j, list) and not j:
        run.notes.append("empty: keywords may be required")
    return run


def classify(run, record, tz, today):
    """Per test task: ok / MISSING / WRONG, after the client rule (plan §4.3)."""
    out = {}
    for t in record["tasks"]:
        got = run.tasks.get(t["id"])
        shown = td.shows(got, today, tz) if got else None
        exp = t["expect"]
        if exp and shown:
            cell = "ok" if shown == exp else "ok (%s)" % shown
            due, hhmm = td.task_local_due(got, tz)
            if exp == "dated" and (str(due) != t["due"] or hhmm != t["time"]):
                cell = "DATE %s %s" % (due, hhmm or "")
        elif exp and not shown:
            cell = "MISSING" if not got else "MISSING (st %s)" % got.get("status")
        elif not exp and shown:
            cell = "WRONG"
        else:
            cell = "ok" + (" (returned, client drops)" if got else "")
        out[t["n"]] = cell
    return out


def to_c1(task, tz, list_name):
    due, hhmm = td.task_local_due(task, tz)
    return {"id": task["id"], "title": task["title"], "due": due.isoformat() if due else None,
            "time": hhmm, "priority": task.get("priority", 0), "list": list_name,
            "items": [i["title"] for i in task.get("items") or [] if i.get("status", 0) == 0]}


def expected_c1(raw_tasks, tz, today, list_names):
    """Plan §4.3 + D-25 + D-46 -> C-1 tasks (unsorted).

    Open subtasks (``parentId``) go into their shown parent's ``items`` after the
    open checklist items, one indent level whatever the depth (D-46); a subtask
    whose parent isn't shown is an ordinary task.
    """
    by_id = {t["id"]: t for t in raw_tasks}
    shown = {t["id"] for t in raw_tasks if td.shows(t, today, tz)}

    def top_shown_ancestor(t):
        anc, cur = None, t
        while cur.get("parentId") and cur["parentId"] in by_id:
            cur = by_id[cur["parentId"]]
            if cur["id"] in shown:
                anc = cur["id"]
        return anc

    out, children = {}, {}
    for t in raw_tasks:
        if t["id"] not in shown and t.get("status", 0) != 0:
            continue
        anc = top_shown_ancestor(t) if t.get("parentId") else None
        if anc and t.get("status", 0) == 0:
            children.setdefault(anc, []).append(t)
            continue
        if t["id"] in shown:
            pid = t.get("projectId") or ""
            out[t["id"]] = to_c1(t, tz, "Inbox" if pid.startswith("inbox") else list_names.get(pid, "?"))
    for anc, kids in children.items():
        if anc in out:
            kids.sort(key=lambda k: k.get("sortOrder", 0))
            out[anc]["items"] += [k["title"] for k in kids]
    return list(out.values())


def make_tasks_doc(tasks, fetched_at):
    try:
        sys.path.insert(0, str(c.REPO / "firmware" / "badge"))
        from cal import contracts
        return contracts.make_tasks_doc(contracts.sort_tasks(tasks), fetched_at)
    except Exception as e:  # keep going on the host if contracts can't be imported
        print("note: contracts not used (%s)" % e, file=sys.stderr)
        return {"v": 1, "fetched_at": fetched_at, "tasks": tasks}


def cmd_expected(_args):
    """Rebuild expected.json from the recorded project-data fixture (no network)."""
    doc = c.read_json(c.FIXTURES / "project-data.json")
    tz, today = doc["tz"], td.parse_date(doc["today"])
    raw, names = [], {}
    for req in doc["requests"]:
        r = req["response"]
        if req["path"] == "/open/v1/project" and isinstance(r, list):
            names.update({p["id"]: p["name"] for p in r})
        elif isinstance(r, dict) and isinstance(r.get("tasks"), list):
            raw += r["tasks"]
    fetched = int(datetime.fromisoformat(doc["recorded"]).timestamp())
    out = make_tasks_doc(expected_c1(raw, tz, today, names), fetched)
    print("expected:", c.write_json(c.FIXTURES / "expected.json", out), len(out["tasks"]), "tasks")


def write_fixtures(runs, record, tz, today):
    keep_ids = {t["id"] for t in record["tasks"]}
    pid = record["project_id"]
    c.FIXTURES.mkdir(parents=True, exist_ok=True)
    written = []
    for run in runs:
        reqs = []
        for resp in run.responses:
            j = resp["response"]
            if resp["path"].endswith("/data") and isinstance(j, dict):
                if pid not in resp["path"] and resp["label"] != "data:inbox":
                    continue  # another real list: not a fixture
                j = dict(j, tasks=[t for t in j.get("tasks") or [] if t.get("id") in keep_ids])
            elif isinstance(j, list) and resp["path"] == "/open/v1/project":
                j = [p for p in j if p.get("id") == pid]
            elif isinstance(j, list):
                j = [t for t in j if isinstance(t, dict) and t.get("id") in keep_ids]
            reqs.append(dict(resp, response=j))
        s = scrub.Scrubber(keep_projects=[pid], keep_tasks=keep_ids)
        doc = {"method": run.name, "recorded": datetime.now(timezone.utc).isoformat(timespec="seconds"),
               "today": today.isoformat(), "tz": tz,
               "note": "Only the spike's own 'Calendar spike' tasks are kept; requests and status codes as sent.",
               "requests": [dict(x, response=s.any(x["response"])) for x in reqs]}
        if s.leaks(doc):
            sys.exit("fixture %s: scrub check failed, not written" % run.name)
        written.append(c.write_json(c.FIXTURES / ("%s.json" % run.name), doc))
    cmd_expected(None)
    written.append(c.FIXTURES / "expected.json")
    return written


def dates_table(run, record, tz):
    lines = ["| # | sent dueDate | sent zone | returned dueDate | returned startDate | timeZone | isAllDay | local date (rule) |",
             "|---|---|---|---|---|---|---|---|"]
    for t in record["tasks"]:
        got = run.tasks.get(t["id"]) or (t.get("created") or {})
        due, hhmm = td.task_local_due(got, tz) if got else (None, None)
        lines.append("| %d | %s | %s | %s | %s | %s | %s | %s %s |" % (
            t["n"], t["sent"].get("dueDate", ""), t["sent"].get("timeZone", ""), got.get("dueDate", ""),
            got.get("startDate", ""), got.get("timeZone", ""), got.get("isAllDay", ""), due or "", hhmm or ""))
    return "\n".join(lines)


def cmd_compare(args):
    env = c.load_env()
    bearer = c.token(env, "personal" if args.personal else "oauth")
    record = c.read_json(RECORD)
    if record:
        tz = args.tz or record["tz"]
    else:
        import make_test_list
        tz, _ = make_test_list.user_tz(bearer, args.tz)
        print("no test list yet: whole-account numbers only")
    today = td.today_in(tz)
    runs = [m_project_data(bearer, tz, today), m_filter(bearer, tz, today), m_filter(bearer, tz, today, False),
            m_undone(bearer, tz, today), m_search(bearer, tz, today), m_search(bearer, tz, today, False)]
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    for run in runs:
        for i, resp in enumerate(run.responses + getattr(getattr(run, "probe", None), "responses", [])):
            c.write_json(c.RAW / run.name / ("%s-%02d.json" % (stamp, i)), resp)

    out = ["# Endpoint comparison (Q-3, Q-4, Q-5)", "",
           "Run %s, user zone %s, today %s. Test tasks by number (spike plan §5, phase 3)."
           % (datetime.now(timezone.utc).isoformat(timespec="seconds"), tz, today), ""]
    if record:
        cls = {run.name: classify(run, record, tz, today) for run in runs}
        nums = [t["n"] for t in record["tasks"]]
        out.append("| Method | " + " | ".join(str(n) for n in nums) + " | right |")
        out.append("|---" * (len(nums) + 2) + "|")
        for run in runs:
            row = cls[run.name]
            right = sum(1 for n in nums if row[n].startswith("ok"))
            out.append("| %s | %s | %d/%d |" % (run.name, " | ".join(row[n] for n in nums), right, len(nums)))
        out.append("")
        out.append("Expected: " + ", ".join("%d=%s" % (t["n"], t["expect"] or "hidden") for t in record["tasks"]))
        out.append("")
    base = {i for i, t in runs[0].tasks.items() if td.shows(t, today, tz)}
    out += ["## Whole account (counts only)", "",
            "| Method | calls | bytes | ms | tasks returned | would show | not in project-data | in project-data but missing | notes |",
            "|---|---|---|---|---|---|---|---|---|"]
    for run in runs:
        shown = {i for i, t in run.tasks.items() if td.shows(t, today, tz)}
        out.append("| %s | %d | %d | %d | %d | %d | %d | %d | %s |" % (
            run.name, len(run.calls), run.nbytes, run.ms, len(run.tasks), len(shown),
            len(shown - base), len(base - shown), "; ".join(run.notes)))
    rate = {k: v for run in runs for x in run.calls for k, v in x["rate_headers"].items()}
    out += ["", "Rate-limit headers seen: %s" % (rate or "none"), ""]
    if record:
        out += ["## Dates as stored (Q-6), from project-data", "", dates_table(runs[0], record, tz), ""]
        t9 = next((t for t in record["tasks"] if t["n"] == 9), None)
        t8 = next((t for t in record["tasks"] if t["n"] == 8), None)
        if t9 and t9["id"] in runs[0].tasks:
            items = runs[0].tasks[t9["id"]].get("items") or []
            out.append("Task 9 items (Q-7): " + json.dumps([{"title": i.get("title"), "status": i.get("status")}
                                                             for i in items]))
        if t8 and t8["id"] in runs[0].tasks:
            g = runs[0].tasks[t8["id"]]
            out.append("Task 8 (Q-7): repeatFlag %r, repeatFrom %r, dueDate %s"
                       % (g.get("repeatFlag"), g.get("repeatFrom"), g.get("dueDate")))
    text = "\n".join(out) + "\n"
    (c.FINDINGS / "compare.md").write_text(text)
    print(text)
    if record and not args.no_fixtures:
        for p in write_fixtures(runs, record, tz, today):
            print("fixture:", p)


def cmd_errors(args):
    """Q-9: what 401 / 403 / 404 / bad input look like. Read-only."""
    env = c.load_env()
    bearer = c.token(env)
    cases = [
        ("bad token", "GET", "/open/v1/project", "not-a-real-token", None),
        ("unknown project", "GET", "/open/v1/project/000000000000000000000000/data", bearer, None),
        ("unknown task", "GET", "/open/v1/project/inbox/task/000000000000000000000000", bearer, None),
        ("undone > 14 days", "POST", "/open/v1/task/undone", bearer,
         {"startDate": "2026-12-01T00:00:00+0000", "endDate": "2026-12-31T23:59:59+0000"}),
        ("filter bad date", "POST", "/open/v1/task/filter", bearer, {"startDate": "yesterday"}),
    ]
    rows = []
    for label, method, path, tok, body in cases:
        r = c.api(method, path, tok, body=body)
        snippet = r.body[:300].decode("utf-8", "replace")
        if label in ("undone > 14 days", "filter bad date") and r.status == 200:
            snippet = "(list of %s tasks)" % (len(r.json()) if r.body else 0)
        rows.append({"case": label, "status": r.status, "content_type": r.headers.get("Content-Type"),
                     "www_authenticate": r.headers.get("WWW-Authenticate"),
                     "rate_headers": r.interesting_headers(), "body": snippet})
    if args.burst:
        sts = [c.api("GET", "/open/v1/project", bearer).status for _ in range(args.burst)]
        rows.append({"case": "burst of %d GET /open/v1/project" % args.burst,
                     "statuses": {s: sts.count(s) for s in set(sts)}})
    c.write_json(c.FINDINGS / "errors.json", rows)
    for row in rows:
        print(json.dumps(row))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", nargs="?", default="compare", choices=("compare", "errors", "expected"))
    ap.add_argument("--tz")
    ap.add_argument("--personal", action="store_true", help="use the personal API token instead")
    ap.add_argument("--no-fixtures", action="store_true")
    ap.add_argument("--burst", type=int, default=0, help="errors: N quick reads to look for a 429")
    args = ap.parse_args()
    {"errors": cmd_errors, "expected": cmd_expected}.get(args.cmd, cmd_compare)(args)


if __name__ == "__main__":
    main()
