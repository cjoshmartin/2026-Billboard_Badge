#!/usr/bin/env python3
"""Run R2 spike steps on the badge: python firmware/badge/tests/r2_spike_run.py STEP [STEP ...]

The first step given runs in a fresh interpreter, the rest with --keep. After
run4, run12 and run30 the framebuffers (the intended image) are saved with
fbdump to --out DIR (default: a temp dir). Needs the board lock (BADGE_WHO).
"""

import os
import subprocess
import sys
import tempfile

TESTS = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(TESTS)))
BADGE = [sys.executable, os.path.join(REPO, "tools", "badge.py")]


def main(argv):
    out = tempfile.gettempdir()
    if "--out" in argv:
        i = argv.index("--out")
        out = argv[i + 1]
        argv = argv[:i] + argv[i + 2:]
    keep = "--keep" in argv
    steps = [a for a in argv if a != "--keep"]
    src = open(os.path.join(TESTS, "r2_spike.py")).read()
    for n, step in enumerate(steps):
        with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False) as f:
            f.write(src + "\n%s()\n" % step)
            path = f.name
        cmd = BADGE + ["run", path, "--timeout", "180"] + (["--keep"] if n or keep else [])
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=3600)
        os.remove(path)
        for line in r.stdout.splitlines():
            if line.startswith("R2"):
                print(line, flush=True)
        if r.returncode:
            print(step, "FAILED\n", r.stdout[-3000:], r.stderr[-2000:])
            return 1
        if step.startswith("run"):
            png = os.path.join(out, "r2-after-%s.png" % step)
            d = subprocess.run(BADGE + ["fbdump", png, "--raw", png[:-4] + ".bin"], capture_output=True, text=True, timeout=120)
            print("fbdump", png, d.stdout.strip().splitlines()[-1:] if d.stdout else d.stderr[-300:], flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
