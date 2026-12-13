#!/usr/bin/env python3
"""The two top-edge levers (case plan §2.1, E-D23, E-D24): each presses its switch at the end of its
travel and lets it go when released.

    python tools/check_levers.py --info build/case_info.json --rest build/levers.stl \
        --pressed build/levers_pressed.stl --fixed build/fixed.stl

All meshes in the badge frame. --rest is the levers as printed; --pressed is the levers turned about
their pivot to the end of their travel (calendar_case.scad, case_part="levers_pressed"); --fixed is
the case without its levers and leg. The switches are the tact-switch blocks in reference/pcb.stl.
Each lever is one body of --rest / --pressed (the one under its switch). It joins the case only at
its neck (the flexure, the "neck" box in --info), which is left out of the case overlaps.
For each lever (from the LEVER lines in --info):
  rest_clear       at rest the lever touches nothing: the PCB and its parts, the case, every other part
  rest_gap         ... and its nub sits nub_gap under the plunger (+/- 0.05): it lets the switch go
  pressed_switch   at the end of travel the lever reaches into ITS switch's block by sw_travel (+/- 0.05)
  pressed_only     ... and into nothing else (other switches, the PCB, the case)
Reports the pad's travel and the lever ratio (switch travel per pad travel). Exit 0 = pass.
"""
from __future__ import annotations

import argparse
import json
import math
import pathlib
import sys

import manifold3d as m3d

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from meshlib import Report, load, overlap_volume, to_manifold  # noqa: E402

REF = pathlib.Path(__file__).resolve().parents[1] / "reference"
TACT_HALF = (3.3, 3.0)
PCB_BACK = -1.6


def switch_box(sw, plunger_z):
    x, y = sw
    return m3d.Manifold.cube([2 * TACT_HALF[0], 2 * TACT_HALF[1], PCB_BACK - plunger_z]).translate(
        [x - TACT_HALF[0], y - TACT_HALF[1], plunger_z])


def near(man, sw, r=8.0):
    """The part of a solid within r mm (in X and Y) of a switch."""
    lo = [sw[0] - r, sw[1] - r, -50]
    return man ^ m3d.Manifold.cube([2 * r, 2 * r, 100]).translate(lo)


def body_at(man, sw):
    """The body of a multi-body solid that reaches nearest the switch (in X and Y)."""
    parts = man.decompose()
    def dist(p):
        b = p.bounding_box()
        dx = max(b[0] - sw[0], 0, sw[0] - b[3])
        dy = max(b[1] - sw[1], 0, sw[1] - b[4])
        return dx * dx + dy * dy
    return min(parts, key=dist)


def without(man, box):
    x0, x1, y0, y1, z0, z1 = box
    return man - m3d.Manifold.cube([x1 - x0, y1 - y0, z1 - z0]).translate([x0, y0, z0])


def gap_up(lever, box, top=2.0):
    """How far the lever can move +Z before it meets the box (binary search), mm."""
    lo, hi = 0.0, top
    if overlap_volume(lever.translate([0, 0, hi]), box) <= 1e-6:
        return float("inf")
    for _ in range(40):
        mid = (lo + hi) / 2
        if overlap_volume(lever.translate([0, 0, mid]), box) > 1e-6:
            hi = mid
        else:
            lo = mid
    return hi


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--info", type=pathlib.Path, required=True)
    ap.add_argument("--rest", type=pathlib.Path, required=True)
    ap.add_argument("--pressed", type=pathlib.Path, required=True)
    ap.add_argument("--fixed", type=pathlib.Path, required=True)
    ap.add_argument("--tol", type=float, default=0.05, help="allowed overlap, mm^3")
    args = ap.parse_args()

    info = json.loads(args.info.read_text())
    case, levers = info["case"], info["levers"]
    rest_all = to_manifold(load(args.rest), args.rest.name)
    pressed_all = to_manifold(load(args.pressed), args.pressed.name)
    fixed = to_manifold(load(args.fixed), args.fixed.name)
    refs = {p.stem: to_manifold(load(p), p.name) for p in sorted(REF.glob("*.stl"))}
    pz, gap0, travel = case["plunger_z"], case["nub_gap"], case["sw_travel"]
    ypiv, zpiv = case["piv"]
    code = 0
    for lv in levers:
        sw = lv["sw"]
        rep = Report(f"check_levers {lv['label']} -> switch at ({sw[0]:g}, {sw[1]:g})")
        box = switch_box(sw, pz)
        rest, pressed = body_at(rest_all, sw), body_at(pressed_all, sw)
        r_near, p_near = near(rest, sw), near(pressed, sw)

        hits = {n: overlap_volume(rest, m) for n, m in refs.items()}
        hits["case"] = overlap_volume(without(rest, lv["neck"]), fixed)
        bad = {n: v for n, v in hits.items() if v > args.tol}
        rep.line(not bad, "rest_clear", "touches nothing" if not bad else f"overlaps {bad}")
        g = gap_up(r_near, box)
        rep.line(abs(g - gap0) <= 0.05, "rest_gap", f"nub {g:.3f} mm under the plunger (want {gap0:g})")

        into = p_near ^ box
        depth = 0.0 if into.is_empty() else float(into.bounding_box()[5] - pz)
        rep.line(abs(depth - travel) <= 0.05, "pressed_switch",
                 f"reaches {depth:.3f} mm into the switch (want its travel, {travel:g})")
        others = overlap_volume(pressed, refs["pcb"]) - overlap_volume(p_near, box)
        rest_refs = {n: overlap_volume(pressed, m) for n, m in refs.items() if n != "pcb"}
        rest_refs["pcb outside the switch"] = others
        rest_refs["case"] = overlap_volume(without(pressed, lv["neck"]), fixed)
        bad = {n: round(v, 3) for n, v in rest_refs.items() if v > args.tol}
        rep.line(not bad, "pressed_only", "nothing else" if not bad else f"also overlaps {bad}")

        a = math.radians(lv["angle"])
        pad_z = -5.5                      # middle of the pad's marked area (the label)
        pad = (zpiv - pad_z) * math.sin(a)
        rep.info("travel", f"lever turns {lv['angle']:.2f} deg; the pad's middle moves {pad:.2f} mm down "
                           f"for {gap0 + travel:.2f} mm at the nub (ratio {(gap0 + travel) / pad:.1f}:1, "
                           f"pivot {ypiv - sw[1]:.1f} mm above the switch)")
        code |= rep.finish()
    return code


if __name__ == "__main__":
    sys.exit(main())
