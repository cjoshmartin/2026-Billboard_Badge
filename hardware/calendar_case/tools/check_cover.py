#!/usr/bin/env python3
"""The case's back covers the whole badge, PCB band included (Josh, 2026-12-14, case plan E-D26).

    python tools/check_cover.py --info build/case_info.json build/case_case.stl

The case STL is in the badge frame. It is cut 0.6 mm inside its back face; whatever that cut
leaves open over the badge is an opening. Checks:
  outline_covers   the case's outline covers the bezel and the PCB (nothing sticks out past it): the
                   outline of the cuts 0.6 and 3.0 mm in (the grooves open through the back face), and
                   0.5 mm above the funnels' roof at the groove mouths (E2a: the funnel opens the bottom
                   edge up to mouth_roof)
  band_closed      over the PCB band, every opening wider than --max-gap mm (the side buttons' slits are
                   0.6 mm, their stop gaps under 1.4) is one of the intended ones: the lanyard holes, RESET, BOOT, the LED light
                   holes and the top of the USB-C window
Reports the open area over the PCB band. Exit 0 = pass.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys

import shapely
from shapely.geometry import Point, box

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from check_holes import section  # noqa: E402
from meshlib import Report, load  # noqa: E402

LANYARD = [(-106.8, 99.74), (106.8, 99.74)]
LEDS = [(-71.2, 69.29), (-38.8, 96.6)]


def rrect(x0, x1, y0, y1, r):
    return box(x0 + r, y0 + r, x1 - r, y1 - r).buffer(r, quad_segs=16)


# The badge's outlines (badge.scad, from the old cover's measured geometry)
BEZEL = rrect(-113.8, 113.8, -83.56, 83.56, 3.0)
PCB = rrect(-112.8, 112.8, 55.74, 105.74, 6.0)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("case", type=pathlib.Path)
    ap.add_argument("--info", type=pathlib.Path, required=True)
    ap.add_argument("--max-gap", type=float, default=1.4, help="openings narrower than this don't count, mm")
    args = ap.parse_args()
    k = json.loads(args.info.read_text())["case"]
    case = load(args.case)
    rep = Report(f"check_cover {args.case.name}")

    # the case's back, as a filled region with its openings (XOR of the slice loops = holes)
    back = shapely.Polygon()
    for p in section(case, k["Z_OUT"] + 0.6):
        back = back.symmetric_difference(p.buffer(0))
    # the outline: every piece filled in, slits (the buttons' 0.6 mm) closed; also cut 3.0 mm in, where
    # the groove strips roof the dovetail grooves (they open through the back face by design)
    cuts = [3.0] + ([k["mouth_roof"] + 0.5] if "mouth_roof" in k else [])
    pieces = list(getattr(back, "geoms", [back])) + [p.buffer(0) for z in cuts for p in section(case, k["Z_OUT"] + z)]
    outline = shapely.unary_union([shapely.Polygon(g.exterior) for g in pieces if g.area > 0]).buffer(1).buffer(-1)

    badge = shapely.unary_union([BEZEL, PCB])
    out = badge.difference(outline.buffer(0.01))
    rep.line(out.area < 1.0, "outline_covers", f"badge outside the case's outline: {out.area:.1f} mm^2")

    pcb = PCB
    opened = pcb.difference(back)
    wide = opened.buffer(-args.max_gap / 2).buffer(args.max_gap / 2)
    allowed = shapely.unary_union(
        [Point(p).buffer(2.6) for p in LANYARD + [tuple(k["holes"]["RESET"]), tuple(k["holes"]["BOOT"])] + LEDS]
        + [box(k["usb_win"][0] - 0.1, k["usb_win"][2], k["usb_win"][1] + 0.1, k["usb_win"][3] + 0.1)])
    stray = wide.difference(allowed.buffer(0.05))
    parts = [g for g in getattr(stray, "geoms", [stray]) if g.area > 0.5]
    rep.line(not parts, f"band_closed (no unplanned opening over {args.max_gap:g} mm)",
             "none" if not parts else "; ".join(f"{g.area:.0f} mm^2 at ({g.centroid.x:.0f}, {g.centroid.y:.0f})" for g in parts))
    rep.info("PCB band", f"{pcb.area:.0f} mm^2, of which {opened.area:.1f} mm^2 open "
                         f"({opened.area / pcb.area * 100:.1f} %: lanyard, RESET, BOOT and LED holes, button slits)")
    return rep.finish()


if __name__ == "__main__":
    sys.exit(main())
