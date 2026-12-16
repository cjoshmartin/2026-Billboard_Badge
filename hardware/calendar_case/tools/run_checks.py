#!/usr/bin/env python3
"""Every check `make check` runs, in order. Ends with CASE OK, or the list of failures.

Run it through the Makefile (which renders the STLs it needs into build/ first):
    make check
Each entry runs one tool and says whether that tool should pass or fail. The bad fixtures are
expected to FAIL: a check that passes on its bad fixture is itself broken, and that is reported.
"""
from __future__ import annotations

import json
import pathlib
import subprocess
import sys

import trimesh

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from slice_bambu import find_app  # noqa: E402

CASE = pathlib.Path(__file__).resolve().parents[1]
B = "build"
T = "tools"
OLD = "../back_cover/billboard_back_cover.stl"
HINGE_CLEARS = ["0.25", "0.30", "0.35", "0.40"]
DT_GAPS = ["0.15", "0.20", "0.25"]
HINGE_R = "3.0"   # hinge.scad hinge_r: the axis height


def shifted(src: pathlib.Path, dst: pathlib.Path, dx: float) -> None:
    """Bad fixture for check_holes: the case moved dx mm along X."""
    m = trimesh.load(str(src), force="mesh")
    m.apply_translation([dx, 0, 0])
    m.export(dst)


def open_box(path: pathlib.Path) -> None:
    """Bad fixture for check_mesh: a box with one face missing."""
    box = trimesh.creation.box([10, 10, 10])
    box.update_faces(list(range(2, len(box.faces))))
    box.export(path)


def checks(py: str, slicer: bool):
    c = []
    # --- 1. the tools themselves, on the trivial part and on their bad fixtures
    c += [
        ("trivial part: mesh", [py, f"{T}/check_mesh.py", f"{B}/trivial.stl"], True),
        ("trivial part: print", [py, f"{T}/check_print.py", "--drop", f"{B}/trivial.stl"], True),
        ("trivial part: fit", [py, f"{T}/check_fit.py", f"{B}/trivial.stl"], True),
        ("stand: good fixture", [py, f"{T}/check_stand.py", f"{T}/fixtures/stand_ok.json"], True),
        ("bad fixture: open mesh", [py, f"{T}/check_mesh.py", f"{B}/open_box.stl"], False),
        ("bad fixture: box in the bezel", [py, f"{T}/check_fit.py", f"{B}/fit_overlap.stl"], False),
        ("bad fixture: oversized part", [py, f"{T}/check_print.py", f"{B}/oversized.stl"], False),
        ("bad fixture: 0.4 mm wall", [py, f"{T}/check_print.py", f"{B}/thin.stl"], False),
        ("bad fixture: stand that tips", [py, f"{T}/check_stand.py", f"{T}/fixtures/stand_tips.json"], False),
        ("bad fixture: tongue with no gap", dock(py, f"{B}/dt_case_nogap.stl", "0.20"), False),
        ("bad fixture: fused hinge", hinge(py, "fused", "0.30"), False),
    ]
    # --- 2. the old cover against the reference parts: it was fit-tested, so it must pass
    c += [
        ("old cover vs reference parts", [py, f"{T}/check_fit.py", OLD], True),
        ("old cover: mesh", [py, f"{T}/check_mesh.py", OLD], True),
        # Bed and volume only: its snap-lip ramps are 0.4 mm at the tip by design (see README).
        ("old cover: bed and volume", [py, f"{T}/check_print.py", "--drop", "--min-wall", "0",
                                       "--compare-cm3", "119", OLD], True),
    ]
    # --- 3. the E0 coupons
    c += [
        ("coupons: mesh (14 bodies)", [py, f"{T}/check_mesh.py", "--bodies", "14", "stl/coupons.stl"], True),
        # Walls are measured without the engraved numbers: the islands inside the digits are only
        # 0.4 mm tall and would count as thin walls. With them, only the bed fit and volume count.
        ("coupons: walls (no labels)", [py, f"{T}/check_print.py", f"{B}/coupons_nolabels.stl"], True),
        ("coupons: print", [py, f"{T}/check_print.py", "--min-wall", "0", "stl/coupons.stl"], True),
    ]
    c += [(f"hinge coupon {h}", hinge(py, h, h), True) for h in HINGE_CLEARS]
    c += [(f"dovetail coupon {g}", dock(py, f"{B}/dt_case_{g}.stl", g), True) for g in DT_GAPS]
    if slicer:
        c += [("coupons: slice on the A1, no supports, < 45 min",
               [py, f"{T}/slice_bambu.py", "--printer", "A1", "--max-minutes", "45", "stl/coupons.stl"], True)]
    c += e1(py, slicer)
    return c


def e1(py, slicer):
    """E1: the case, the wall dock and the TPU feet (case plan §2, E1 brief)."""
    info = json.loads((CASE / B / "case_info.json").read_text())
    k = info["case"]
    stop, gap, snug = str(k["hinge_stop"]), str(k["dt_clear"]), str(k["dt_snug_clear"])
    y_taper = k["Y_BOT"] + k["dt_len"] - k["dt_snug_len"] - k["dt_taper_len"]
    gaps = [k["Y_BOT"] + 40, 0.0, y_taper - 5]                       # well inside the plain gap
    snugs = [k["y_stop"] - k["dt_snug_len"] + 1, k["y_stop"] - 1]    # in the snug zone, short of the tongue's end chamfer
    band = f"{k['dt_x'] - 9:g}:{k['dt_x'] + 9:g}"
    nband = f"{-k['dt_x'] - 9:g}:{-k['dt_x'] + 9:g}"
    dock = [py, f"{T}/check_dock.py", "--case", f"{B}/case_body.stl", "--dock", f"{B}/dock_docked.stl",
            "--face-z", str(k["Z_OUT"]), "--tongue-dir", "1", "--gap", gap, "--snug", snug,
            "--touch-band", band, "--touch-band", nband]
    for y in gaps:
        dock += ["--gap-at", f"{y:g}"]
    for y in snugs:
        dock += ["--snug-at", f"{y:g}"]
    # E2a: the groove mouth's entry funnel. Docked, the tongue starts dock_gap_bot (2 mm) above the mouth; 3 mm
    # above it the gap is clear + lead * (1 - (3 - ch) / (lead_len - ch)) all round (0.85 with E2a's numbers).
    ym = 3.0
    funnel = k["dt_clear"] + k["mouth_lead"] * (1 - (ym - k["mouth_ch"]) / (k["mouth_lead_len"] - k["mouth_ch"]))
    mouth = [py, f"{T}/check_dock.py", "--dock", f"{B}/dock_docked.stl", "--face-z", str(k["Z_OUT"]),
             "--tongue-dir", "1", "--gap", f"{funnel:.3f}", "--gap-at", f"{k['Y_BOT'] + ym:g}"]
    buttons = [py, f"{T}/check_buttons.py", "--info", f"{B}/case_info.json", "--dock", f"{B}/dock_docked.stl"]
    c = [
        # the new checks' own bad fixtures
        ("bad fixture: rib over the battery", [py, f"{T}/check_fit.py", "--ref-dir", f"{B}/keepout", f"{B}/bad_rib.stl"], False),
        ("bad fixture: a window over the PCB band", [py, f"{T}/check_cover.py", "--info", f"{B}/case_info.json",
                                                     f"{B}/open_band.stl"], False),
        ("bad fixture: holes 0.5 mm off", [py, f"{T}/check_holes.py", "--info", f"{B}/case_info.json", f"{B}/case_shifted.stl"], False),
        # E2b: the old top-edge levers (4.5:1 and 2.4:1, 0.12 / 0.23 mm of travel), a nub with no pre-gap, no stop
        ("bad fixture: E1's top-edge levers (force ratio, pad travel)",
         [py, f"{T}/check_buttons.py", "--geometry", f"{T}/fixtures/e1_levers.json"], False),
        ("bad fixture: side buttons with no pre-gap", buttons + ["--buttons", f"{B}/case_buttons_nogap.stl",
                                                               "--fixed", f"{B}/case_fixed.stl"], False),
        ("bad fixture: side buttons with no stop block", buttons + ["--buttons", f"{B}/case_buttons.stl",
                                                                  "--fixed", f"{B}/case_fixed_nostop.stl"], False),
        ("bad fixture: dock touching outside the dovetails", dock + ["--relief", "1.5"], False),
        ("bad fixture: E1's groove mouth (no entry funnel)", mouth + ["--case", f"{B}/case_e1_mouth.stl"], False),
        # the parts: clean meshes, bed, walls, volume and grams
        ("case: mesh (2 bodies: case + leg)", [py, f"{T}/check_mesh.py", "--bodies", "2", "stl/calendar_case.stl"], True),
        ("wall dock: mesh", [py, f"{T}/check_mesh.py", "stl/wall_dock.stl"], True),
        ("TPU feet: mesh (2 bodies)", [py, f"{T}/check_mesh.py", "--bodies", "2", "stl/tpu_feet.stl"], True),
        ("case: bed, volume vs the old cover", [py, f"{T}/check_print.py", "--min-wall", "0", "--compare-cm3", "119",
                                                "stl/calendar_case.stl"], True),
        ("case: walls (no engraving)", [py, f"{T}/check_print.py", f"{B}/case_nolabels.stl"], True),
        ("wall dock: bed, volume", [py, f"{T}/check_print.py", "--min-wall", "0", "stl/wall_dock.stl"], True),
        ("wall dock: walls (no engraving)", [py, f"{T}/check_print.py", f"{B}/dock_nolabels.stl"], True),
        ("TPU feet: bed, walls", [py, f"{T}/check_print.py", "stl/tpu_feet.stl"], True),
        # fit: zero interference with every reference part, and the keep-outs
        ("case covers the whole back, PCB band included (E-D26)",
         [py, f"{T}/check_cover.py", "--info", f"{B}/case_info.json", f"{B}/case_case.stl"], True),
        ("case vs reference parts", [py, f"{T}/check_fit.py", f"{B}/case_case.stl"], True),
        ("case vs battery and lead keep-outs", [py, f"{T}/check_fit.py", "--ref-dir", f"{B}/keepout", f"{B}/case_case.stl"], True),
        ("leg open at the stop vs reference parts", [py, f"{T}/check_fit.py", f"{B}/case_leg_open.stl"], True),
        # the stand
        (f"stand hinge: gap {k['hinge_clear']}, swings free, stop {stop}",
         [py, f"{T}/check_hinge.py", "--back", f"{B}/hinge_case_fixed.stl", "--leg", f"{B}/hinge_case_leg.stl",
          "--axis-z", HINGE_R, "--clear", str(k["hinge_clear"]), "--stop", stop], True),
    ]
    c += [(f"stand: {v}", [py, f"{T}/check_stand.py", f"{B}/stand_{v}.json"], True)
          for v in ("estimate", "top_heavy", "low_front")]
    c += [
        ("side buttons: clear at rest with the pre-gap, ratio <= 1, travel, hard stop, docked (E-D28)",
         buttons + ["--buttons", f"{B}/case_buttons.stl", "--fixed", f"{B}/case_fixed.stl"], True),
        ("button test pieces: mesh (one body each)", [py, f"{T}/check_mesh.py", "stl/button_coupon_A.stl"], True),
        ("button test piece U: mesh", [py, f"{T}/check_mesh.py", "stl/button_coupon_U.stl"], True),
        ("button test pieces: bed, walls", [py, f"{T}/check_print.py", "--min-wall", "0", "stl/button_coupon_A.stl"], True),
        ("RESET and BOOT holes", [py, f"{T}/check_holes.py", "--info", f"{B}/case_info.json", f"{B}/case_case.stl"], True),
        ("docked: dovetails, contact, leg, feet, USB cable, lift 0..140 mm",
         dock + ["--with-case", f"{B}/case_leg_play.stl", "--with-case", f"{B}/feet_in_place.stl",
                 "--with-case", f"{B}/usb_cable.stl", "--sweep", "140", "--sweep-step", "2"], True),
        (f"groove mouths: entry funnel, gap {funnel:.2f} 3 mm in (E2a)", mouth + ["--case", f"{B}/case_body.stl"], True),
        ("USB cable vs the case and the badge (docked, plugged in)",
         [py, f"{T}/check_fit.py", "--skip", "usb_plug", "--ref-dir", f"{B}/cable_refs", f"{B}/usb_cable.stl"], True),
    ]
    if slicer:
        c += [("case: slice on the A1, no supports", [py, f"{T}/slice_bambu.py", "--printer", "A1", "stl/calendar_case.stl"], True),
              ("wall dock: slice on the A1, no supports", [py, f"{T}/slice_bambu.py", "--printer", "A1", "stl/wall_dock.stl"], True),
              ("TPU feet: slice on the A1 (TPU 95A HF), no supports",
               [py, f"{T}/slice_bambu.py", "--printer", "A1", "--filament", "Bambu TPU 95A HF @BBL A1", "stl/tpu_feet.stl"], True),
              ("button test pieces: slice on the A1 together, no supports, < 30 min",
               [py, f"{T}/slice_bambu.py", "--printer", "A1", "--max-minutes", "30", "stl/button_coupon_A.stl",
                "stl/button_coupon_U.stl"], True),
              ("all-in-one project: every plate slices with its filament, no supports; the case's brim ears off the grooves",
               [py, f"{T}/project_all.py", "--check", "--info", f"{B}/case_info.json", "3mf/calendar_case_all.3mf"], True)]
    return c


def hinge(py, name, clear):
    return [py, f"{T}/check_hinge.py", "--back", f"{B}/hinge_back_{name}.stl", "--leg", f"{B}/hinge_leg_{name}.stl",
            "--axis-z", HINGE_R, "--clear", clear, "--stop", "40"]


def dock(py, case_stl, gap):
    # coupons.scad: groove 40 mm long, lead-in 0.6, taper from 32 to 35, snug zone 35..40;
    # the tongue (y 10..40) has a 0.6 chamfer on its top end, so the last snug section is at 39.
    return [py, f"{T}/check_dock.py", "--case", case_stl, "--dock", f"{B}/dt_dock.stl",
            "--face-z", "0", "--tongue-dir", "1", "--gap", gap, "--gap-at", "15", "--gap-at", "30",
            "--snug", "0.05", "--snug-at", "36", "--snug-at", "39", "--sweep", "30"]


def main() -> int:
    py = sys.executable
    (CASE / B).mkdir(exist_ok=True)
    open_box(CASE / B / "open_box.stl")
    shifted(CASE / B / "case_case.stl", CASE / B / "case_shifted.stl", 0.5)
    # the plugged-in cable is checked against the case and every reference part but the plug itself
    refs = CASE / B / "cable_refs"
    refs.mkdir(exist_ok=True)
    for f in list((CASE / "reference").glob("*.stl")) + [CASE / B / "case_body.stl"]:
        (refs / f.name).write_bytes(f.read_bytes())
    slicer = find_app() is not None
    failures = []
    for name, cmd, should_pass in checks(py, slicer):
        print(f"\n### {name}  (expect {'PASS' if should_pass else 'FAIL'})", flush=True)
        proc = subprocess.run(cmd, cwd=CASE, capture_output=True, text=True)
        print(proc.stdout, end="")
        print(proc.stderr, end="", file=sys.stderr)
        rc = proc.returncode
        passed = rc == 0
        if rc not in (0, 1) or "Traceback (most recent call last)" in proc.stderr:
            failures.append(f"{name} (tool error, exit {rc})")
        elif passed != should_pass:
            failures.append(name + ("" if should_pass else " (bad fixture was NOT rejected)"))
    if not slicer:
        print("\n(slice skipped: Bambu Studio not installed)")
    print("\n" + "=" * 60)
    if failures:
        print("CASE PROBLEMS:")
        for f in failures:
            print("  -", f)
        return 1
    print("CASE OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
