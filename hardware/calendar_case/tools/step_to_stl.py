#!/usr/bin/env python3
"""Write the badge's reference STLs, in the old back cover's coordinates.

    python tools/step_to_stl.py                       # writes reference/*.stl and reference/placement.json
    python tools/step_to_stl.py --battery 63,49.7,5.32 --battery-at -47.6,-18.6 --battery-rot 1.8

Coordinates (case plan §1, the same as hardware/back_cover/): mm, origin at the bezel centre,
X as seen from the front, +Y toward the lanyard holes, Z 0 = back face of the bezel, +Z toward
the viewer. The case sits at Z < 0.

The bezel, PCB, display and flex loops come from the old cover's own `badge_reference()`
(hardware/back_cover/billboard_back_cover.py), so they line up with the cover that was fit-tested.
That file is only read, never changed. New in E0: the battery block and its lead's lane, placed
from Josh's photo (README, "Where the battery is"), and the USB-C plug at Josh's measured size.

Each STL is one watertight body: every solid is meshed, then unioned with manifold3d. A solid
whose mesh isn't closed is replaced by its convex hull (bigger, so a safe keep-out), and counted.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import pathlib
import sys

import manifold3d as m3d
import numpy as np
import trimesh

HERE = pathlib.Path(__file__).resolve().parent
CASE = HERE.parent
REPO = CASE.parents[1]
OLD_COVER = REPO / "hardware/back_cover/billboard_back_cover.py"

# Josh's battery: Novacell 505060P, 1800 mAh, stuck flat on the display's metal back, long side
# along X, protection board on the edge toward J1 (-X). Josh's calipers (2026-12-14): 59.32 long
# (board included) x 49.64 wide, 5.32 proud of the display back. His photo, mapped onto the board,
# shows 62-63 mm along X (the pouch's folded side seal); the block takes the larger of each, so it
# is a safe keep-out: 63.0 x 49.7 x 5.32.
BATTERY_DEFAULT = (63.0, 49.7, 5.32)     # X x Y x Z (proud of the display back)
BATTERY_AT_DEFAULT = (-47.6, -18.6)      # centre, from the photo (+/- 0.7 mm)
BATTERY_ROT_DEFAULT = 1.8                # degrees about Z (counterclockwise seen from the front)
# The lead from the protection board to J1, traced from the photo (loose wires: an approximate
# lane, 7 mm wide, 3 mm proud of the display back).
LEAD_PATH = [(-80.2, 6.7), (-77.0, 15.8), (-73.2, 24.9), (-72.2, 34.1), (-72.3, 40.9),
             (-73.7, 47.8), (-75.3, 54.7), (-74.75, 58.25)]
LEAD_W, LEAD_T = 7.0, 3.0
# Josh's USB-C cable (2026-12-14): the hard plastic part is 10.04 wide x 5.5 thick x 22.97 long,
# from where the metal ends to where the soft cable starts. It sits centred on the receptacle
# (USB1: x -8.92..0.92, Z -4.83..-0.67) and runs down (-Y) from its mouth at y 55.
PLUG_W, PLUG_T, PLUG_L = 10.04, 5.5, 22.97
PLUG_X, PLUG_Y0, PLUG_ZC = -4.0, 55.0, -2.75

GROUPS = {
    "bezel": ["bezel"],
    "display": ["display"],
    "pcb": ["pcb_assembly", "SW5", "SW4", "SW6", "SW7", "SW3_slide", "USB1", "J1_batt",
            "SW1_reset", "SW2_boot", "sao_tails_-75", "sao_tails_+0", "sao_tails_+75"],
    "display_flex": ["fpc_-58", "fpc_+43"],
}


def load_old_cover():
    spec = importlib.util.spec_from_file_location("billboard_back_cover", OLD_COVER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def solid_to_manifold(solid, stats) -> m3d.Manifold | None:
    if solid.volume < 1e-3:          # pads and other zero-thickness solids in the PCB STEP
        stats["skipped"] += 1
        return None
    verts, tris = solid.tessellate(0.02, 0.2)
    mesh = trimesh.Trimesh([(v.X, v.Y, v.Z) for v in verts], tris, process=True)
    mesh.merge_vertices()
    if not mesh.is_watertight:
        mesh = mesh.convex_hull
        stats["hulled"] += 1
    if mesh.volume < 0:
        mesh.invert()
    man = m3d.Manifold(m3d.Mesh(vert_properties=np.asarray(mesh.vertices, np.float32),
                                tri_verts=np.asarray(mesh.faces, np.uint32)))
    if man.status() != m3d.Error.NoError or man.is_empty():
        man = m3d.Manifold(m3d.Mesh(vert_properties=np.asarray(mesh.convex_hull.vertices, np.float32),
                                    tri_verts=np.asarray(mesh.convex_hull.faces, np.uint32)))
        stats["hulled"] += 1
    stats["solids"] += 1
    return man


def manifold_to_trimesh(man: m3d.Manifold) -> trimesh.Trimesh:
    out = man.to_mesh()
    return trimesh.Trimesh(np.asarray(out.vert_properties)[:, :3], np.asarray(out.tri_verts), process=True)


def box(x0, x1, y0, y1, z0, z1) -> m3d.Manifold:
    return m3d.Manifold.cube([x1 - x0, y1 - y0, z1 - z0]).translate([x0, y0, z0])


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=pathlib.Path, default=CASE / "reference")
    ap.add_argument("--battery", default=",".join(f"{v:g}" for v in BATTERY_DEFAULT),
                    help="battery block L,W,T in mm, protection board included (L along X)")
    ap.add_argument("--battery-at", default=",".join(f"{v:g}" for v in BATTERY_AT_DEFAULT),
                    help="battery centre X,Y in mm; it lies on the display's back (Z -T..0)")
    ap.add_argument("--battery-rot", type=float, default=BATTERY_ROT_DEFAULT, help="degrees about Z")
    args = ap.parse_args()
    bl, bw, bt = (float(v) for v in args.battery.split(","))
    bx, by = (float(v) for v in args.battery_at.split(","))

    old = load_old_cover()
    print(f"Loading the badge from the STEP files via {OLD_COVER.relative_to(REPO)} ...", flush=True)
    parts = old.badge_reference(REPO)
    missing = {n for g in GROUPS.values() for n in g} ^ (set(parts) - {"usb_plug"})
    if missing:
        print(f"step_to_stl: group names and the old cover's parts differ: {sorted(missing)}", file=sys.stderr)
        return 1

    args.out.mkdir(parents=True, exist_ok=True)
    placement = {
        "frame": "mm; origin at the bezel centre; X as seen from the front; +Y toward the lanyard holes; "
                 "Z 0 = back face of the bezel, +Z toward the viewer (hardware/back_cover/ coordinates)",
        "source": "hardware/back_cover/billboard_back_cover.py badge_reference(), plus the battery block (E0)",
        "parts": {},
    }
    for name, members in GROUPS.items():
        stats = {"solids": 0, "hulled": 0, "skipped": 0}
        mans = []
        for member in members:
            for s in parts[member].solids():
                m = solid_to_manifold(s, stats)
                if m is not None:
                    mans.append(m)
        man = m3d.Manifold.batch_boolean(mans, m3d.OpType.Add) if len(mans) > 1 else mans[0]
        write(name, man, args.out, placement, stats)

    one = {"solids": 1, "hulled": 0, "skipped": 0}
    battery = box(-bl / 2, bl / 2, -bw / 2, bw / 2, -bt, 0.0).rotate([0, 0, args.battery_rot]).translate([bx, by, 0])
    write("battery_505060", battery, args.out, placement, dict(one),
          note=f"505060P block {bl:g} x {bw:g} x {bt:g} mm (X x Y x proud of the display back), centre "
               f"({bx:g}, {by:g}), turned {args.battery_rot:g} deg about Z; stuck on the display's back. "
               "Position from Josh's photo (+/- 0.7 mm), thickness from his calipers, length the larger "
               "of calipers (59.32) and photo (~63).")
    lane = m3d.Manifold.batch_boolean([
        m3d.Manifold.batch_hull([box(x - LEAD_W / 2, x + LEAD_W / 2, y - LEAD_W / 2, y + LEAD_W / 2, -LEAD_T, 0.0)
                                 for x, y in pair])
        for pair in zip(LEAD_PATH, LEAD_PATH[1:])], m3d.OpType.Add)
    write("battery_lead", lane, args.out, placement, dict(one),
          note=f"Lane for the loose battery lead, protection board to J1, traced from Josh's photo; "
               f"{LEAD_W:g} mm wide, {LEAD_T:g} mm proud of the display back. Approximate.")
    plug = box(PLUG_X - PLUG_W / 2, PLUG_X + PLUG_W / 2, PLUG_Y0 - PLUG_L, PLUG_Y0,
               PLUG_ZC - PLUG_T / 2, PLUG_ZC + PLUG_T / 2)
    write("usb_plug", plug, args.out, placement, dict(one),
          note=f"Josh's USB-C plug, hard part {PLUG_W:g} x {PLUG_T:g} x {PLUG_L:g} mm (W x T x L), centred "
               "on the receptacle, running down from its mouth. The soft cable continues below it.")
    (args.out / "placement.json").write_text(json.dumps(placement, indent=2) + "\n")
    print("reference STLs written to", args.out)
    return 0


def write(name, man, out, placement, stats, note=""):
    mesh = manifold_to_trimesh(man)
    path = out / f"{name}.stl"
    mesh.export(path)
    lo, hi = mesh.bounds
    placement["parts"][name] = {
        "file": path.name,
        "bounds_min": [round(float(v), 3) for v in lo],
        "bounds_max": [round(float(v), 3) for v in hi],
        "volume_mm3": round(float(mesh.volume), 1),
        "watertight": bool(mesh.is_watertight),
        **({"note": note} if note else {}),
        **stats,
    }
    print(f"  {name:15s} {mesh.volume:10.1f} mm^3  bounds {np.round(lo, 2)} .. {np.round(hi, 2)}  "
          f"watertight={mesh.is_watertight}  solids={stats['solids']} hulled={stats['hulled']} "
          f"skipped={stats['skipped']}")


if __name__ == "__main__":
    sys.exit(main())
