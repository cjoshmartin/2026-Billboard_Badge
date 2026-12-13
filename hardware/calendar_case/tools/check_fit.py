#!/usr/bin/env python3
"""Interference between printed parts and the badge's reference parts. It must be zero.

    python tools/check_fit.py stl/case.stl                     # against every reference/*.stl
    python tools/check_fit.py part.stl --ref bezel --ref pcb   # against some of them
    python tools/check_fit.py part.stl --skip usb_plug         # all but some

Every part STL must be in the badge's coordinates (case plan §1), as assembled, not as printed.
A pair passes when the overlap is at most --tol mm^3. The default 0.05 mm^3 only absorbs
tessellation noise on faces that touch by design (a seat rib on the bezel's back face).
Exit code 0 = every pair passes.
"""
from __future__ import annotations

import argparse
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from meshlib import Report, load, overlap_volume, to_manifold  # noqa: E402

REF_DIR = pathlib.Path(__file__).resolve().parents[1] / "reference"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("parts", nargs="+", type=pathlib.Path)
    ap.add_argument("--ref-dir", type=pathlib.Path, default=REF_DIR)
    ap.add_argument("--ref", action="append", default=[], help="reference name (file stem); repeatable")
    ap.add_argument("--skip", action="append", default=[], help="reference name to leave out; repeatable")
    ap.add_argument("--tol", type=float, default=0.05, help="allowed overlap per pair, mm^3")
    args = ap.parse_args()

    refs = sorted(args.ref_dir.glob("*.stl"))
    if args.ref:
        refs = [r for r in refs if r.stem in args.ref]
        missing = set(args.ref) - {r.stem for r in refs}
        if missing:
            print(f"check_fit: no reference named {sorted(missing)} in {args.ref_dir}", file=sys.stderr)
            return 2
    refs = [r for r in refs if r.stem not in args.skip]
    if not refs:
        print(f"check_fit: no reference STLs in {args.ref_dir}", file=sys.stderr)
        return 2
    ref_mans = {r.stem: to_manifold(load(r), r.name) for r in refs}

    code = 0
    for part in args.parts:
        rep = Report(f"check_fit {part.name}")
        man = to_manifold(load(part), part.name)
        for name, ref in ref_mans.items():
            v = overlap_volume(man, ref)
            rep.line(v <= args.tol, f"{part.stem} vs {name}", f"overlap {v:9.3f} mm^3 (max {args.tol:g})")
        code |= rep.finish()
    return code


if __name__ == "__main__":
    sys.exit(main())
