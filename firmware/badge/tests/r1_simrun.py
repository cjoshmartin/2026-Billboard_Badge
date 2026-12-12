"""Run a job script in the badge simulator, headless (R1). MicroPython, not pytest.

    $LV_MICROPYTHON -X heapsize=96M firmware/badge/tests/r1_simrun.py \
        firmware/sim/sim.py JOB.py [ARGS...]

Loads firmware/sim/sim.py's hardware fakes without its window, REPL or wake
cycle, mounts firmware/badge at / and firmware/sim/data at /data as the sim
does, then runs JOB.py (a host path) with `display`, `lv` and `ARGS` defined.
Set SDL_VIDEODRIVER=dummy. Used by tests/r1_golden.py and
tests/r1_make_metrics.py.
"""

import sys

_sim = sys.argv[1]
_job = sys.argv[2]
ARGS = sys.argv[3:]
_job_src = open(_job).read()  # before / is remounted

while sys.argv:
    sys.argv.pop()
sys.argv.extend([_sim, "--no-repl", "--sao-port", "0"])

_src = open(_sim).read()
_src = _src[: _src.rfind("\nrun()")] + "\n"  # everything but the final run()
_g = {"__name__": "sim"}
exec(_src, _g)
del _src
_g["_setup_filesystem"]()
_g["_import_as_esp32"]("lib.led_bar")

import lvgl as lv  # noqa: E402

from lib.epd import display  # noqa: E402

exec(_job_src, {"display": display, "lv": lv, "ARGS": ARGS, "__name__": "__job__"})
