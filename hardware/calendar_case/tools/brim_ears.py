#!/usr/bin/env python3
"""Brim ears for the case (E2a): small one-layer brim discs that hold its corners and its groove
mouths down on the bed, so the bottom edge can't curl up where the dock's tongues slide in.

    python tools/brim_ears.py --info build/case_info.json 3mf/calendar_case.3mf     # add them, in place

Bambu Studio's "brim_ears" brim type draws a disc round each point stored in the project
(Metadata/brim_ear_points.txt; the GUI's Brim Ears tool writes the same file), minus the part and
brim_object_gap. A plain outer brim won't do here: it follows the outline into both open grooves and
fills their first layer for their whole length. The ears sit at the four corners and on the bottom
edge either side of each groove's mouth, at least 1 mm clear of the mouth, so the grooves stay clean.

Format (Bambu Studio 02.09, brim_points_format_version=1): one line per object,
"object_id=<1-based object index>|x y z radius volume_idx ...". With volume_idx 0 the point is in
that volume's mesh frame (the mesh is stored centred; its matrix in model_settings.config moves it
into the object's frame), and a point is used only if it lands at or below the bed (z <= 0).
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys
import zipfile

EARS_FILE = "Metadata/brim_ear_points.txt"
CORNER_R = 8.0     # corner ears
MOUTH_R = 8.0      # ears beside each groove mouth
MOUTH_CLEAR = 1.0  # a mouth ear's edge stays this far outside the mouth


def ear_points(case: dict) -> list[tuple[float, float, float]]:
    """(x, y, r) in the case's print frame (the badge's X and Y; the STL's XY)."""
    x, yb, yt = case["X_OUT"], case["Y_BOT"], case["Y_TOP"]
    pts = [(sx * x, y, CORNER_R) for sx in (-1, 1) for y in (yb, yt)]
    off = case["mouth_half"] + MOUTH_CLEAR + MOUTH_R
    pts += [(s * case["dt_x"] + d * off, yb, MOUTH_R) for s in (-1, 1) for d in (-1, 1)]
    return pts


def mouth_zones(case: dict, margin: float = 0.5) -> list[tuple[float, float, float, float]]:
    """The grooves' open slots in the bottom face, (x0, x1, y0, y1), grown by margin: no brim in here."""
    h = case["mouth_half"] + margin
    return [(s * case["dt_x"] - h, s * case["dt_x"] + h, case["Y_BOT"] - margin, case["y_stop"])
            for s in (-1, 1)]


def apply(src: pathlib.Path, dst: pathlib.Path, points, object_index: int = 1) -> None:
    """Copy the project src to dst with brim ears on its object_index-th object (1-based)."""
    with zipfile.ZipFile(src) as zin:
        items = [(it, zin.read(it.filename)) for it in zin.infolist() if it.filename != EARS_FILE]
    out = []
    shift = None
    for it, data in items:
        if it.filename == "Metadata/model_settings.config":
            text = data.decode()
            objs = list(re.finditer(r"<object id=\"\d+\">.*?</object>", text, re.S))
            obj = objs[object_index - 1]
            body = obj.group(0)
            m = re.search(r'<part id="\d+"[^>]*>.*?key="matrix" value="([^"]+)"', body, re.S)
            mat = [float(v) for v in m.group(1).split()]
            shift = (mat[3], mat[7], mat[11])          # the volume's offset in the object's frame
            body = re.sub(r'\n\s*<metadata key="brim_type" value="[^"]*"/>', "", body)
            body = body.replace('<metadata key="extruder"',
                                '<metadata key="brim_type" value="brim_ears"/>\n    <metadata key="extruder"', 1)
            text = text[:obj.start()] + body + text[obj.end():]
            data = text.encode()
        out.append((it, data))
    if shift is None:
        raise SystemExit(f"brim_ears: no Metadata/model_settings.config in {src}")
    tx, ty, tz = shift
    z = -tz - 0.05     # just under the bed
    line = " ".join(f"{x - tx:f} {y - ty:f} {z:f} {r:f} 0" for x, y, r in points)
    ears = f"brim_points_format_version=1\nobject_id={object_index}|{line}\n"
    with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as zout:
        for it, data in out:
            zout.writestr(it, data)
        zout.writestr(EARS_FILE, ears)


def first_layer_brim(gcode: str) -> list[tuple[float, float]]:
    """End points of every brim extrusion on the first layer, in bed coordinates."""
    pts, layer, feat, x, y = [], 0, "", None, None
    for ln in gcode.splitlines():
        if ln.startswith("; CHANGE_LAYER"):
            layer += 1
            if layer > 1:
                break
            continue
        if ln.startswith("; FEATURE:"):
            feat = ln.split(":", 1)[1].strip()
            continue
        if ln.startswith(("G0", "G1", "G2", "G3")):
            mx, my, me = (re.search(p + r"([-\d.]+)", ln) for p in ("X", "Y", "E"))
            nx = float(mx.group(1)) if mx else x
            ny = float(my.group(1)) if my else y
            if layer == 1 and feat == "Brim" and me and float(me.group(1)) > 0 and x is not None:
                pts += [(x, y), (nx, ny)]
            x, y = nx, ny
    return pts


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--info", type=pathlib.Path, required=True, help="build/case_info.json")
    ap.add_argument("project", type=pathlib.Path, help="a Bambu Studio project whose first object is the case")
    ap.add_argument("--out", type=pathlib.Path, help="write here instead of in place")
    args = ap.parse_args()
    case = json.loads(args.info.read_text())["case"]
    apply(args.project, args.out or args.project, ear_points(case))
    print(f"brim_ears: {len(ear_points(case))} brim ears on the case in {args.out or args.project}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
