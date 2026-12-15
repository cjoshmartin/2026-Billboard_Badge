#!/usr/bin/env python3
"""One Bambu Studio project with every part, one named plate each (Josh, 2026-12-14).

    python tools/project_all.py 3mf/calendar_case_all.3mf            # write the project
    python tools/project_all.py --check 3mf/calendar_case_all.3mf    # slice every plate: time, grams, warnings

Plate 1 "Case" (stl/calendar_case.stl, filament 1: Bambu PLA Basic, with brim ears at its corners and
its groove mouths: tools/brim_ears.py, E2a), plate 2 "Wall dock"
(stl/wall_dock.stl, PLA), plate 3 "TPU feet" (stl/tpu_feet.stl, filament 2: Bambu TPU 95A HF).
Printer: Bambu Lab A1 0.4 nozzle, process 0.20mm Standard @BBL A1, supports off, Textured PEI.
Built with the CLI's --load-assemble-list from the system profiles that ship inside the app
(flattened, as slice_bambu.py does). Which spool feeds which filament (TPU: the external spool) is
chosen in the print dialog when a plate is sent; a project file can't fix it.
Exit 0 = written (or, with --check, every plate sliced with no support warnings).
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import subprocess
import sys
import tempfile
import zipfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from slice_bambu import PRINTERS, find_app, flatten, profile_index  # noqa: E402
import brim_ears  # noqa: E402

CASE = pathlib.Path(__file__).resolve().parents[1]
PRINTER = "A1"
PLA = "Bambu PLA Basic @BBL A1"
TPU = "Bambu TPU 95A HF @BBL A1"
PLATES = [  # (plate name, STL, filament number: 1 = PLA, 2 = TPU)
    ("Case", "stl/calendar_case.stl", 1),
    ("Wall dock", "stl/wall_dock.stl", 1),
    ("TPU feet", "stl/tpu_feet.stl", 2),
]


def profiles(app, work: pathlib.Path):
    idx = profile_index(app / "Contents/Resources/profiles/BBL")
    m_name, p_name, _ = PRINTERS[PRINTER]
    out = {}
    for key, name in (("machine", m_name), ("process", p_name), ("pla", PLA), ("tpu", TPU)):
        prof = flatten(name, idx)
        if key == "process":
            prof["enable_support"] = "0"
        out[key] = work / f"{key}.json"
        out[key].write_text(json.dumps(prof, indent=1))
    return out


def fix_filament_lists(src: pathlib.Path, dst: pathlib.Path, n: int) -> None:
    """The CLI (02.09.02.62) writes some per-filament project keys (filament_map, filament_colour,
    filament_nozzle_map, ...) with one entry though the project has n filaments, and then won't slice
    the plate that uses filament 2 ("grouping result does not cover filament 1"). Repeat the first
    entry for the others (the A1 has one extruder: every filament maps to it); TPU gets its own colour."""
    with zipfile.ZipFile(src) as zin, zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename == "Metadata/project_settings.config":
                cfg = json.loads(data)
                n = len(cfg["filament_settings_id"])
                for key, val in cfg.items():
                    if (key.startswith("filament_") or key.startswith("default_filament_")) \
                            and isinstance(val, list) and len(val) == 1 and n > 1:
                        cfg[key] = val * n
                cfg["filament_colour"] = ["#00AE42", "#2B2B2B"][:n]   # PLA green, TPU dark grey
                # flush volumes sized for n filaments (each plate uses one, so nothing is flushed)
                cfg["flush_volumes_matrix"] = ["0" if i == j else "280" for i in range(n) for j in range(n)]
                cfg["flush_volumes_vector"] = ["140"] * (2 * n)
                data = json.dumps(cfg, indent=4).encode()
            zout.writestr(item, data)


def write(app, target: pathlib.Path, info: pathlib.Path) -> int:
    work = pathlib.Path(tempfile.mkdtemp(prefix="project-"))
    prof = profiles(app, work)
    plates = [{"plate_name": name, "need_arrange": True,
               "objects": [{"path": str((CASE / stl).resolve()), "count": 1, "filaments": [fil]}]}
              for name, stl, fil in PLATES]
    (work / "assemble.json").write_text(json.dumps({"plates": plates}, indent=1))
    cmd = [str(app / "Contents/MacOS/BambuStudio"),
           "--load-settings", f"{prof['machine']};{prof['process']}",
           "--load-filaments", f"{prof['pla']};{prof['tpu']}",
           "--curr-bed-type", "Textured PEI Plate", "--load-assemble-list", str(work / "assemble.json"),
           "--debug", "1", "--outputdir", str(work), "--export-3mf", "project.3mf"]
    proc = subprocess.run(cmd, capture_output=True, text=True, cwd=work)
    out = work / "project.3mf"
    if proc.returncode != 0 or not out.exists():
        print(f"project_all: Bambu Studio returned {proc.returncode}", file=sys.stderr)
        print("\n".join(proc.stderr.strip().splitlines()[-15:]), file=sys.stderr)
        return 1
    target.parent.mkdir(parents=True, exist_ok=True)
    fixed = work / "fixed.3mf"
    fix_filament_lists(out, fixed, len({p[2] for p in PLATES}))
    case = json.loads(info.read_text())["case"]
    brim_ears.apply(fixed, target, brim_ears.ear_points(case), object_index=1)   # plate 1's case only
    print(f"wrote {target}: {len(PLATES)} plates ({', '.join(p[0] for p in PLATES)}), {PRINTER}, PLA + TPU, supports off, "
          f"{len(brim_ears.ear_points(case))} brim ears on the case")
    return 0


def case_to_bed(sliced: pathlib.Path):
    """The plate-1 case's offset from its STL's XY to bed coordinates in a sliced project."""
    import numpy as np
    import trimesh
    with zipfile.ZipFile(sliced) as z:
        model = z.read("3D/3dmodel.model").decode()
        ms = z.read("Metadata/model_settings.config").decode()
    obj = re.search(r'<object id="(\d+)">.*?</object>', ms, re.S)
    item = re.search(rf'<item objectid="{obj.group(1)}"[^>]*transform="([^"]+)"', model)
    it = [float(v) for v in item.group(1).split()]
    mat = [float(v) for v in re.search(r'key="matrix" value="([^"]+)"', obj.group(0)).group(1).split()]
    stl = trimesh.load(CASE / PLATES[0][1])
    centre = stl.bounds.mean(axis=0)            # the project stores the mesh centred on its bounding box
    return np.array([it[9] + mat[3] - centre[0], it[10] + mat[7] - centre[1]])


def check_brim(sliced: pathlib.Path, gcode: str, info: pathlib.Path) -> tuple[bool, str]:
    """Plate 1: the brim ears are there, inside the bed, and none of the brim is in a groove's slot."""
    pts = brim_ears.first_layer_brim(gcode)
    if not pts:
        return False, "no brim on the first layer"
    case = json.loads(info.read_text())["case"]
    off = case_to_bed(sliced)
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    in_bed = min(xs) >= 0 and min(ys) >= 0 and max(xs) <= 256 and max(ys) <= 256
    bad = [p for p in pts for (x0, x1, y0, y1) in brim_ears.mouth_zones(case)
           if x0 <= p[0] - off[0] <= x1 and y0 <= p[1] - off[1] <= y1]
    ok = in_bed and not bad
    return ok, (f"brim ears: {len(pts) // 2} moves, bed x {min(xs):.1f}..{max(xs):.1f} y {min(ys):.1f}..{max(ys):.1f}"
                f"{'' if in_bed else ' (OFF THE BED)'}, {len(bad)} points in the grooves' slots")


def check(app, project: pathlib.Path, info_json: pathlib.Path) -> int:
    work = pathlib.Path(tempfile.mkdtemp(prefix="project-slice-"))
    cmd = [str(app / "Contents/MacOS/BambuStudio"), "--slice", "0", "--debug", "1",
           "--outputdir", str(work), "--export-3mf", "sliced.3mf", str(project.resolve())]
    proc = subprocess.run(cmd, capture_output=True, text=True, cwd=work)
    sliced = work / "sliced.3mf"
    print(f"== slice every plate of {project.name}")
    if proc.returncode != 0 or not sliced.exists():
        print(f"  FAIL  Bambu Studio returned {proc.returncode}")
        print("\n".join(proc.stderr.strip().splitlines()[-15:]))
        return 1
    with zipfile.ZipFile(sliced) as z:
        info = z.read("Metadata/slice_info.config").decode()
        settings = json.loads(z.read("Metadata/project_settings.config"))
        names = {}
        if "Metadata/model_settings.config" in z.namelist():
            ms = z.read("Metadata/model_settings.config").decode()
            for plate in re.findall(r"<plate>(.*?)</plate>", ms, re.S):
                i = re.search(r'key="plater_id" value="(\d+)"', plate)
                n = re.search(r'key="plater_name" value="([^"]*)"', plate)
                if i:
                    names[int(i.group(1))] = n.group(1) if n else ""
    code = 0
    for plate in re.findall(r"<plate>(.*?)</plate>", info, re.S):
        idx = int(re.search(r'key="index" value="(\d+)"', plate).group(1))
        secs = int(re.search(r'key="prediction" value="(\d+)"', plate).group(1))
        w = re.search(r'key="weight" value="([\d.]+)"', plate)
        grams = float(w.group(1)) if w else sum(float(g) for g in re.findall(r'used_g="([\d.]+)"', plate))
        # Which filament's settings the plate sliced with: its bed temperature. (The CLI's slice info
        # names filament 1 for a filament-2 plate and leaves the tool unmapped, T255, until the print
        # dialog maps a spool.)
        with zipfile.ZipFile(sliced) as z:
            gcode = z.read(f"Metadata/plate_{idx}.gcode").decode(errors="replace")
        bed = re.search(r"^M190 S(\d+)", gcode, re.M)
        temps = settings.get("textured_plate_temp", [])
        fil = [settings["filament_settings_id"][i] for i, t in enumerate(temps) if bed and t == bed.group(1)]
        warn = [w for w in re.findall(r'<warning msg="([^"]*)"', plate)
                if re.search(r"floating|cantilever|support generation|overhang", w, re.I)]
        support = re.findall(r'key="support_used" value="(\w+)"', plate)
        ok = not warn and "true" not in support
        code |= 0 if ok else 1
        want = [PLA, PLA, TPU][idx - 1] if idx <= 3 else None
        ok = ok and fil == [want]
        code |= 0 if ok else 1
        print(f"  {'PASS' if ok else 'FAIL'}  plate {idx} {names.get(idx, '')!r:12s} {secs / 60:4.0f} min  {grams:5.1f} g  "
              f"{', '.join(fil) or '?'} (bed {bed.group(1) if bed else '?'} C)  "
              f"{'no support warnings' if not warn else '; '.join(warn)}")
        if idx == 1:
            bok, msg = check_brim(sliced, gcode, info_json)
            code |= 0 if bok else 1
            print(f"  {'PASS' if bok else 'FAIL'}  plate 1 {msg}")
        elif brim_ears.first_layer_brim(gcode):
            print(f"  info  plate {idx} has a brim (the slicer's auto brim)")
    print(f"  info  printer {settings.get('printer_settings_id')}, process {settings.get('print_settings_id')}, "
          f"filaments {settings.get('filament_settings_id')}, supports {settings.get('enable_support')}, "
          f"bed {settings.get('curr_bed_type')}")
    print(f"  -> slice: {'OK' if code == 0 else 'FAILED'}")
    return code


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project", type=pathlib.Path)
    ap.add_argument("--check", action="store_true", help="slice every plate of an existing project instead")
    ap.add_argument("--info", type=pathlib.Path, default=CASE / "build/case_info.json",
                    help="the model's numbers (make build/case_info.json), for the case's brim ears")
    args = ap.parse_args()
    app = find_app()
    if app is None:
        print("project_all: Bambu Studio not found (brew install --cask bambu-studio); skipped")
        return 3
    return check(app, args.project, args.info) if args.check else write(app, args.project, args.info)


if __name__ == "__main__":
    sys.exit(main())
