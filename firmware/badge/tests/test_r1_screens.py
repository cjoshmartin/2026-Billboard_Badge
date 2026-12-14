"""R1: the C-4 screens as ops: render hash, red rules, footer, battery, golden images."""

import json
import os
import sys

import pytest

from cal import screens
from cal.screens import fonts as F
from cal.screens import ops as O
from cal.screens import todo

TESTS = os.path.dirname(os.path.abspath(__file__))
GOLDEN = os.path.join(TESTS, "golden")
sys.path.insert(0, TESTS)
import r1_golden  # noqa: E402

DEC12 = (2026, 12, 12)


@pytest.fixture
def base(fixture):
    return DEC12, 720, fixture("tasks_dec2026")["tasks"], fixture("status_example")


def h(*args, **kw):
    kw.setdefault("footer", "updated")
    return O.render_hash(screens.calendar_ops(*args, **kw))


# ------------------------------------------------------------------ render hash

def test_hash_is_stable(base):
    a = h(*base)
    assert a == h(*base) and len(a) == 16 and int(a, 16) >= 0
    # input order doesn't matter: the screen sorts
    today, now, tasks, st = base
    assert h(today, now, list(reversed(tasks)), st) == a
    # the C-1 document works as well as the bare list
    assert h(today, now, {"v": 1, "fetched_at": 0, "tasks": tasks}, st) == a


def test_hash_changes_with_visible_inputs(base):
    today, now, tasks, st = base
    a = h(*base)
    renamed = [dict(t, title="Call Dad") if t["title"] == "Call Mom" else t for t in tasks]
    changes = {
        "date": h((2026, 12, 13), now, tasks, dict(st, updated_at=st["updated_at"] + 86400)),
        "row": h(today, now, renamed, st),
        "banner": h(today, now, tasks, dict(st, offline_since=st["updated_at"] - 18000)),
        "battery": h(today, now, tasks, dict(st, battery_pct=40)),
        "no battery": h(today, now, tasks, dict(st, battery_pct=None)),
        "footer now": h(today, 1080, tasks, dict(st, updated_at=st["updated_at"] + 6 * 3600)),
        "footer next": h(today, now, tasks, dict(st, next_wake="00:05")),
        "fewer tasks": h(today, now, tasks[1:], st),
    }
    for name, v in changes.items():
        assert v != a, name
    assert len(set(changes.values())) == len(changes)


def test_hash_ignores_what_isnt_drawn(base):
    today, now, tasks, st = base
    a = h(*base)
    # same battery level (82 and 80 are both 3 of 4 bars)
    assert h(today, now, tasks, dict(st, battery_pct=80)) == a
    # a task below "+ 6 more" renamed: not visible
    hidden = [dict(t, title="Something else") if t["title"] == "Wrap gifts" else t for t in tasks]
    assert h(today, now, hidden, st) == a
    # changed_at isn't drawn with the D-37 footer; the list name never is
    assert h(today, now, tasks, dict(st, changed_at=1)) == a
    assert h(today, now, [dict(t, list="Other") for t in tasks], st) == a


def test_hash_other_screens():
    a = O.render_hash(screens.wifi_setup_ops("Calendar-3F2", "48213907"))
    assert a == O.render_hash(screens.wifi_setup_ops("Calendar-3F2", "48213907"))
    assert a != O.render_hash(screens.wifi_setup_ops("Calendar-3F2", "48213908"))
    assert a != O.render_hash(screens.wifi_setup_ops("Calendar-3F2", "48213907", "Couldn't join X"))
    b = O.render_hash(screens.low_battery_ops((2026, 12, 12, 12, 0), 6))
    assert b != O.render_hash(screens.low_battery_ops((2026, 12, 12, 18, 0), 6))


def test_serialize_is_python_neutral():
    s = O.serialize([("text", 1, 2, "a'b\"c •", (14, 1), 1, ""), ("box", 0, 0, 1, 1, 2, "today")])
    assert s == "r1.1:((4'text,1,2,7'a'b\"c •,(14,1,),1,0',),(3'box,0,0,1,1,2,5'today,),)"


# ------------------------------------------------------------------ footer, banner, battery

def test_footer_mode_default():
    saved = screens.FOOTER
    try:
        screens.FOOTER = "changed"
        assert screens.footer_mode() == "changed"
        screens.FOOTER = None
        assert screens.footer_mode() in ("updated", "changed")
    finally:
        screens.FOOTER = saved


def test_footer_and_banner(base, fixture):
    today, now, tasks, st = base
    assert todo.footer_text(today, now, st) == "Updated 12:00 PM " + F.DOT + " Next 6:00 PM"
    assert todo.footer_text(today, now, st, "changed") == "Changed 7:00 AM"
    off = fixture("status_offline")
    assert todo.offline_text(today, now, off) == "OFFLINE " + F.DOT + " list from 7:00 AM"
    # a list from yesterday evening, and from last week
    y = dict(off, offline_since=st["updated_at"] - 17 * 3600)
    assert todo.offline_text(today, now, y) == "OFFLINE " + F.DOT + " list from Fri 7:00 PM"
    w = dict(off, offline_since=st["updated_at"] - 9 * 86400)
    assert todo.offline_text(today, now, w) == "OFFLINE " + F.DOT + " list from Dec 3"


def test_local_offset_rounds_to_15_min():
    # 12:00 local on 12 Dec with updated_at 17:00:41 UTC -> UTC-5
    assert todo.local_offset(DEC12, 720, 1797094800 + 41) == -5 * 3600
    # 12:00 in Kolkata is 06:30 UTC -> UTC+5:30
    assert todo.local_offset(DEC12, 720, 1797033600 + 6 * 3600 + 1800 + 7) == 5 * 3600 + 1800


@pytest.mark.parametrize("pct,level", [(None, None), (0, 0), (5, 0), (12, 0), (13, 1), (37, 1), (38, 2),
                                       (62, 2), (63, 3), (87, 3), (88, 4), (100, 4)])
def test_battery_five_levels(pct, level):
    assert todo.battery_level(pct) == level


def test_footer_box_is_fixed(base):
    """Everything that changes between wakes of the same day with the same list
    (the footer's text, the battery) stays inside todo.FOOTER_BOX."""
    today, now, tasks, st = base
    a = set(screens.calendar_ops(*base, footer="updated"))
    b = set(screens.calendar_ops(today, 1080, tasks, dict(st, updated_at=st["updated_at"] + 21600,
                                                            next_wake="00:05", battery_pct=30), footer="updated"))
    fx, fy, fw, fh = todo.FOOTER_BOX
    for op in a ^ b:
        x, y, w, hh = O.bbox(op)
        assert fx <= x and x + w <= fx + fw and fy <= y and y + hh <= fy + fh, op


# ------------------------------------------------------------------ red only where D-7 says

ALLOWED_RED = {"today", "overdue", "priority", "offline", "notice", "draft", "battery_low",
               "demo", "event"}  # D1: the demo-mode footer tag (D-54)


def _red_ops(ops):
    return [op for op in ops if op[0] != "qr" and O.color_of(op) == O.RED]


def test_red_ops_have_a_reason():
    for name, call, args in r1_golden.cases():
        for op in _red_ops(r1_golden.ops_for(call, args)):
            assert op[-1] in ALLOWED_RED, (name, op)
        # and nothing with a reason is drawn black by mistake
        for op in r1_golden.ops_for(call, args):
            if op[-1] in ("overdue", "priority", "offline", "notice", "draft", "battery_low", "demo", "event"):
                assert O.color_of(op) in (O.RED, O.WHITE), (name, op)


def test_calendar_red_reasons(base, fixture):
    ops = screens.calendar_ops(*base)
    why = sorted(set(op[-1] for op in _red_ops(ops)))
    assert why == ["overdue", "priority", "today"]
    ops = screens.calendar_ops(DEC12, 720, fixture("tasks_dec2026")["tasks"], fixture("status_offline"))
    assert "offline" in set(op[-1] for op in _red_ops(ops))


# ------------------------------------------------------------------ golden images

def _golden(name):
    from PIL import Image

    return Image.open(os.path.join(GOLDEN, name + ".png")).convert("RGB")


def _red_mask_ok(name, ops):
    """Every red pixel of the golden image lies inside an op that's allowed to be red;
    returns red pixel counts per reason."""
    img = _golden(name)
    px = img.load()
    boxes = [(O.bbox(op), op[-1]) for op in _red_ops(ops)]
    counts = {}
    stray = 0
    for y in range(img.height):
        for x in range(img.width):
            if px[x, y] == (255, 0, 0):
                for (bx, by, bw, bh), why in boxes:
                    if bx - 1 <= x < bx + bw + 1 and by - 1 <= y < by + bh + 1:
                        counts[why] = counts.get(why, 0) + 1
                        break
                else:
                    stray += 1
    return counts, stray


@pytest.mark.parametrize("name,call,args", r1_golden.cases(), ids=[c[0] for c in r1_golden.cases()])
def test_golden_red_only_in_allowed_regions(name, call, args):
    pytest.importorskip("PIL")
    counts, stray = _red_mask_ok(name, r1_golden.ops_for(call, args))
    assert stray == 0, "%s: %d red pixels outside the allowed regions" % (name, stray)
    want = {
        "screen-01-calendar": {"today", "overdue", "priority"},
        "screen-02-calendar-offline": {"today", "overdue", "priority", "offline"},
        "screen-03-wifi-setup": set(),
        "screen-04-wifi-setup-fallback": {"notice"},
        "screen-05-connect-ticktick": set(),
        "screen-06-low-battery": {"battery_low"},
        "screen-07-calendar-light-month": {"today", "overdue", "priority"},
    }.get(name)
    if want is not None:
        assert set(counts) == want, counts


def test_golden_manifest_matches_the_code():
    """Flags a changed image: the ops (so the pixels) of a case changed since the
    golden images were made. Re-run `python firmware/badge/tests/r1_golden.py`,
    look at the new PNGs in tests/golden/, and commit them."""
    with open(os.path.join(GOLDEN, "manifest.json")) as f:
        manifest = json.load(f)
    cs = r1_golden.cases()
    assert sorted(manifest) == sorted(c[0] for c in cs)
    for name, call, args in cs:
        assert manifest[name]["hash"] == O.render_hash(r1_golden.ops_for(call, args)), \
            "%s changed: re-render the golden images (tests/r1_golden.py) and review them" % name
        img = _golden(name)
        assert img.size == (960, 672)


@pytest.mark.skipif(not r1_golden._lv_micropython(), reason="no lv_micropython simulator")
def test_golden_images_match_the_simulator():
    """The real drawing code, run in the simulator, still makes the committed images."""
    pytest.importorskip("PIL")
    import subprocess

    r = subprocess.run([sys.executable, os.path.join(TESTS, "r1_golden.py"), "--check"],
                       capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, r.stdout + r.stderr
