#!/usr/bin/env python3
"""Desk-stand geometry: the lean angle at the hinge stop, and whether the badge tips.

    python tools/check_stand.py stand.json
    python tools/check_stand.py stand.json --lean 20 --lean-tol 1 --margin 10

A side view of the case (a 2-D problem). Case frame, in mm:
    u = height along the case from its bottom edge (up)
    v = depth behind the front face (toward the back)
The JSON file (E1 writes it from calendar_case.scad, for example with echo() or a make rule):
    {
      "depth": 11.4,                  case depth at the bottom edge, front face to back face (v)
      "hinge": [140.0, 9.9],          hinge axis (u, v)
      "leg_length": 115.0,            hinge axis to the foot's contact point with the desk, along the leg
      "foot_offset": 0.0,             how far the foot's contact point sits off the leg's centre line,
                                      toward the desk side (+ = toward the case's front). Optional.
      "stop_angle": 40.0,             angle between the leg and the back at the stop, degrees
      "com": [70.0, 5.0]              centre of mass of badge + battery + case (u, v)
    }
The leg folds flat against the back pointing down; opening it swings its foot out behind the case.
The script finds the lean (from vertical) at which the case's bottom-back edge and the foot both
touch the desk, then where the centre of mass falls between those two points.
Pass: lean within --lean +/- --lean-tol, the foot behind the bottom edge, and the centre of mass at
least --margin mm inside the footprint on both sides. Exit code 0 = pass.
"""
from __future__ import annotations

import argparse
import json
import math
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from meshlib import Report  # noqa: E402


def frame(phi: float):
    """Unit vectors of the case frame in desk coordinates (x toward the back, y up) at lean phi (rad)."""
    eu = (math.sin(phi), math.cos(phi))     # up the case
    ev = (math.cos(phi), -math.sin(phi))    # into the case, toward its back
    return eu, ev


def to_desk(pt, phi):
    eu, ev = frame(phi)
    return (pt[0] * eu[0] + pt[1] * ev[0], pt[0] * eu[1] + pt[1] * ev[1])


def foot_point(cfg, phi):
    """Foot contact in desk coordinates: hinge + leg_length along the opened leg."""
    th = math.radians(cfg["stop_angle"])
    eu, ev = frame(phi)
    # Leg folded = pointing down the case (-eu). Opened by th, its end swings out behind (+ev).
    d = (-math.cos(th) * eu[0] + math.sin(th) * ev[0], -math.cos(th) * eu[1] + math.sin(th) * ev[1])
    n = (d[1], -d[0])                        # normal to the leg, toward the case's front side
    off = cfg.get("foot_offset", 0.0)
    h = to_desk(cfg["hinge"], phi)
    return (h[0] + cfg["leg_length"] * d[0] + off * n[0], h[1] + cfg["leg_length"] * d[1] + off * n[1])


def solve(cfg):
    """Lean phi (rad) where the bottom-back edge and the foot are at the same height."""
    edge = (0.0, cfg["depth"])

    def f(phi):
        return foot_point(cfg, phi)[1] - to_desk(edge, phi)[1]

    lo, hi = math.radians(-30), math.radians(80)
    flo = f(lo)
    if flo * f(hi) > 0:
        return None
    for _ in range(200):
        mid = (lo + hi) / 2
        fm = f(mid)
        if (fm > 0) == (flo > 0):
            lo, flo = mid, fm
        else:
            hi = mid
    return (lo + hi) / 2


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("config", type=pathlib.Path)
    ap.add_argument("--lean", type=float, default=20.0, help="target lean from vertical, degrees (E-D5)")
    ap.add_argument("--lean-tol", type=float, default=1.0)
    ap.add_argument("--margin", type=float, default=10.0, help="min distance, mm, from the centre of mass "
                    "to either edge of the footprint, measured along the desk")
    args = ap.parse_args()
    cfg = json.loads(args.config.read_text())

    rep = Report(f"check_stand {args.config.name}")
    phi = solve(cfg)
    if phi is None:
        rep.line(False, "stand reaches the desk", "no lean between -30 and 80 degrees puts both on the desk")
        return rep.finish()
    lean = math.degrees(phi)
    edge = to_desk((0.0, cfg["depth"]), phi)
    foot = foot_point(cfg, phi)
    com = to_desk(cfg["com"], phi)
    rep.line(abs(lean - args.lean) <= args.lean_tol, f"lean {args.lean:g} +/- {args.lean_tol:g} deg",
             f"{lean:.2f} deg")
    rep.line(foot[0] > edge[0], "foot behind the bottom edge", f"footprint {foot[0] - edge[0]:.1f} mm deep")
    front = com[0] - edge[0]
    back = foot[0] - com[0]
    rep.line(front >= args.margin, f"won't tip forward (>= {args.margin:g} mm)",
             f"centre of mass {front:.1f} mm behind the bottom edge")
    rep.line(back >= args.margin, f"won't tip backward (>= {args.margin:g} mm)",
             f"centre of mass {back:.1f} mm in front of the foot")
    rep.info("heights", f"hinge {to_desk(cfg['hinge'], phi)[1] - edge[1]:.1f} mm, "
                        f"centre of mass {com[1] - edge[1]:.1f} mm above the desk")
    return rep.finish()


if __name__ == "__main__":
    sys.exit(main())
