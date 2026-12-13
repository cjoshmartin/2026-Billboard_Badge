"""Shared helpers for the case checks: load STLs, turn them into manifold3d solids, report."""
from __future__ import annotations

import pathlib
import sys

import manifold3d as m3d
import numpy as np
import trimesh

PLA_DENSITY = 1.24  # g/cm^3, as the old cover's README and Sleeper Agent use


def load(path: str | pathlib.Path) -> trimesh.Trimesh:
    mesh = trimesh.load(str(path), force="mesh", process=True)
    if not isinstance(mesh, trimesh.Trimesh) or len(mesh.faces) == 0:
        raise SystemExit(f"{path}: no triangles")
    return mesh


def to_manifold(mesh: trimesh.Trimesh, name: str = "") -> m3d.Manifold:
    """manifold3d solid of a closed mesh (several bodies allowed). Raises if it isn't closed."""
    man = m3d.Manifold(m3d.Mesh(vert_properties=np.asarray(mesh.vertices, np.float32),
                                tri_verts=np.asarray(mesh.faces, np.uint32)))
    if man.status() != m3d.Error.NoError:
        raise ValueError(f"{name or 'mesh'} is not a closed solid ({man.status().name}); run check_mesh.py on it")
    return man


def from_manifold(man: m3d.Manifold) -> trimesh.Trimesh:
    out = man.to_mesh()
    if len(out.tri_verts) == 0:
        return trimesh.Trimesh()
    return trimesh.Trimesh(np.asarray(out.vert_properties)[:, :3], np.asarray(out.tri_verts), process=True)


def overlap_volume(a: m3d.Manifold, b: m3d.Manifold) -> float:
    return float((a ^ b).volume())


def translate(man: m3d.Manifold, dx=0.0, dy=0.0, dz=0.0) -> m3d.Manifold:
    return man.translate([dx, dy, dz])


class Report:
    """Collects PASS/FAIL lines; `finish()` prints the verdict and returns the exit code."""

    def __init__(self, title: str):
        self.title = title
        self.failures: list[str] = []
        print(f"== {title}")

    def line(self, ok: bool, label: str, detail: str = ""):
        print(f"  {'PASS' if ok else 'FAIL'}  {label:34s} {detail}")
        if not ok:
            self.failures.append(label)

    def info(self, label: str, detail: str = ""):
        print(f"  info  {label:34s} {detail}")

    def finish(self) -> int:
        if self.failures:
            print(f"  -> {self.title}: FAILED ({', '.join(self.failures)})")
            return 1
        print(f"  -> {self.title}: OK")
        return 0


def die(msg: str) -> None:
    print(msg, file=sys.stderr)
    raise SystemExit(2)
