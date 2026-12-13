#!/usr/bin/env python3
"""Scrub TickTick responses before they become committed fixtures (spike plan §2).

Anything outside the spike's own ``Calendar spike`` list (and the one optional
Inbox test task) is made anonymous:

* task titles -> ``Task N``; content, desc -> ""; checklist item titles -> ``Item N``;
  tags -> ``["tag"]``; ``assigneeUsername`` removed
* list (project) names -> ``List N``; column names -> ``Column N``; group names -> ``Group N``
* ids -> stable fake 24-hex ids (keyed with a per-run random key)
* ``inbox<digits>`` (the Inbox id holds the account number) -> ``inbox``

Dates, zones, priority, status, kind, sortOrder and repeatFlag are kept: they
are what the fixtures are for. ``leaks()`` checks the result for any original
text. CLI: ``scrub.py IN.json OUT.json --keep-project ID [--keep-task ID ...]``.
"""

import argparse
import copy
import hashlib
import hmac
import json
import re
import secrets
import sys

INBOX_RE = re.compile(r"^inbox\d+$")
HEX24 = re.compile(r"^[0-9a-f]{24}$")
TEXT_FIELDS_TASK = ("title", "content", "desc")


class Scrubber:
    def __init__(self, keep_projects=(), keep_tasks=()):
        self.keep_projects = set(keep_projects)
        self.keep_tasks = set(keep_tasks)
        self.key = secrets.token_bytes(16)
        self.n = {"task": 0, "item": 0, "list": 0, "column": 0, "group": 0}
        self.names = {}
        self.secret_text = set()  # every original string replaced, for leaks()

    def _fake_id(self, real):
        if not isinstance(real, str) or not real:
            return real
        if INBOX_RE.match(real):
            return "inbox"
        if real in self.keep_projects or real in self.keep_tasks:
            return real
        return hmac.new(self.key, real.encode(), hashlib.sha256).hexdigest()[:24]

    def _label(self, kind, real_id):
        k = (kind, real_id)
        if k not in self.names:
            self.n[kind] += 1
            self.names[k] = "%s %d" % (kind.capitalize() if kind != "list" else "List", self.n[kind])
        return self.names[k]

    def _remember(self, *vals):
        for v in vals:
            if isinstance(v, str) and len(v.strip()) >= 3:
                self.secret_text.add(v.strip())

    def _is_kept_task(self, t):
        return t.get("id") in self.keep_tasks or t.get("projectId") in self.keep_projects

    def task(self, t):
        t = dict(t)
        if self._is_kept_task(t):
            if isinstance(t.get("projectId"), str) and INBOX_RE.match(t["projectId"]):
                t["projectId"] = "inbox"
            t.pop("assigneeUsername", None)
            return t
        self._remember(*(t.get(f) for f in TEXT_FIELDS_TASK))
        self._remember(*(t.get("tags") or []))
        self._remember(t.get("assigneeUsername"))
        t["title"] = self._label("task", t.get("id"))
        for f in ("content", "desc"):
            if f in t:
                t[f] = ""
        if t.get("tags"):
            t["tags"] = ["tag"]
        t.pop("assigneeUsername", None)
        items = []
        for it in t.get("items") or []:
            it = dict(it)
            self._remember(it.get("title"))
            it["title"] = self._label("item", it.get("id"))
            it["id"] = self._fake_id(it.get("id"))
            items.append(it)
        if "items" in t:
            t["items"] = items
        for f in ("id", "projectId", "parentId", "columnId"):
            if f in t:
                t[f] = self._fake_id(t[f])
        return t

    def project(self, p):
        p = dict(p)
        if p.get("id") in self.keep_projects:
            return p
        if isinstance(p.get("id"), str) and INBOX_RE.match(p["id"]):
            p["id"] = "inbox"  # "Inbox" is TickTick's fixed name; only the id is personal
            return p
        self._remember(p.get("name"))
        p["name"] = self._label("list", p.get("id"))
        for f in ("id", "groupId"):
            if f in p:
                p[f] = self._fake_id(p[f])
        return p

    def column(self, col):
        col = dict(col)
        if col.get("projectId") in self.keep_projects:
            return col
        self._remember(col.get("name"))
        col["name"] = self._label("column", col.get("id"))
        for f in ("id", "projectId"):
            if f in col:
                col[f] = self._fake_id(col[f])
        return col

    def any(self, obj):
        """Scrub a response of any known shape (task list, ProjectData, projects)."""
        if isinstance(obj, list):
            return [self.any(x) for x in obj]
        if not isinstance(obj, dict):
            return obj
        if "tasks" in obj or "project" in obj or "columns" in obj:  # ProjectData
            out = dict(obj)
            if isinstance(obj.get("project"), dict):
                out["project"] = self.project(obj["project"])
            if isinstance(obj.get("tasks"), list):
                out["tasks"] = [self.task(t) for t in obj["tasks"]]
            if isinstance(obj.get("columns"), list):
                out["columns"] = [self.column(x) for x in obj["columns"]]
            return out
        if "projectId" in obj and ("title" in obj or "status" in obj):
            return self.task(obj)
        if "name" in obj and "id" in obj:
            return self.project(obj)
        return copy.deepcopy(obj)

    def leaks(self, scrubbed):
        """Original strings still present (kept spike tasks are never recorded,
        so they don't count). Errs on the side of refusing."""
        text = json.dumps(scrubbed, ensure_ascii=False)
        found = [s for s in self.secret_text if s in text]
        found += re.findall(r"inbox\d{3,}", text)
        return found


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("inp")
    ap.add_argument("out")
    ap.add_argument("--keep-project", action="append", default=[])
    ap.add_argument("--keep-task", action="append", default=[])
    a = ap.parse_args()
    s = Scrubber(a.keep_project, a.keep_task)
    with open(a.inp) as f:
        out = s.any(json.load(f))
    bad = s.leaks(out)
    if bad:
        sys.exit("refusing to write: %d original strings still present" % len(bad))
    with open(a.out, "w") as f:
        json.dump(out, f, indent=1, ensure_ascii=False)
        f.write("\n")
    print("scrubbed -> %s (%d tasks renamed, %d lists renamed)" % (a.out, s.n["task"], s.n["list"]))


if __name__ == "__main__":
    main()
