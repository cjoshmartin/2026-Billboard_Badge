#!/usr/bin/env python3
"""Regenerates the P0 fixtures in this folder (run once by P0, 2026-12-12).

The fixtures are FROZEN with the contracts: after P0 only Josh changes them.
This script is kept so it's clear where every value came from. The main
fixture is the 15 tasks of docs/design/tools/make_mockups.py.

    python3 firmware/badge/tests/fixtures/make_fixtures.py
"""

import hashlib
import json
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(os.path.dirname(HERE)))  # firmware/badge

from cal import contracts as C  # noqa: E402
from cal.source_demo import days_from_civil  # noqa: E402


def epoch(y, m, d, hh=0, mm=0):
    return days_from_civil(y, m, d) * 86400 + hh * 3600 + mm * 60


def tid(*parts):
    return hashlib.sha1("|".join(str(p) for p in parts).encode()).hexdigest()[:24]


def task(title, due, time=None, priority=0, lst="Inbox", items=(), salt=""):
    return {"id": tid(title, due, salt), "title": title, "due": due, "time": time,
            "priority": priority, "list": lst, "items": list(items)}


def save(name, doc):
    with open(os.path.join(HERE, name), "w") as f:
        json.dump(doc, f, indent=1, ensure_ascii=False)
        f.write("\n")


# Saturday 12 December 2026, the 12:00 PM wake (America/New_York = 17:00 UTC)
DEC = epoch(2026, 12, 12, 17, 0)

MOCKUP = [  # (due, time, title, priority, list) as in make_mockups.py TASKS
    ("2026-11-28", None, "Renew car registration", 5, "Errands"),
    ("2026-12-09", None, "Return library books", 0, "Errands"),
    ("2026-12-10", None, "Email landlord about heater", 3, "Home"),
    ("2026-12-12", "15:30", "Pick up dry cleaning", 0, "Errands"),
    ("2026-12-12", None, "Order SAO parts", 5, "Projects"),
    ("2026-12-12", None, "Call Mom", 0, "Personal"),
    ("2026-12-13", None, "Meal prep for the week", 0, "Home"),
    ("2026-12-14", "09:00", "Dentist", 0, "Personal"),
    ("2026-12-14", None, "Ship calendar PR", 3, "Projects"),
    ("2026-12-16", "12:30", "Team holiday lunch", 0, "Work"),
    ("2026-12-18", None, "Pay credit card", 5, "Finance"),
    ("2026-12-22", None, "Wrap gifts", 0, "Personal"),
    ("2026-12-24", "18:00", "Christmas Eve dinner", 0, "Personal"),
    ("2026-12-27", None, "Clean out the garage", 0, "Home"),
    ("2026-12-31", None, "Plan 2027 goals", 1, "Inbox"),
]
SUBTASKS = {"Ship calendar PR": ["Write the tests", "Update the README"]}


def mockup_tasks(only=None):
    return [task(t, d, tm, p, lst, SUBTASKS.get(t, ())) for d, tm, t, p, lst in MOCKUP
            if only is None or t in only]


def main():
    docs = {}
    docs["tasks_dec2026.json"] = C.make_tasks_doc(mockup_tasks(), DEC)

    docs["tasks_empty.json"] = C.make_tasks_doc([], DEC)

    # screen-07: a light month shows the ANYTIME group (D-26)
    light = mockup_tasks(("Return library books", "Pick up dry cleaning", "Call Mom",
                          "Ship calendar PR", "Pay credit card"))
    light += [task(t, None, lst="Inbox") for t in ("Fix the bike light", "Read Snow Crash", "Book a haircut")]
    docs["tasks_light_month.json"] = C.make_tasks_doc(light, DEC)

    # 60 tasks: far more than fit, with overdue, timed, high priority, checklists, undated
    rnd = random.Random(2026)
    verbs = ["Call", "Email", "Buy", "Fix", "Book", "Clean", "Return", "Order", "Plan", "Review",
             "Pay", "Pick up", "Schedule", "Write", "Print"]
    nouns = ["the plumber", "batteries", "the gutter", "a haircut", "the car", "the tax form",
             "groceries", "the badge case", "the PCB order", "photos", "the bike", "the router",
             "the dentist", "the rent", "the solder fume fan"]
    lists = ["Inbox", "Errands", "Home", "Work", "Projects", "Personal", "Finance"]
    over = []
    for i in range(60):
        title = "%s %s" % (verbs[i % len(verbs)], nouns[(i * 7) % len(nouns)])
        if i < 55:
            day = rnd.randint(-20, 19)  # 22 Nov .. 31 Dec
            y, m, d = (2026, 12, 12 + day) if 12 + day >= 1 else (2026, 11, 30 + 12 + day)
            due = C.format_date(y, m, d)
            tm = "%02d:%02d" % (rnd.randint(7, 20), rnd.choice((0, 15, 30, 45))) if rnd.random() < 0.3 else None
        else:
            due, tm = None, None
        prio = rnd.choice((0, 0, 0, 1, 3, 5))
        items = ["Step %d" % (k + 1) for k in range(rnd.choice((0, 0, 0, 1, 2, 3)))]
        over.append(task(title, due, tm, prio, rnd.choice(lists), items, salt=i))
    docs["tasks_overflow.json"] = C.make_tasks_doc(over, DEC)

    # Titles that don't fit: long, one long word, many and long checklist items,
    # accents and emoji (the built-in Montserrat has ASCII only), a long list name
    longs = [
        task("Renew the car registration at the DMV before the sticker runs out and bring "
             "the insurance card, the inspection report and a second form of ID", "2026-11-30", None, 5, "Errands"),
        task("Supercalifragilisticexpialidociousantidisestablishmentarianismfloccinaucinihilipilification",
             "2026-12-12", "08:15", 0, "Inbox"),
        task("Pack for the trip", "2026-12-12", None, 3, "Personal",
             ["Passport, boarding passes, and the printed hotel confirmation for the first night",
              "Chargers", "Adapters", "Medicine", "Snacks", "Headphones", "Book", "Umbrella"]),
        task("Café ☕ with Zoë and José 🎉 — bring the crème brûlée", "2026-12-13", "10:00", 0, "Personal"),
        task("Order 1000 × 0603 10 kΩ resistors (±1 %) and the µF caps", "2026-12-15", None, 1, "Projects"),
        task("Team holiday lunch at the place on 5th Avenue with the very long name", "2026-12-16", "12:30", 0,
             "Work stuff that has a really long project name in TickTick"),
        task("A", "2026-12-17", None, 0, "Inbox"),
        task("Call the bank about the duplicate charge on the card statement from last month", "2026-12-18",
             "23:59", 5, "Finance"),
        task("An undated task with a title long enough that it has to be cut off with dots at the end", None,
             None, 0, "Inbox"),
    ]
    docs["tasks_long_titles.json"] = C.make_tasks_doc(longs, DEC)

    # August 2027 needs six rows with a Monday start (1 Aug is a Sunday, 31 Aug a Tuesday)
    AUG = epoch(2027, 8, 14, 16, 0)  # Saturday 14 Aug 2027, 12:00 PM EDT
    aug = [
        task("Book the summer trip", "2027-07-29", None, 5, "Personal"),
        task("Water the plants", "2027-08-01", None, 0, "Home"),
        task("Pay rent", "2027-08-02", None, 5, "Finance"),
        task("Dentist", "2027-08-09", "09:00", 0, "Personal"),
        task("Pick up the PCBs", "2027-08-14", "16:00", 0, "Projects"),
        task("Solder the badge", "2027-08-14", None, 3, "Projects"),
        task("Hackaday meetup", "2027-08-19", "19:00", 0, "Projects"),
        task("Mow the lawn", "2027-08-22", None, 0, "Home"),
        task("Renew passport", "2027-08-27", None, 1, "Errands"),
        task("Back-to-school shopping", "2027-08-30", None, 0, "Errands"),
        task("End-of-month review", "2027-08-31", "17:00", 3, "Work"),
    ]
    docs["tasks_month_6_rows.json"] = C.make_tasks_doc(aug, AUG)

    docs["config_default.json"] = dict(C.CONFIG_DEFAULTS)

    # C-3 with made-up values, for W1's and log masking tests. Not real secrets.
    docs["secrets_example.json"] = {"v": 1, "wifi": [{"ssid": "ExampleNet", "psk": "example-psk-not-real"}],
                                    "ap_password": "48213907", "ticktick": {}}

    # C-4 status dicts for the main screen (screen-01) and the offline one (screen-02)
    docs["status_example.json"] = {"offline_since": None, "battery_pct": 82, "updated_at": DEC,
                                   "next_wake": "18:00", "changed_at": DEC - 5 * 3600}
    docs["status_offline.json"] = {"offline_since": epoch(2026, 12, 12, 12, 0), "battery_pct": 64,
                                   "updated_at": DEC, "next_wake": "18:00",
                                   "changed_at": epoch(2026, 12, 12, 12, 0)}

    for name, doc in docs.items():
        if name.startswith("tasks_"):
            C.validate_tasks(doc)
        save(name, doc)
        print("wrote", name)


if __name__ == "__main__":
    main()
