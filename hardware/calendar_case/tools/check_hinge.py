#!/usr/bin/env python3
"""The print-in-place hinge: printed gap, free swing, and the angle of its stop (hinge.scad).

    python tools/check_hinge.py --back B.stl --leg L.stl --axis-z 3.0 --clear 0.30 --stop 40

The two bodies are in print position (as hinge.scad draws them): axis along X at
(y = 0, z = --axis-z), the leg on the -Y side. The leg opens by turning about the axis so its
free end goes to -Z. Checks:
  printed_gap   the smallest gap between the two bodies, as printed, is --clear (+/- 10 %)
  swings_free   turning the leg 0 .. --stop - 0.5 degrees, the bodies never overlap
  stop          the first angle at which they meet is --stop +/- --stop-tol degrees
Exit code 0 = pass.
"""
from __future__ import annotations

import argparse
import math
import pathlib
import sys

import numpy as np
import trimesh

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from meshlib import Report, load, overlap_volume, to_manifold  # noqa: E402


def turned(man, angle_deg, axis_z):
    return man.translate([0, 0, -axis_z]).rotate([angle_deg, 0, 0]).translate([0, 0, axis_z])


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--back", type=pathlib.Path, required=True)
    ap.add_argument("--leg", type=pathlib.Path, required=True)
    ap.add_argument("--axis-z", type=float, required=True)
    ap.add_argument("--clear", type=float, required=True)
    ap.add_argument("--stop", type=float, default=40.0)
    ap.add_argument("--stop-tol", type=float, default=0.5)
    ap.add_argument("--tol", type=float, default=0.01, help="overlap that counts as touching, mm^3")
    args = ap.parse_args()

    rep = Report(f"check_hinge {args.leg.stem} (clear {args.clear:g})")
    back_m, leg_m = load(args.back), load(args.leg)
    back, leg = to_manifold(back_m, args.back.name), to_manifold(leg_m, args.leg.name)

    pts, _ = trimesh.sample.sample_surface_even(leg_m, 40000, seed=2)
    _, dist, _ = trimesh.proximity.closest_point(back_m, pts)
    gap = float(dist.min())
    rep.line(abs(gap - args.clear) <= 0.1 * args.clear and overlap_volume(back, leg) <= args.tol,
             "printed_gap", f"{gap:.3f} mm (want {args.clear:g})")

    worst, worst_at = 0.0, 0.0
    for a in np.arange(0.0, args.stop - 0.5 + 1e-9, 1.0):
        v = overlap_volume(back, turned(leg, float(a), args.axis_z))
        if v > worst:
            worst, worst_at = v, a
    rep.line(worst <= args.tol, f"swings_free 0..{args.stop - 0.5:g} deg",
             f"worst overlap {worst:.3f} mm^3 at {worst_at:g} deg")

    lo, hi = 0.0, args.stop + 15.0
    if overlap_volume(back, turned(leg, hi, args.axis_z)) <= args.tol:
        rep.line(False, "stop", f"still free at {hi:g} deg: no stop")
        return rep.finish()
    for _ in range(30):
        mid = (lo + hi) / 2
        if overlap_volume(back, turned(leg, mid, args.axis_z)) > args.tol:
            hi = mid
        else:
            lo = mid
    rep.line(abs(hi - args.stop) <= args.stop_tol, f"stop at {args.stop:g} +/- {args.stop_tol:g} deg",
             f"{hi:.2f} deg")
    return rep.finish()


if __name__ == "__main__":
    sys.exit(main())
