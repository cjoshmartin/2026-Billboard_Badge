#!/usr/bin/env python3
"""Slice parts with the Bambu Studio CLI to check "no supports" and the print time.

    python tools/slice_bambu.py stl/coupons.stl                 # Josh's A1, 0.20 mm Standard, Bambu PLA Basic
    python tools/slice_bambu.py stl/coupons.stl --printer P1S --max-minutes 45
    python tools/slice_bambu.py stl/tpu_feet.stl --filament "Bambu TPU 95A HF @BBL A1"   # another filament

Bambu Studio's own profiles inherit from each other; its CLI wants full ones, so this script
flattens the system profiles that ship inside the app, turns supports off, and slices. It reads
the time and filament from the sliced project and the warnings from the CLI's result.json.
Supports are OFF, so a part that needs them shows up as a slicer warning ("floating cantilever",
"floating regions"), which fails the check.

Needs Bambu Studio installed (brew install --cask bambu-studio). Exit 0 = sliced, no warnings,
and within --max-minutes if given. Exit 3 = Bambu Studio not found (make check skips it then).
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile
import zipfile

APP_CANDIDATES = [
    pathlib.Path.home() / "Applications/BambuStudio.app",
    pathlib.Path("/Applications/BambuStudio.app"),
]
PRINTERS = {   # printer -> (machine profile, process profile, filament profile)
    "P1S": ("Bambu Lab P1S 0.4 nozzle", "0.20mm Standard @BBL X1C", "Bambu PLA Basic @BBL P1S 0.4 nozzle"),
    "X1C": ("Bambu Lab X1 Carbon 0.4 nozzle", "0.20mm Standard @BBL X1C", "Bambu PLA Basic @BBL X1C"),
    "A1": ("Bambu Lab A1 0.4 nozzle", "0.20mm Standard @BBL A1", "Bambu PLA Basic @BBL A1"),
}


def find_app() -> pathlib.Path | None:
    env = os.environ.get("BAMBU_STUDIO_APP")
    for p in ([pathlib.Path(env)] if env else []) + APP_CANDIDATES:
        if (p / "Contents/MacOS/BambuStudio").exists():
            return p
    return None


def profile_index(root: pathlib.Path) -> dict[str, pathlib.Path]:
    idx = {}
    for kind in ("machine", "process", "filament"):
        for f in (root / kind).glob("*.json"):
            try:
                name = json.loads(f.read_text()).get("name")
            except (json.JSONDecodeError, UnicodeDecodeError):
                continue
            if name:
                idx.setdefault(name, f)
    return idx


def flatten(name: str, idx: dict[str, pathlib.Path]) -> dict:
    data = json.loads(idx[name].read_text())
    parent = data.get("inherits")
    merged = flatten(parent, idx) if parent else {}
    merged.update({k: v for k, v in data.items() if k != "inherits"})
    return merged


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+", type=pathlib.Path)
    ap.add_argument("--printer", choices=sorted(PRINTERS), default="A1")  # Josh's printer (2026-12-14)
    ap.add_argument("--max-minutes", type=float, default=0.0)
    ap.add_argument("--filament", help="filament profile name (default: Bambu PLA Basic for the printer)")
    ap.add_argument("--out", type=pathlib.Path, help="where to keep the sliced .3mf (default: a temp dir)")
    ap.add_argument("--project", type=pathlib.Path,
                    help="don't slice: write an arranged Bambu Studio project (.3mf) with these settings here")
    args = ap.parse_args()

    app = find_app()
    if app is None:
        print("slice: Bambu Studio not found (brew install --cask bambu-studio); skipped")
        return 3
    root = app / "Contents/Resources/profiles/BBL"
    idx = profile_index(root)
    m_name, p_name, f_name = PRINTERS[args.printer]
    f_name = args.filament or f_name
    if f_name not in idx:
        print(f"slice: no filament profile named {f_name!r}", file=sys.stderr)
        return 2
    machine, process, filament = flatten(m_name, idx), flatten(p_name, idx), flatten(f_name, idx)
    # Keep the system names: the CLI checks that the process and filament list the printer.
    process["enable_support"] = "0"

    work = pathlib.Path(tempfile.mkdtemp(prefix="slice-"))
    paths = {}
    for key, prof in (("machine", machine), ("process", process), ("filament", filament)):
        paths[key] = work / f"{key}.json"
        paths[key].write_text(json.dumps(prof, indent=1))
    out_dir = args.out or work
    out_dir.mkdir(parents=True, exist_ok=True)
    out_3mf = out_dir / (args.files[0].stem + f".{args.printer}.sliced.3mf")
    if args.project:
        return write_project(app, paths, args, work)

    cmd = [str(app / "Contents/MacOS/BambuStudio"),
           "--load-settings", f"{paths['machine']};{paths['process']}",
           "--load-filaments", str(paths["filament"]),
           "--curr-bed-type", "Textured PEI Plate", "--arrange", "1", "--slice", "0", "--debug", "1",
           "--outputdir", str(out_dir), "--export-3mf", out_3mf.name,
           *[str(f.resolve()) for f in args.files]]
    print(f"== slice {', '.join(f.name for f in args.files)} on a {args.printer} ({p_name}, {f_name}, supports off)")
    proc = subprocess.run(cmd, capture_output=True, text=True, cwd=out_dir)
    result = out_dir / "result.json"
    res = json.loads(result.read_text()) if result.exists() else {}
    if proc.returncode != 0 or not out_3mf.exists():
        print(f"  FAIL  Bambu Studio returned {proc.returncode}: {res.get('error_string', '')}")
        print("\n".join(proc.stderr.strip().splitlines()[-15:]))
        return 1

    with zipfile.ZipFile(out_3mf) as z:
        info = z.read("Metadata/slice_info.config").decode()
    secs = sum(int(v) for v in re.findall(r'key="prediction" value="(\d+)"', info))
    grams = sum(float(v) for v in re.findall(r'key="weight" value="([\d.]+)"', info))
    warnings = re.findall(r'<warning msg="([^"]*)"[^>]*>', info)
    warnings += [pl["warning_message"] for pl in res.get("sliced_plates", []) if pl.get("warning_message")]
    # Only geometry warnings fail the check; others (e.g. the A1's timelapse note) are reported.
    other = [w for w in warnings if not re.search(r"floating|cantilever|support generation|overhang", w, re.I)]
    warnings = [w for w in warnings if w not in other]
    support = re.findall(r'key="support_used" value="(\w+)"', info)
    code = 0
    mins = secs / 60
    ok_time = not args.max_minutes or mins <= args.max_minutes
    print(f"  {'PASS' if ok_time else 'FAIL'}  print time                         {mins:.0f} min"
          + (f" (max {args.max_minutes:g})" if args.max_minutes else ""))
    code |= 0 if ok_time else 1
    print(f"  info  filament                           {grams:.1f} g")
    print(f"  {'PASS' if not warnings else 'FAIL'}  no support warnings                "
          + ("; ".join(sorted(set(warnings))) if warnings else "none"))
    code |= 1 if warnings else 0
    if other:
        print(f"  info  other slicer notes                 {'; '.join(sorted(set(other)))}")
    if support:
        print(f"  info  support_used                       {', '.join(support)}")
    print(f"  info  sliced project                     {out_3mf}")
    print(f"  -> slice: {'OK' if code == 0 else 'FAILED'}")
    return code


def write_project(app, paths, args, work) -> int:
    """An arranged, unsliced Bambu Studio project: one object per input file, named after it."""
    target = args.project.resolve()
    cmd = [str(app / "Contents/MacOS/BambuStudio"),
           "--load-settings", f"{paths['machine']};{paths['process']}",
           "--load-filaments", str(paths["filament"]),
           "--curr-bed-type", "Textured PEI Plate", "--arrange", "1", "--debug", "1",
           "--outputdir", str(work), "--export-3mf", "project.3mf",
           *[str(f.resolve()) for f in args.files]]
    proc = subprocess.run(cmd, capture_output=True, text=True, cwd=work)
    out = work / "project.3mf"
    if proc.returncode != 0 or not out.exists():
        print(f"slice: Bambu Studio couldn't write the project ({proc.returncode})", file=sys.stderr)
        print("\n".join(proc.stderr.strip().splitlines()[-15:]), file=sys.stderr)
        return 1
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(out.read_bytes())
    print(f"wrote {target} ({len(args.files)} objects, {args.printer}, {args.filament or 'Bambu PLA Basic'}, supports off)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
