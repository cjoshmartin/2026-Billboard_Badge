#!/usr/bin/env python3
"""Every check `make check` runs, in order. Ends with CASE OK, or the list of failures.

Run it through the Makefile (which renders the STLs it needs into build/ first):
    make check
Each entry runs one tool and says whether that tool should pass or fail. The bad fixtures are
expected to FAIL: a check that passes on its bad fixture is itself broken, and that is reported.
"""
from __future__ import annotations

import pathlib
import subprocess
import sys

import trimesh

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from slice_bambu import find_app  # noqa: E402

CASE = pathlib.Path(__file__).resolve().parents[1]
B = "build"
T = "tools"
OLD = "../back_cover/billboard_back_cover.stl"
HINGE_CLEARS = ["0.25", "0.30", "0.35", "0.40"]
DT_GAPS = ["0.15", "0.20", "0.25"]
HINGE_R = "3.0"   # hinge.scad hinge_r: the axis height


def open_box(path: pathlib.Path) -> None:
    """Bad fixture for check_mesh: a box with one face missing."""
    box = trimesh.creation.box([10, 10, 10])
    box.update_faces(list(range(2, len(box.faces))))
    box.export(path)


def checks(py: str, slicer: bool):
    c = []
    # --- 1. the tools themselves, on the trivial part and on their bad fixtures
    c += [
        ("trivial part: mesh", [py, f"{T}/check_mesh.py", f"{B}/trivial.stl"], True),
        ("trivial part: print", [py, f"{T}/check_print.py", "--drop", f"{B}/trivial.stl"], True),
        ("trivial part: fit", [py, f"{T}/check_fit.py", f"{B}/trivial.stl"], True),
        ("stand: good fixture", [py, f"{T}/check_stand.py", f"{T}/fixtures/stand_ok.json"], True),
        ("bad fixture: open mesh", [py, f"{T}/check_mesh.py", f"{B}/open_box.stl"], False),
        ("bad fixture: box in the bezel", [py, f"{T}/check_fit.py", f"{B}/fit_overlap.stl"], False),
        ("bad fixture: oversized part", [py, f"{T}/check_print.py", f"{B}/oversized.stl"], False),
        ("bad fixture: 0.4 mm wall", [py, f"{T}/check_print.py", f"{B}/thin.stl"], False),
        ("bad fixture: stand that tips", [py, f"{T}/check_stand.py", f"{T}/fixtures/stand_tips.json"], False),
        ("bad fixture: tongue with no gap", dock(py, f"{B}/dt_case_nogap.stl", "0.20"), False),
        ("bad fixture: fused hinge", hinge(py, "fused", "0.30"), False),
    ]
    # --- 2. the old cover against the reference parts: it was fit-tested, so it must pass
    c += [
        ("old cover vs reference parts", [py, f"{T}/check_fit.py", OLD], True),
        ("old cover: mesh", [py, f"{T}/check_mesh.py", OLD], True),
        # Bed and volume only: its snap-lip ramps are 0.4 mm at the tip by design (see README).
        ("old cover: bed and volume", [py, f"{T}/check_print.py", "--drop", "--min-wall", "0",
                                       "--compare-cm3", "119", OLD], True),
    ]
    # --- 3. the E0 coupons
    c += [
        ("coupons: mesh (14 bodies)", [py, f"{T}/check_mesh.py", "--bodies", "14", "stl/coupons.stl"], True),
        # Walls are measured without the engraved numbers: the islands inside the digits are only
        # 0.4 mm tall and would count as thin walls. With them, only the bed fit and volume count.
        ("coupons: walls (no labels)", [py, f"{T}/check_print.py", f"{B}/coupons_nolabels.stl"], True),
        ("coupons: print", [py, f"{T}/check_print.py", "--min-wall", "0", "stl/coupons.stl"], True),
    ]
    c += [(f"hinge coupon {h}", hinge(py, h, h), True) for h in HINGE_CLEARS]
    c += [(f"dovetail coupon {g}", dock(py, f"{B}/dt_case_{g}.stl", g), True) for g in DT_GAPS]
    if slicer:
        c += [("coupons: slice on the A1, no supports, < 45 min",
               [py, f"{T}/slice_bambu.py", "--printer", "A1", "--max-minutes", "45", "stl/coupons.stl"], True)]
    return c


def hinge(py, name, clear):
    return [py, f"{T}/check_hinge.py", "--back", f"{B}/hinge_back_{name}.stl", "--leg", f"{B}/hinge_leg_{name}.stl",
            "--axis-z", HINGE_R, "--clear", clear, "--stop", "40"]


def dock(py, case_stl, gap):
    # coupons.scad: groove 40 mm long, lead-in 0.6, taper from 32 to 35, snug zone 35..40;
    # the tongue (y 10..40) has a 0.6 chamfer on its top end, so the last snug section is at 39.
    return [py, f"{T}/check_dock.py", "--case", case_stl, "--dock", f"{B}/dt_dock.stl",
            "--face-z", "0", "--tongue-dir", "1", "--gap", gap, "--gap-at", "15", "--gap-at", "30",
            "--snug", "0.05", "--snug-at", "36", "--snug-at", "39", "--sweep", "30"]


def main() -> int:
    py = sys.executable
    (CASE / B).mkdir(exist_ok=True)
    open_box(CASE / B / "open_box.stl")
    slicer = find_app() is not None
    failures = []
    for name, cmd, should_pass in checks(py, slicer):
        print(f"\n### {name}  (expect {'PASS' if should_pass else 'FAIL'})", flush=True)
        proc = subprocess.run(cmd, cwd=CASE, capture_output=True, text=True)
        print(proc.stdout, end="")
        print(proc.stderr, end="", file=sys.stderr)
        rc = proc.returncode
        passed = rc == 0
        if rc not in (0, 1) or "Traceback (most recent call last)" in proc.stderr:
            failures.append(f"{name} (tool error, exit {rc})")
        elif passed != should_pass:
            failures.append(name + ("" if should_pass else " (bad fixture was NOT rejected)"))
    if not slicer:
        print("\n(slice skipped: Bambu Studio not installed)")
    print("\n" + "=" * 60)
    if failures:
        print("CASE PROBLEMS:")
        for f in failures:
            print("  -", f)
        return 1
    print("CASE OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
