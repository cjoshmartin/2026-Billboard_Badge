#!/usr/bin/env python3
"""Draw R1's golden cases on the badge, time them, and compare with the golden images.

    export BADGE_WHO=r1
    tools/badge.py lock --minutes 20
    tools/deploy.py                                   # this branch onto the board
    python firmware/badge/tests/r1_board.py [--out DIR] [CASE ...]   # default: the seven screens
    tools/badge.py unlock

For each case: a fresh interpreter for the first one (`tools/badge.py run`),
then `run --keep` draws it (timing imports, the display init and the draw
separately) and `fbdump --compare` diffs the framebuffers against
tests/golden/<case>.png. Nothing is sent to the panel (no refresh).
"""

import json
import os
import subprocess
import sys
import tempfile

TESTS = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(TESTS)))
BADGE = [sys.executable, os.path.join(REPO, "tools", "badge.py")]
sys.path.insert(0, TESTS)
import r1_golden  # noqa: E402

JOB = """
import gc, time, esp32
t0 = time.ticks_ms()
from lib.epd import display
t1 = time.ticks_ms()
from cal import screens
from cal.screens import draw, fonts, layout, month, ops, qr, status, todo
t2 = time.ticks_ms()
import json
call, args = json.loads(%r)
gc.collect()
t3 = time.ticks_ms()
def draw():
    if call == "calendar_changed":
        return screens.calendar(*args, footer="changed")
    if call == "calendar":
        return screens.calendar(*args, footer="updated")
    return getattr(screens, call)(*args)
h = draw()
t4 = time.ticks_ms()
t5 = time.ticks_ms()
h2 = draw()
t6 = time.ticks_ms()
gc.collect()
small = [r for r in esp32.idf_heap_info(esp32.HEAP_DATA) if r[0] < 1000000]
print("R1BOARD", h, h2 == h, "display_init_ms", time.ticks_diff(t1, t0), "import_ms", time.ticks_diff(t2, t1),
      "draw_ms", time.ticks_diff(t4, t3), "draw_again_ms", time.ticks_diff(t6, t5),
      "mem_free", gc.mem_free(), "internal_free", sum(r[1] for r in small),
      "internal_min", sum(r[3] for r in small))
"""


def main(argv):
    out_dir = tempfile.gettempdir()
    if "--out" in argv:
        i = argv.index("--out")
        out_dir = argv[i + 1]
        argv = argv[:i] + argv[i + 2:]
    names = argv
    cs = {c[0]: c for c in r1_golden.cases()}
    names = names or [c[0] for c in r1_golden.cases()[:7]]
    manifest = json.load(open(os.path.join(TESTS, "golden", "manifest.json")))
    first = True
    ok = True
    for name in names:
        _, call, args = cs[name]
        with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False) as f:
            f.write(JOB % json.dumps([call, args]))
            path = f.name
        cmd = BADGE + ["run", path] + ([] if first else ["--keep"])
        first = False
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        os.remove(path)
        line = [ln for ln in r.stdout.splitlines() if ln.startswith("R1BOARD")]
        if r.returncode or not line:
            print(name, "FAILED\n", r.stdout[-2000:], r.stderr[-2000:])
            return 1
        fields = line[0].split()
        same_hash = fields[1] == manifest[name]["hash"]
        png = os.path.join(out_dir, name + ".png")
        d = subprocess.run(BADGE + ["fbdump", png, "--compare", os.path.join(TESTS, "golden", name + ".png")],
                           capture_output=True, text=True, timeout=120)
        print(name, " ".join(fields[1:]), "hash_matches_golden", same_hash, "|", d.stdout.strip().splitlines()[-1:])
        ok = ok and same_hash and d.returncode == 0
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
