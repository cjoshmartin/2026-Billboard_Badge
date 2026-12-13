#!/usr/bin/env python3
"""Write check_stand.py's inputs from the model: the stand's geometry and three centres of mass.

    python tools/stand_json.py --info build/case_info.json --case build/case.stl --out-dir build

Writes build/stand_<variant>.json for:
  estimate    the badge as E0 estimated it (about 220 g: bezel, panel, PCB, battery) plus the case
  top_heavy   Josh's upper bound, 454 g for badge + battery, with everything over the estimate put
              in the PCB band (the centre of mass highest and furthest back)
  low_front   the same 454 g, with the extra in the display's middle, near the front (the centre of
              mass lowest and furthest forward: the worst case for tipping forward)
Geometry, in check_stand's side view (u up the case from its bottom edge, v back from the front):
  depth       front (the lips' top) to the back face: the case rests on its bottom-back edge
  hinge       the hinge axis
  leg_length  the axis to the middle of the foot's bevelled end face (the TPU feet sit flush in it)
  foot_offset that point's offset from the leg's centre line, toward the case's front
"""
from __future__ import annotations

import argparse
import json
import math
import pathlib
import sys

import trimesh

REF = pathlib.Path(__file__).resolve().parents[1] / "reference"
PLA = 1.24          # g/cm^3
CASE_FILL = 0.92    # printed / solid mass for the case: Bambu Studio says 98 g of a 106 g solid (thin walls)
# E0's estimate for the badge (handoff E0: "My estimate from the parts is ~190 g"), by part, grams
PARTS = {"bezel": 38.0, "display": 100.0, "pcb": 45.0, "battery_505060": 35.0}
UPPER = 454.0       # Josh: "less than 1 pound"


def com_of(path: pathlib.Path):
    m = trimesh.load(str(path), force="mesh")
    return m.center_mass, abs(m.volume)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--info", type=pathlib.Path, required=True)
    ap.add_argument("--case", type=pathlib.Path, required=True)
    ap.add_argument("--out-dir", type=pathlib.Path, required=True)
    args = ap.parse_args()
    c = json.loads(args.info.read_text())["case"]

    def uv(x, y, z):
        return [y - c["Y_BOT"], c["front_z"] - z]

    bev = math.radians(c["foot_bevel"])
    foot_z = c["Z_OUT"] + (c["foot_land"] + c["foot_t"]) / 2          # middle of the bevelled face
    foot_y = c["y_foot"] + (foot_z - c["Z_OUT"] - c["foot_land"]) * math.tan(bev)
    geo = {
        "depth": round(c["front_z"] - c["Z_OUT"], 3),
        "hinge": [round(v, 3) for v in uv(0, c["hinge_y"], c["hinge_axis_z"])],
        "leg_length": round(c["hinge_y"] - foot_y, 3),
        "foot_offset": round(foot_z - c["hinge_axis_z"], 3),   # + = toward +Z, the case's front side
        "stop_angle": c["hinge_stop"],
    }

    masses = []
    for name, g in PARTS.items():
        p, _ = com_of(REF / f"{name}.stl")
        masses.append((g, p))
    cp, cv = com_of(args.case)
    case_g = cv / 1000 * PLA * CASE_FILL
    masses.append((case_g, cp))
    est = sum(g for g, _ in masses)
    extra = UPPER - sum(PARTS.values())
    pcb_p = com_of(REF / "pcb.stl")[0]
    disp_p = com_of(REF / "display.stl")[0]
    variants = {
        "estimate": masses,
        "top_heavy": masses + [(extra, pcb_p)],
        "low_front": masses + [(extra, [disp_p[0], disp_p[1], 3.0])],
    }
    args.out_dir.mkdir(parents=True, exist_ok=True)
    for name, ms in variants.items():
        total = sum(g for g, _ in ms)
        p = [sum(g * q[i] for g, q in ms) / total for i in range(3)]
        cfg = dict(geo, com=[round(v, 2) for v in uv(*p)],
                   _note=f"{name}: {total:.0f} g (case {case_g:.0f} g); estimate {est:.0f} g")
        (args.out_dir / f"stand_{name}.json").write_text(json.dumps(cfg, indent=1))
        print(f"stand_{name}.json: {total:.0f} g, centre of mass u {cfg['com'][0]:.1f}, v {cfg['com'][1]:.1f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
