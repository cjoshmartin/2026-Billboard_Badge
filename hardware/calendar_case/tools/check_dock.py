#!/usr/bin/env python3
"""The sliding dovetail joint between the case and the wall dock (case plan §2.3).

    python tools/check_dock.py --case A.stl --dock B.stl --face-z -10.5 --tongue-dir 1 \
        --gap-at 10 --gap-at 20 --gap 0.20 --snug-at 37.5 --snug 0.05 \
        [--with-case reference/usb_plug.stl] [--sweep 30] [--touch-band 86:104 --touch-band -104:-86 --relief 0.5]

Both STLs are in their docked positions, in the same frame. The case slides along Y: down (-Y)
onto the dock, up (+Y) to come off. The two parts meet on the plane Z = --face-z; the dock's
tongues reach from it into the case's grooves in the direction --tongue-dir (+1 = +Z, -1 = -Z).

Checks (Sleeper Agent's names, case plan §2.3):
  dock_vs_case          the docked parts overlap by at most --tol mm^3 (contact only)
  dock_tongue_gap       at each --gap-at Y, the tongue's smallest gap to the groove is --gap +/- --gap-tol
  dock_tongue_snug      at each --snug-at Y (the snug zone at the stop), the gap is still > 0 (>= --min-gap)
  dock_tongue_snug_max  ... and no wider than --snug + --gap-tol (as tight as designed)
  with_case             each --with-case mesh (USB plug, folded leg, feet), moved with the case, misses the dock
  sweep                 lifting the case 0..--sweep mm in --sweep-step steps (default 1 mm): still contact only, with_case still clear
  touch_only_in_bands   with --touch-band X0:X1 (repeatable): outside those X bands the dock stays at least
                        --relief mm off the case (the case moved --relief toward the dock still misses it)
Exit code 0 = every check passes.
"""
from __future__ import annotations

import argparse
import pathlib
import sys

import manifold3d as m3d
import numpy as np
import shapely
from shapely.geometry import box as sbox

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from meshlib import Report, load, overlap_volume, to_manifold  # noqa: E402


def section(man, y: float):
    """Cross-section of a solid at Y = y, as a shapely geometry in (X, Z)."""
    # Turn about X by -90 degrees: (x, y, z) -> (x, z, -y), then slice at height -y.
    cs = man.rotate([-90, 0, 0]).slice(-y)
    geom = shapely.Polygon()
    for loop in cs.to_polygons():
        if len(loop) >= 3:
            geom = geom.symmetric_difference(shapely.Polygon(np.asarray(loop)))  # XOR: holes
    return geom


def tongue_gap(case, dock, y, face_z, tdir, eps=0.02):
    """Smallest distance from the dock's tongues (beyond the face) to the case, at Y = y."""
    c = section(case, y)
    d = section(dock, y)
    if d.is_empty or c.is_empty:
        return None
    big = 1e4
    beyond = sbox(-big, face_z + eps, big, face_z + big) if tdir > 0 else sbox(-big, face_z - big, big, face_z - eps)
    t = d.intersection(beyond)
    if t.is_empty:
        return None
    if t.intersects(c) and t.intersection(c).area > 1e-6:
        return 0.0
    return float(t.distance(c))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--case", type=pathlib.Path, required=True)
    ap.add_argument("--dock", type=pathlib.Path, required=True)
    ap.add_argument("--face-z", type=float, required=True, help="Z of the plane where case and dock meet")
    ap.add_argument("--tongue-dir", type=int, choices=(-1, 1), required=True)
    ap.add_argument("--gap-at", type=float, action="append", default=[])
    ap.add_argument("--gap", type=float, default=0.20)
    ap.add_argument("--snug-at", type=float, action="append", default=[])
    ap.add_argument("--snug", type=float, default=0.05)
    ap.add_argument("--gap-tol", type=float, default=0.02, help="+/- on the measured gaps, mm")
    ap.add_argument("--min-gap", type=float, default=0.01, help="'still clear' threshold in the snug zone, mm")
    ap.add_argument("--with-case", type=pathlib.Path, action="append", default=[])
    ap.add_argument("--sweep", type=float, default=0.0, help="lift distance to sweep, mm (0 = no sweep)")
    ap.add_argument("--tol", type=float, default=0.05, help="allowed overlap, mm^3")
    ap.add_argument("--touch-band", action="append", default=[], help="X0:X1 where the parts may touch; repeatable")
    ap.add_argument("--relief", type=float, default=0.5, help="clearance outside the touch bands, mm")
    ap.add_argument("--sweep-step", type=float, default=1.0, help="lift step for --sweep, mm")
    args = ap.parse_args()

    rep = Report(f"check_dock {args.case.name} + {args.dock.name}")
    case_m, dock_m = load(args.case), load(args.dock)
    case, dock = to_manifold(case_m, args.case.name), to_manifold(dock_m, args.dock.name)
    v = overlap_volume(case, dock)
    rep.line(v <= args.tol, "dock_vs_case (contact only)", f"overlap {v:.3f} mm^3")

    for y in args.gap_at:
        g = tongue_gap(case, dock, y, args.face_z, args.tongue_dir)
        ok = g is not None and abs(g - args.gap) <= args.gap_tol
        rep.line(ok, f"dock_tongue_gap at Y {y:g}",
                 f"{'no tongue in this section' if g is None else f'{g:.3f} mm'} (want {args.gap:g} +/- {args.gap_tol:g})")
    for y in args.snug_at:
        g = tongue_gap(case, dock, y, args.face_z, args.tongue_dir)
        rep.line(g is not None and g >= args.min_gap, f"dock_tongue_snug at Y {y:g}",
                 f"{'no tongue' if g is None else f'{g:.3f} mm'} (want >= {args.min_gap:g}: still clear)")
        rep.line(g is not None and g <= args.snug + args.gap_tol, f"dock_tongue_snug_max at Y {y:g}",
                 f"{'no tongue' if g is None else f'{g:.3f} mm'} (want <= {args.snug + args.gap_tol:g})")

    if args.touch_band:
        bands = [tuple(float(v) for v in b.split(":")) for b in args.touch_band]
        lo, hi = dock_m.bounds
        outside = dock
        for x0, x1 in bands:
            cut = m3d.Manifold.cube([x1 - x0, hi[1] - lo[1] + 20, hi[2] - lo[2] + 20]).translate([x0, lo[1] - 10, lo[2] - 10])
            outside = outside - cut
        v = overlap_volume(case.translate([0, 0, -args.tongue_dir * args.relief]), outside)
        rep.line(v <= args.tol, "touch_only_in_bands",
                 f"outside X {', '.join(args.touch_band)}: case moved {args.relief:g} mm toward the dock overlaps {v:.3f} mm^3")

    extras = [(p.stem, to_manifold(load(p), p.name)) for p in args.with_case]
    for name, m in extras:
        v = overlap_volume(m, dock)
        rep.line(v <= args.tol, f"with_case {name} vs dock", f"overlap {v:.3f} mm^3")

    if args.sweep > 0:
        worst, worst_at = 0.0, 0.0
        for dy in np.arange(args.sweep_step, args.sweep + 1e-9, args.sweep_step):
            for name, m in [("case", case)] + extras:
                v = overlap_volume(m.translate([0, float(dy), 0]), dock)
                if v > worst:
                    worst, worst_at = v, dy
        rep.line(worst <= args.tol, f"sweep: lift 0..{args.sweep:g} mm", f"worst overlap {worst:.3f} mm^3 at +{worst_at:g} mm")
    return rep.finish()


if __name__ == "__main__":
    sys.exit(main())
