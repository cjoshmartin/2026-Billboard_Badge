#!/usr/bin/env python3
"""OpenSCAD's mesh (.off) -> a clean binary STL.

    python tools/clean_mesh.py build/case.off stl/calendar_case.stl

OpenSCAD's manifold backend writes valid closed solids, but where two faces met exactly it can
leave zero-area triangles and separate vertices at the same position. An indexed format (.off)
keeps that topology; STL has no indices, so once its vertices are merged by position those spots
look like non-manifold edges. manifold3d's simplify() removes them without moving anything
(tolerance 1e-4 mm); the volume is unchanged. Exit 1 if the input isn't a closed solid.
"""
from __future__ import annotations

import pathlib
import sys

import manifold3d as m3d
import numpy as np
import trimesh

TOL = 1e-4


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__)
        return 2
    src, dst = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
    mesh = trimesh.load(str(src), process=False, force="mesh")
    man = m3d.Manifold(m3d.Mesh(vert_properties=np.asarray(mesh.vertices, np.float32),
                                tri_verts=np.asarray(mesh.faces, np.uint32)))
    if man.status() != m3d.Error.NoError:
        print(f"clean_mesh: {src} is not a closed solid ({man.status().name})", file=sys.stderr)
        return 1
    out = man.simplify(TOL).to_mesh()
    clean = trimesh.Trimesh(np.asarray(out.vert_properties)[:, :3], np.asarray(out.tri_verts), process=False)
    dst.parent.mkdir(parents=True, exist_ok=True)
    clean.export(str(dst), file_type="stl")
    return 0


if __name__ == "__main__":
    sys.exit(main())
