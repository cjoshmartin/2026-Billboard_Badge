#!/usr/bin/env python3
"""The two side buttons (case plan E-D28): bell cranks that turn a sideways press on a pad in the side
wall into a press on the switch's plunger, with a pre-gap at rest and a hard stop past the switch's travel.

    python tools/check_buttons.py --info build/case_info.json --buttons build/case_buttons.stl \
        --fixed build/case_fixed.stl --dock build/dock_docked.stl
    python tools/check_buttons.py --geometry tools/fixtures/e1_levers.json     # numbers only (must FAIL)

All meshes in the badge frame. --buttons is the cranks at rest (calendar_case.scad, case_part="buttons":
the rigid parts, without their torsion bars); --fixed is the case without the cranks and the leg (with
the bars, which join each crank to the case). Each crank is turned about its pivot (the BUTTON lines in
--info: axis, pivot, nub, press point and direction) in small steps. The switches are the tact-switch
blocks (TACT_HALF, from the PCB's back down to the plunger, as in reference/pcb.stl). Where the crank
meets its bars is left out of the case overlaps.

For each button:
  rest_clear      at rest the crank touches nothing: the badge's parts, the case
  pre_gap         ... and its nub sits nub_gap under the plunger (+/- 0.05): it can't press itself
  ratio           force ratio = the switch's arm / the pad's arm about the pivot <= 1 (no force penalty)
  pad_travel      the press point moves >= 0.5 mm from rest to the stop (travel you can feel)
  hard_stop       turning further, the crank first meets the case at the stop block (on the back plate,
                  within 1 mm of its face, stop_x) before 2x its designed turn ...
  stop_depth      ... where the nub is into the switch by its travel or more, and by no more than
                  travel + 0.15 (it can't crush the switch or bend the PCB)
  sweep_only      all the way from rest to the stop it touches nothing but its own switch
  docked          docked, the crank (at rest and at the stop) and a finger on the pad miss the dock
  bars            the torsion bars' shear strain at the stop <= 2 % (PLA; principal strain half that)
Also reports the switch's actuation point on the pad, the stop, and an estimate of the press force.
Exit 0 = pass.
"""
from __future__ import annotations

import argparse
import json
import math
import pathlib
import sys

import manifold3d as m3d
import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from meshlib import Report, load, overlap_volume, to_manifold  # noqa: E402

REF = pathlib.Path(__file__).resolve().parents[1] / "reference"
TACT_HALF = (3.3, 3.0)
PCB_BACK = -1.6
MIN_PAD_TRAVEL = 0.5     # mm at the press point, rest to stop
MAX_OVER = 0.15          # mm past the switch's travel at the stop
MAX_SHEAR = 0.02         # torsion bars
F_SWITCH, MU, G_PLA = 2.5, 0.3, 1300.0   # N (6x6 tact, 1.6-2.5 N), PLA on the plunger, MPa


def rot_matrix(axis, piv, t):
    """3x4 matrix: turn by t radians about the line through piv along axis (right-handed)."""
    a = np.asarray(axis, float)
    a /= np.linalg.norm(a)
    k = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    r = np.eye(3) + math.sin(t) * k + (1 - math.cos(t)) * k @ k
    p = np.asarray(piv, float)
    return np.hstack([r, (p - r @ p)[:, None]])


def turn_point(pt, axis, piv, t):
    m = rot_matrix(axis, piv, t)
    return m[:, :3] @ np.asarray(pt, float) + m[:, 3]


def arm(axis, piv, at, direction):
    """Lever arm of a force along direction at the point at, about the axis (mm)."""
    r = np.asarray(at, float) - np.asarray(piv, float)
    a = np.asarray(axis, float) / np.linalg.norm(axis)
    return abs(float(a @ np.cross(r, np.asarray(direction, float))))


def switch_box(sw, plunger_z):
    x, y = sw
    return m3d.Manifold.cube([2 * TACT_HALF[0], 2 * TACT_HALF[1], PCB_BACK - plunger_z]).translate(
        [x - TACT_HALF[0], y - TACT_HALF[1], plunger_z])


def cube(x0, x1, y0, y1, z0, z1):
    return m3d.Manifold.cube([x1 - x0, y1 - y0, z1 - z0]).translate([x0, y0, z0])


def body_at(man, pt):
    parts = man.decompose()

    def dist(p):
        b = p.bounding_box()
        return sum(max(b[i] - pt[i], 0, pt[i] - b[i + 3]) ** 2 for i in range(3))
    return min(parts, key=dist)


def torsion_shear(w, h, length, t):
    """Max shear strain of a w x h bar twisted by t radians over length (Roark: a >= b, alpha, beta)."""
    a, b = max(w, h), min(w, h)
    q = min(max(a / b, 1.0), 1.5)
    alpha = 0.208 + (q - 1) / 0.5 * (0.231 - 0.208)
    beta = 0.141 + (q - 1) / 0.5 * (0.196 - 0.141)
    return beta * b * t / (alpha * length), G_PLA * beta * a * b ** 3 / length   # strain, N mm / rad


def geometry(rep, bt, lift_at_stop):
    """The checks that need only the numbers: force ratio and the pad's travel."""
    axis, piv = bt["axis"], bt["piv"]
    a_sw = arm(axis, piv, bt["nub"], [0, 0, 1])
    a_pad = arm(axis, piv, bt["press"], bt["press_dir"])
    ratio = a_sw / a_pad
    rep.line(ratio <= 1.0, "ratio", f"switch arm {a_sw:.2f} / pad arm {a_pad:.2f} = {ratio:.2f} (want <= 1: "
                                    f"the pad needs {ratio:.2f}x the switch's force)")
    t = lift_at_stop / a_sw
    moved = turn_point(bt["press"], axis, piv, t) - np.asarray(bt["press"], float)
    along = float(moved @ np.asarray(bt["press_dir"], float))
    rep.line(along >= MIN_PAD_TRAVEL, "pad_travel",
             f"the press point moves {along:.2f} mm along the press ({np.linalg.norm(moved):.2f} mm in all) "
             f"for {lift_at_stop:.2f} mm at the nub (want >= {MIN_PAD_TRAVEL})")
    return a_sw, a_pad


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--info", type=pathlib.Path)
    ap.add_argument("--buttons", type=pathlib.Path)
    ap.add_argument("--fixed", type=pathlib.Path)
    ap.add_argument("--dock", type=pathlib.Path)
    ap.add_argument("--geometry", type=pathlib.Path, help="a JSON of BUTTON lines: check the numbers only")
    ap.add_argument("--tol", type=float, default=0.05, help="allowed overlap, mm^3")
    args = ap.parse_args()

    if args.geometry:
        g = json.loads(args.geometry.read_text())
        code = 0
        for bt in g["buttons"]:
            rep = Report(f"check_buttons (numbers only) {bt['label']}: {g.get('name', args.geometry.name)}")
            geometry(rep, bt, g["lift_at_stop"])
            code |= rep.finish()
        return code

    info = json.loads(args.info.read_text())
    case, buttons = info["case"], info["buttons"]
    pz, gap0, travel = case["plunger_z"], case["nub_gap"], case["sw_travel"]
    lift_design = gap0 + travel + case["btn_over"]
    cranks = to_manifold(load(args.buttons), args.buttons.name)
    fixed_all = to_manifold(load(args.fixed), args.fixed.name)
    dock = to_manifold(load(args.dock), args.dock.name) if args.dock else None
    refs = {p.stem: to_manifold(load(p), p.name) for p in sorted(REF.glob("*.stl"))}
    code = 0
    for bt in buttons:
        sw, axis, piv = bt["sw"], bt["axis"], bt["piv"]
        rep = Report(f"check_buttons {bt['label']} -> switch at ({sw[0]:g}, {sw[1]:g}), pad on the "
                     f"{'+X' if bt['side'] > 0 else '-X'} wall")
        crank = body_at(cranks, bt["nub"])
        box = switch_box(sw, pz)
        # where the crank joins its bars: left out of the case overlaps
        joins = [cube(b[0] - 0.3, b[1] + 0.3, b[2] - 0.7, b[3] + 0.7, b[4] - 0.3, b[5] + 0.3) for b in bt["bars"]]
        fixed = fixed_all
        for j in joins:
            fixed = fixed - j

        def at(t):
            return crank.transform(rot_matrix(axis, piv, t))

        def hits(m):
            """Overlaps with everything but its own switch (mm^3)."""
            h = {n: overlap_volume(m, r) for n, r in refs.items() if n != "pcb"}
            h["pcb outside the switch"] = overlap_volume(m, refs["pcb"]) - overlap_volume(m, refs["pcb"] ^ box)
            h["case"] = overlap_volume(m, fixed)
            return {n: round(v, 3) for n, v in h.items() if v > args.tol}

        # --- at rest
        bad = hits(crank)
        sw_rest = overlap_volume(crank, box)
        if sw_rest > args.tol:
            bad["its switch"] = round(sw_rest, 3)
        rep.line(not bad, "rest_clear", "touches nothing" if not bad else f"overlaps {bad}")

        def into_switch(t):
            i = at(t) ^ box
            return 0.0 if i.is_empty() or i.volume() < 1e-6 else float(i.bounding_box()[5] - pz)

        def first(pred, t_hi, steps=40):
            """Smallest t in (0, t_hi] where pred(t) holds (scan, then bisect); None if never."""
            prev = 0.0
            for k in range(1, steps + 1):
                t = t_hi * k / steps
                if pred(t):
                    lo, hi = prev, t
                    for _ in range(25):
                        mid = (lo + hi) / 2
                        lo, hi = (lo, mid) if pred(mid) else (mid, hi)
                    return hi
                prev = t
            return None

        t_max = 2 * bt["t_max"]
        t_touch = first(lambda t: overlap_volume(at(t), box) > 1e-6, t_max)
        a_sw = arm(axis, piv, bt["nub"], [0, 0, 1])
        lift_touch = (turn_point(bt["nub"], axis, piv, t_touch)[2] - bt["nub"][2]) if t_touch else float("nan")
        rep.line(t_touch is not None and abs(lift_touch - gap0) <= 0.05, "pre_gap",
                 f"the nub lifts {lift_touch:.3f} mm before it meets the plunger (want {gap0:g})")

        # --- the numbers
        geometry(rep, bt, lift_design)
        a_pad = arm(axis, piv, bt["press"], bt["press_dir"])

        # --- the stop
        t_stop = first(lambda t: overlap_volume(at(t), fixed) > args.tol, t_max)
        if t_stop is None:
            rep.line(False, "hard_stop", f"turned to {math.degrees(t_max):.1f} deg (2x the design) it still meets nothing")
            code |= rep.finish()
            continue
        contact = at(t_stop * 1.03) ^ fixed
        cb = contact.bounding_box()
        on_back = cb[5] <= case["Z_IN"] + 1.0 and cb[0] - 1.0 <= bt["stop_x"] <= cb[3] + 1.0
        rep.line(on_back, "hard_stop", f"meets the case at {math.degrees(t_stop):.2f} deg "
                                       f"(design {math.degrees(bt['t_max']):.2f}), at x {cb[0]:.1f}..{cb[3]:.1f}, "
                                       f"z {cb[2]:.1f}..{cb[5]:.1f}" + ("" if on_back else ": not the stop block"))
        depth = into_switch(t_stop)
        rep.line(travel <= depth <= travel + MAX_OVER, "stop_depth",
                 f"at the stop the nub is {depth:.3f} mm into the switch (want {travel:g} .. {travel + MAX_OVER:g})")

        # --- the sweep, rest to stop
        worst = {}
        for k in range(1, 9):
            for n, v in hits(at(t_stop * k / 9)).items():
                worst[n] = max(worst.get(n, 0), v)
        rep.line(not worst, "sweep_only", "only its switch, all the way to the stop" if not worst else f"also overlaps {worst}")

        # --- docked
        if dock is not None:
            d = {}
            for t in (0.0, t_stop / 2, t_stop):
                v = overlap_volume(at(t), dock)
                if v > args.tol:
                    d[f"crank at {math.degrees(t):.1f} deg"] = round(v, 3)
            p, s = bt["press"], bt["side"]
            finger = cube(min(p[0], p[0] + s * 20), max(p[0], p[0] + s * 20), bt["y"][0], bt["y"][1], bt["zone"][0], bt["zone"][1])
            v = overlap_volume(finger, dock)
            if v > args.tol:
                d["a finger on the pad"] = round(v, 3)
            db = dock.bounding_box()
            room = abs(p[0]) - max(abs(db[0]), abs(db[3]))
            wall = bt["zone"][0] - (info["dock"]["z_wall"] - 5.0) if "dock" in info else float("nan")
            rep.line(not d, "docked", (f"clear: the dock ends {room:.1f} mm inside the pad's face; the pad's back "
                                       f"edge is {wall:.1f} mm off the wall") if not d else f"overlaps {d}")

        # --- the bars and the feel
        bar = bt["bar"]
        shear, k_bar = torsion_shear(bar["w"], bar["h"], bar["len"], t_stop)
        rep.line(shear <= MAX_SHEAR, "bars", f"two {bar['w']:.1f} x {bar['h']:.1f} x {bar['len']:g} mm torsion bars: "
                                             f"shear strain {shear * 100:.2f} % at the stop (want <= {MAX_SHEAR * 100:g} %)")
        t_act = t_touch + travel / a_sw
        d_nub = piv[2] - bt["nub"][2]
        torque = F_SWITCH * a_sw + MU * F_SWITCH * d_nub + 2 * k_bar * t_act
        press = lambda t: float((turn_point(bt["press"], axis, piv, t) - np.asarray(bt["press"])) @ np.asarray(bt["press_dir"]))
        rep.info("feel", f"the pad moves {press(t_touch):.2f} mm before the nub meets the plunger, {press(t_act):.2f} mm "
                         f"to the switch's full travel, {press(t_stop):.2f} mm to the stop")
        rep.info("force", f"about {torque / a_pad:.1f} N on the pad at the click (switch {F_SWITCH:g} N x {a_sw / a_pad:.2f}, "
                          f"the nub sliding on the plunger at mu {MU:g}, the bars' twist)")
        code |= rep.finish()
    return code


if __name__ == "__main__":
    sys.exit(main())
