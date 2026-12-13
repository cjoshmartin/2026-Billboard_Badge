#!/usr/bin/env python3
"""Printability of an exported part, in its print orientation (as it lies on the bed).

    python tools/check_print.py stl/case.stl --compare-cm3 119
    python tools/check_print.py stl/coupons.stl --min-wall 0.8

Checks:
  * bed fit: X and Y span <= --bed (240 mm: the Bambu's 256 mm bed less a margin, E-D7), Z <= --height
  * on the bed: the lowest point is Z 0 and some faces lie flat on it (first-layer area)
  * minimum wall: rays cast inward from points spread evenly over the surface measure the local
    thickness; the area thinner than --min-wall must stay under --max-thin-area mm^2. Edges of
    chamfers and fillets are thin for a short distance; that small area is what the allowance absorbs.
Reports the volume, grams of PLA (solid, 1.24 g/cm^3: an upper bound, the slicer's infill is
lighter) and, with --compare-cm3, the ratio to another part (the old cover is 119 cm^3).
Exit code 0 = every file passes.
"""
from __future__ import annotations

import argparse
import pathlib
import sys

import numpy as np
import trimesh

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from meshlib import PLA_DENSITY, Report, load  # noqa: E402


def thickness_samples(mesh: trimesh.Trimesh, n: int, seed: int = 1):
    """(points, thickness) for ~n points spread over the surface. Thickness = distance along the
    inward normal to the next surface; inf where the ray escapes (open mesh)."""
    pts, face_idx = trimesh.sample.sample_surface_even(mesh, n, seed=seed)
    normals = mesh.face_normals[face_idx]
    origins = pts - normals * 1e-3
    dirs = -normals
    locs, ray_idx, _ = mesh.ray.intersects_location(origins, dirs, multiple_hits=False)
    thick = np.full(len(pts), np.inf)
    d = np.linalg.norm(locs - origins[ray_idx], axis=1) + 1e-3
    np.minimum.at(thick, ray_idx, d)
    return pts, thick


def check(path: pathlib.Path, args) -> int:
    rep = Report(f"check_print {path.name}")
    mesh = load(path)
    if args.drop:
        mesh.apply_translation([0, 0, -mesh.bounds[0][2]])
    lo, hi = mesh.bounds
    size = hi - lo
    rep.line(size[0] <= args.bed and size[1] <= args.bed, f"fits the bed ({args.bed:g} x {args.bed:g})",
             f"{size[0]:.1f} x {size[1]:.1f} mm")
    rep.line(size[2] <= args.height, f"height <= {args.height:g}", f"{size[2]:.1f} mm")
    rep.line(abs(lo[2]) <= 0.01, "lowest point on the bed (Z 0)", f"Z min {lo[2]:.3f}")
    down = (mesh.face_normals[:, 2] < -0.999) & (mesh.triangles_center[:, 2] < lo[2] + 0.01)
    first = float(mesh.area_faces[down].sum())
    rep.line(first >= args.min_first_layer, "flat on the bed", f"first-layer area {first:.0f} mm^2")

    vol = float(mesh.volume) / 1000.0
    rep.info("volume", f"{vol:.2f} cm^3, ~{vol * PLA_DENSITY:.0f} g PLA if solid")
    if args.compare_cm3:
        rep.info("vs reference", f"{vol / args.compare_cm3 * 100:.0f} % of {args.compare_cm3:g} cm^3")

    if args.min_wall > 0:
        pts, thick = thickness_samples(mesh, args.samples)
        area_per_pt = mesh.area / len(pts)
        thin = thick < args.min_wall
        thin_area = float(thin.sum() * area_per_pt)
        finite = thick[np.isfinite(thick)]
        tmin = float(finite.min()) if len(finite) else float("nan")
        where = pts[np.argmin(np.where(np.isfinite(thick), thick, np.inf))] if len(finite) else None
        rep.line(thin_area <= args.max_thin_area, f"walls >= {args.min_wall:g} mm",
                 f"thin area {thin_area:.1f} mm^2 (max {args.max_thin_area:g}); thinnest {tmin:.2f} mm at "
                 f"{np.round(where, 1) if where is not None else '-'}")
        p05 = float(np.percentile(finite, 0.5)) if len(finite) else float("nan")
        rep.info("thickness", f"0.5th percentile {p05:.2f} mm over {len(pts)} samples")
    return rep.finish()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+", type=pathlib.Path)
    ap.add_argument("--bed", type=float, default=240.0, help="max X and Y span, mm (default 240)")
    ap.add_argument("--height", type=float, default=250.0, help="max Z span, mm (default 250)")
    ap.add_argument("--min-wall", type=float, default=0.8, help="minimum wall, mm; 0 = skip (default 0.8)")
    ap.add_argument("--max-thin-area", type=float, default=5.0,
                    help="allowed area under --min-wall, mm^2 (chamfer and fillet edges); default 5")
    ap.add_argument("--min-first-layer", type=float, default=20.0, help="min area flat on the bed, mm^2")
    ap.add_argument("--samples", type=int, default=20000, help="thickness sample points (default 20000)")
    ap.add_argument("--drop", action="store_true",
                    help="move the part down onto Z 0 first (for an STL exported in badge coordinates whose "
                         "print orientation is the same, such as the old cover)")
    ap.add_argument("--compare-cm3", type=float, default=0.0, help="print volume as a %% of this")
    args = ap.parse_args()
    code = 0
    for f in args.files:
        code |= check(f, args)
    return code


if __name__ == "__main__":
    sys.exit(main())
