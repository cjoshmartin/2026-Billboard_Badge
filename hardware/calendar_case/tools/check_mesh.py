#!/usr/bin/env python3
"""Mesh health: watertight, no non-manifold edges, consistent winding, positive volume, body count.

    python tools/check_mesh.py stl/case.stl stl/wall_dock.stl       # each must be ONE body
    python tools/check_mesh.py --bodies 0 stl/coupons_*.stl          # any number of bodies

Print-in-place parts (the hinge) are several bodies by design: pass --bodies N for exactly N,
or 0 for any. Exit code 0 = every file passes.
"""
from __future__ import annotations

import argparse
import pathlib
import sys

import numpy as np
import trimesh

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from meshlib import Report  # noqa: E402


def check(path: pathlib.Path, bodies: int) -> int:
    rep = Report(f"check_mesh {path.name}")
    mesh = trimesh.load(str(path), force="mesh", process=True)
    mesh.merge_vertices()
    rep.line(len(mesh.faces) > 0, "has triangles", f"{len(mesh.faces)} faces")
    if len(mesh.faces) == 0:
        return rep.finish()
    edges = np.sort(mesh.edges, axis=1)
    _, counts = np.unique(edges, axis=0, return_counts=True)
    open_edges = int((counts == 1).sum())
    nonmanifold = int((counts > 2).sum())
    rep.line(open_edges == 0 and mesh.is_watertight, "watertight", f"{open_edges} open edges")
    rep.line(nonmanifold == 0, "no non-manifold edges", f"{nonmanifold} edges shared by 3+ faces")
    rep.line(bool(mesh.is_winding_consistent), "consistent winding")
    vol = float(mesh.volume) if mesh.is_watertight else float("nan")
    rep.line(vol > 0, "positive volume", f"{vol:.1f} mm^3")
    n = len(trimesh.graph.split(mesh, only_watertight=False, engine="scipy"))
    if bodies:
        rep.line(n == bodies, f"{bodies} bod{'y' if bodies == 1 else 'ies'}", f"found {n}")
    else:
        rep.info("bodies", f"{n} (any number allowed)")
    lo, hi = mesh.bounds
    rep.info("bounds", f"{np.round(lo, 2)} .. {np.round(hi, 2)}")
    return rep.finish()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+", type=pathlib.Path)
    ap.add_argument("--bodies", type=int, default=1, help="expected number of bodies; 0 = any (default 1)")
    args = ap.parse_args()
    code = 0
    for f in args.files:
        code |= check(f, args.bodies)
    return code


if __name__ == "__main__":
    sys.exit(main())
