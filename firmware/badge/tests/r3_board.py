#!/usr/bin/env python3
"""R3 on the badge: font loading time, and drawing with the font files missing.

    export BADGE_WHO=r3
    tools/badge.py lock --minutes 20
    tools/deploy.py --no-reset                    # this branch (fonts go to /data/fonts/)
    python firmware/badge/tests/r3_board.py        # then r1_board.py for the golden compare
    tools/badge.py unlock

1. A fresh interpreter: time `fonts.preload()` (reading the four .bin files
   and binfont_create_from_buffer), then the first draw of the main screen.
2. Another fresh interpreter with fonts.FONT_DIR pointed at a folder that
   doesn't exist: the main screen and the setup screen still draw (built-in
   16 px fallback), and say which fonts fell back.
Nothing is sent to the panel.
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

LOAD = """
import gc, time, json, os
from lib.epd import display
from cal import screens
from cal.screens import fonts as F, draw
args = json.loads(%r)
sizes = {}
for k, name in F.FILES.items():
    sizes[name] = os.stat(F.FONT_DIR + name)[6]
gc.collect()
t0 = time.ticks_ms()
F.preload()
t1 = time.ticks_ms()
h = screens.calendar(*args, footer="changed")
t2 = time.ticks_ms()
gc.collect()
print("R3LOAD", json.dumps({"preload_ms": time.ticks_diff(t1, t0), "draw_ms": time.ticks_diff(t2, t1),
      "loaded": sorted(str(k) for k, v in F._loaded.items() if v is not None), "bytes": sizes,
      "mem_free": gc.mem_free(), "hash": h}))
"""

FALLBACK = """
import time, json
from lib.epd import display
from cal.screens import fonts as F
F.FONT_DIR = "/data/no-such-fonts/"
from cal import screens
args = json.loads(%r)
t0 = time.ticks_ms()
h = screens.calendar(*args, footer="changed")
h2 = screens.wifi_setup("Calendar-3F2", "48213907", "Couldn't join Martin-Home on 3 wakes in a row")
t1 = time.ticks_ms()
print("R3FALLBACK", json.dumps({"ms": time.ticks_diff(t1, t0), "hashes": [h, h2],
      "fell_back": sorted(str(k) for k, v in F._loaded.items() if v is None)}))
"""


def run(job, tag):
    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False) as f:
        f.write(job)
        path = f.name
    try:
        r = subprocess.run(BADGE + ["run", path], capture_output=True, text=True, timeout=300)
    finally:
        os.remove(path)
    line = [ln for ln in r.stdout.splitlines() if ln.startswith(tag)]
    if r.returncode or not line:
        print(tag, "FAILED\n", r.stdout[-2000:], r.stderr[-2000:])
        return None
    print(line[0])
    return json.loads(line[0].split(" ", 1)[1])


def main():
    cs = {c[0]: c for c in r1_golden.cases()}
    args = json.dumps(cs["screen-01-calendar"][2])
    a = run(LOAD % args, "R3LOAD")
    b = run(FALLBACK % args, "R3FALLBACK")
    ok = bool(a and b and len(a["loaded"]) == 4 and len(b["fell_back"]) == 4)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
