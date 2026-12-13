#!/usr/bin/env python3
"""The RESET and BOOT paper-clip holes sit over their switches (E1 brief: within 0.3 mm).

    python tools/check_holes.py --info build/case_info.json build/case.stl

The case STL is in the badge frame. For each hole named in the info file:
  * the hole: the case is cut 0.6 mm inside its back face; the closed loop round the named point
    is the hole, and its centre is the loop's centroid
  * the switch: reference/pcb.stl is cut 1 mm behind the PCB's back; the part block under the
    named point is the switch, and its centre is that block's centroid
  * over_switch: the two centres within --tol (0.3 mm)
  * clip_reaches: a 1.2 mm paper clip pushed straight in through the hole meets the switch before
    anything else in the case (the hole and its guide tube are open all the way)
Exit 0 = pass.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys

import numpy as np
import shapely
import trimesh

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from meshlib import Report, load  # noqa: E402

REF = pathlib.Path(__file__).resolve().parents[1] / "reference"


def section(mesh: trimesh.Trimesh, z: float):
    s = mesh.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1])
    if s is None:
        return []
    planar, to3d = s.to_2D()
    polys = []
    for p in planar.polygons_full:
        q = trimesh.transform_points(np.column_stack([np.asarray(p.exterior.coords), np.zeros(len(p.exterior.coords))]), to3d)
        polys.append(shapely.Polygon(q[:, :2]))
        for h in p.interiors:
            q = trimesh.transform_points(np.column_stack([np.asarray(h.coords), np.zeros(len(h.coords))]), to3d)
            polys.append(shapely.Polygon(q[:, :2]))
    return polys


def loop_round(polys, pt, max_area):
    """Smallest closed loop that contains pt and is smaller than max_area."""
    p = shapely.Point(pt)
    cands = [q for q in polys if q.is_valid and q.contains(p) and q.area < max_area]
    return min(cands, key=lambda q: q.area) if cands else None


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("case", type=pathlib.Path)
    ap.add_argument("--info", type=pathlib.Path, required=True)
    ap.add_argument("--tol", type=float, default=0.3)
    args = ap.parse_args()
    info = json.loads(args.info.read_text())["case"]
    case = load(args.case)
    pcb = load(REF / "pcb.stl")
    zc = info["Z_OUT"] + 0.6
    case_loops = section(case, zc)
    pcb_loops = section(pcb, -2.6)
    code = 0
    for name, pt in info["holes"].items():
        rep = Report(f"check_holes {name} at ({pt[0]:g}, {pt[1]:g})")
        hole = loop_round(case_loops, pt, 50)
        sw = loop_round(pcb_loops, pt, 60)
        if hole is None or sw is None:
            rep.line(False, "over_switch", f"{'no hole' if hole is None else 'no switch'} found round the point")
            code |= rep.finish()
            continue
        hc, sc = hole.centroid, sw.centroid
        d = hc.distance(sc)
        rep.line(d <= args.tol, f"over_switch (<= {args.tol:g} mm)",
                 f"hole centre ({hc.x:.2f}, {hc.y:.2f}), switch centre ({sc.x:.2f}, {sc.y:.2f}): {d:.3f} mm apart; "
                 f"hole {2 * (hole.area / np.pi) ** 0.5:.2f} mm across")
        # a 1.2 mm clip along the hole's axis, from behind the case to the PCB's back
        origins = np.array([[hc.x + dx, hc.y + dy, info["Z_OUT"] - 5] for dx, dy in
                            [(0, 0), (0.6, 0), (-0.6, 0), (0, 0.6), (0, -0.6)]])
        dirs = np.tile([0, 0, 1.0], (len(origins), 1))
        case_hit = case.ray.intersects_location(origins, dirs, multiple_hits=False)[0]
        pcb_hit = pcb.ray.intersects_location(origins, dirs, multiple_hits=False)[0]
        zc_hit = case_hit[:, 2].min() if len(case_hit) else np.inf
        zp_hit = pcb_hit[:, 2].min() if len(pcb_hit) else np.inf
        rep.line(zp_hit < zc_hit and np.isfinite(zp_hit), "clip_reaches",
                 f"clip meets the switch at Z {zp_hit:.2f}; the case not before {zc_hit:.2f}")
        code |= rep.finish()
    return code


if __name__ == "__main__":
    sys.exit(main())
