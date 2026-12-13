# Calendar case, stand and wall dock

The new back for the calendar badge: a thin case with a folding stand, and a wall dock it slides onto. The plan is [`docs/case-plan.md`](../../docs/case-plan.md). This folder is built in three phases: E0 (tools, reference parts, test coupons), E1 (the case and dock), E2 (print and fit).

**Status: E0.** The tools, the reference parts and the test coupons are here. The case and the dock come in E1.

![The coupon plate](previews/coupons.png)

## Files

| Path | What |
|---|---|
| `dovetail.scad` | The sliding dovetail joint (groove and tongue), every parameter at the top. Used by the coupons now, and by the case and dock in E1. |
| `hinge.scad` | The print-in-place hinge with its 40° stop. Used by the coupons now, and by the case's stand in E1. |
| `coupons.scad` | E0's test prints: four hinges (0.25, 0.30, 0.35, 0.40 mm) and three dovetails (0.15, 0.20, 0.25 mm). |
| `3mf/coupons.3mf` | **Open this to print the coupons.** A Bambu Studio project: PLA, 0.20 mm, no supports, all ten pieces on one plate. |
| `stl/` | The coupons as STLs: the whole plate, and each piece. |
| `reference/` | The badge as STLs, in the old cover's coordinates: bezel, PCB with its back-side parts, display, display flex loops, battery block, USB-C plug. `placement.json` lists each one's bounds. |
| `previews/` | PNGs: the plate, a hinge open at its stop, hinge sections, a dovetail section, the old cover over the reference parts. |
| `tools/` | The checks and helpers (below). |
| `Makefile` | `make stl`, `3mf`, `previews`, `check`, `all`, `reference`. |

## Setup

* **OpenSCAD 2026.10.11** (a snapshot build, for the fast manifold backend). Homebrew's plain `openscad` cask is 2021.01 and is disabled (it fails the macOS Gatekeeper check), so:
  ```sh
  brew install --cask openscad@snapshot
  # if your Homebrew installs apps to a folder that needs sudo:
  HOMEBREW_CASK_OPTS="--appdir=$HOME/Applications" brew install --cask openscad@snapshot
  ```
  The Makefile checks the version (`make openscad-version`).
* **Python**: the repo's `.venv` with `tools/requirements.txt` (build123d, trimesh, manifold3d, shapely, …):
  ```sh
  .venv/bin/python -m pip install -r hardware/calendar_case/tools/requirements.txt
  ```
  The Makefile finds `.venv` at the repo root, or two levels up from a phase worktree.
* **Bambu Studio** (optional): `brew install --cask bambu-studio`. With it, `make 3mf` writes a proper Bambu Studio project and `make check` slices the coupons to check "no supports, under 45 min". Without it, `make 3mf` writes OpenSCAD's plain 3MF and the slice check is skipped. Tested with Bambu Studio 02.09.02.62.

## Building and checking

Run everything from this folder:

```sh
cd hardware/calendar_case
make check      # renders what it needs into build/, runs every check, ends with CASE OK
make all        # stl, 3mf, previews and check
make reference  # rebuild reference/*.stl from the STEP files (about a minute)
```

`make check` runs `tools/run_checks.py`. It checks the tools first, then the old cover, then the coupons:

1. **The tools.** Each check runs on a trivial part (`tools/fixtures/trivial.scad`, which must pass) and on a bad fixture made to fail it: an open mesh, a box cut into the bezel, a 250 mm part, a 0.4 mm wall, a stand that tips, a tongue with no gap, a fused hinge. A check that passes its bad fixture is reported as broken.
2. **The old back cover** (`hardware/back_cover/`, fit-tested at Supercon) against the reference parts: zero overlap with every one of them. This is what shows the reference parts are in the right place.
3. **The coupons**: clean meshes; bed fit and walls; each hinge's printed gap, free swing and stop angle; each dovetail's gap, snug zone and slide; and a Bambu Studio slice (no support warnings, under 45 min).

Each tool also runs on its own (`--help` on any of them):

| Tool | Checks |
|---|---|
| `tools/check_fit.py PART.stl` | Overlap between a part (in the badge's coordinates) and every reference part. Must be ≤ 0.05 mm³. |
| `tools/check_mesh.py PART.stl` | Watertight, no non-manifold edges, consistent winding, positive volume, one body (`--bodies N` for print-in-place parts). |
| `tools/check_print.py PART.stl` | Fits 240 × 240 mm, sits flat on the bed, walls ≥ 0.8 mm (ray casts from points spread over the surface), volume and grams of PLA. `--compare-cm3 119` compares with the old cover. |
| `tools/check_dock.py --case --dock …` | The docked case and dock touch only (no overlap); the tongue's gap at chosen heights; the snug zone still clear but as tight as designed; parts that move with the case (USB plug, folded leg) miss the dock; lifting the case off never binds. |
| `tools/check_stand.py stand.json` | The lean at the hinge stop (20° ± 1°) and the centre of mass inside the footprint with a margin. The JSON format is in the script's help. |
| `tools/check_hinge.py --back --leg …` | A hinge's printed gap, that it swings free to its stop, and the stop angle. |
| `tools/slice_bambu.py PART.stl` | Slices with Bambu Studio's CLI (P1S, X1C or A1; 0.20 mm Standard; Bambu PLA Basic; supports off): print time, grams, and any "floating" or "cantilever" warning. `--project OUT.3mf` writes an arranged project instead. |
| `tools/step_to_stl.py` | Writes `reference/` from the STEP files. `--battery L,W,T --battery-at X,Y` sets the battery block. |

## Coordinates

* **Badge frame** (everything in `reference/`, and the case and dock when assembled): mm, origin at the bezel's centre, X as seen from the front, +Y toward the lanyard holes, Z 0 = back face of the bezel, +Z toward the viewer. The same as `hardware/back_cover/`.
* **`dovetail.scad`**: Y is the slide axis (groove mouth at y 0, stop at y = len), z 0 is the face where case and dock meet, and both parts print with that face down. The groove cuts into +Z; the tongue stands on z 0. The case slides down (−Y) onto the dock and lifts up off it.
* **`hinge.scad`**: the axis runs along X at (y 0, z = `hinge_r`), the back on +Y, the leg on −Y, outer face on the bed. The leg opens by turning so its free end goes to −Z.

## Reference parts

Made by `tools/step_to_stl.py` from `hardware/billboard_mockup-Frame.step` and `hardware/billboard_pcb/billboard_pcb.step`, through the old cover's own `badge_reference()` so they sit exactly where the old cover's fit check put them. Each STL is one watertight body (the solids are unioned with manifold3d; 26 zero-volume pads in the PCB STEP are skipped, and one PCB solid whose mesh wasn't closed is replaced by its convex hull).

| File | What | Bounds (mm) |
|---|---|---|
| `bezel.stl` | Printed front bezel, 227.6 × 167.12 × 5 | Z 0 … 5 |
| `display.stl` | E-paper panel block in the bezel's pocket | Z 0 … 3 |
| `pcb.stl` | PCB with its parts, plus blocks for the parts the STEP has no model for (tact switches, power slide, USB-C, J1, RESET, BOOT, SAO tails) | Z −7.2 … 2.1 |
| `display_flex.stl` | The two display flex loops | Z −6.05 … 0 |
| `usb_plug.stl` | A typical straight USB-C plug's overmold, 12.4 × 25 × 6, as the old cover's check used | x −10.2…2.2, y 30…55 |
| `battery_505060.stl` | The 505060P with its protection board, **placeholder 64 × 50 × 5.5** until Josh measures it, centred at (−4, −22) between the leg arms below the USB-C window | Z −5.5 … 0 |

Found while checking them:
* The deepest part on the PCB's back is the battery connector **J1, down to Z −7.2** (5.6 mm tall), not 6.6. The old cover has a hole over it.
* The old cover's snap lips end in a 0.4 mm flat with a 45° ramp, so its lip tips are thinner than 0.8 mm. `check_print.py` reports about 300 mm² of it; `make check` only checks the old cover's bed fit and volume (118.84 cm³, ~147 g).

## The coupons

All ten pieces print flat on one plate in PLA, with no supports. Bambu Studio's CLI estimates (0.20 mm Standard, Bambu PLA Basic, 2026-12-14): **42 min on a P1S or X1C, 45 min on an A1** (the A1 figure includes its start-up routine), 16 g of filament.

**Hinges** (`coupon_hinge_*.stl`): an 18 mm slice of the stand's hinge, a back stub and a stub leg, with the clearance engraved on the leg. The knuckles are 6 mm across (`hinge_r` 3.0) with a 2.5 mm pin. At each end a stop segment has two flat faces that meet when the leg is open 40°. `check_hinge.py` confirms each one prints with its gap all round, swings free to 39.5°, and stops at 40.0°.
* Break it free by bending the leg gently back and forth until it turns.
* A good one turns smoothly, stays where you leave it, and hits a firm stop at about 40°.

**Dovetails** (`coupon_dovetail_groove_*.stl`, `coupon_dovetail_tongue.stl`): a groove block 18 × 43 × 3.6 mm (as thick as the case's groove strip) with the gap engraved, and a 30 mm tongue on a thin plate. The groove has the lead-in, the gap for most of its length, a 3 mm taper, then 5 mm at 0.05 mm before the closed end. The gap is all in the groove, so **any tongue fits any groove**.
* Slide a tongue in from the groove's open end until it stops.
* A good one slides in without forcing, grips over the last few mm, and doesn't rattle.

## Joint numbers (`dovetail.scad` defaults)

| Parameter | Value | Note |
|---|---|---|
| Tongue neck | 8.0 wide, 0.8 tall | Sleeper Agent: 4.8 wide, 0.6 tall |
| Undercut | 0.8 per side, 45° | the hold against pulling outward |
| Top chamfer | 0.6 | |
| Tongue height | 2.2 | widest part 9.6 |
| Gap | 0.20 (coupons 0.15 / 0.20 / 0.25) | E0 picks |
| Snug zone | 0.05 over the last 5 mm, after a 3 mm taper | |
| Lead-in, flare | 0.6, 0.6 | no knife edges: walls ≥ 0.8 mm everywhere |
| Groove strip | 3.4 thick at 0.2 gap (`dt_strip_t()`) | the plan said about 3.2; the longer neck keeps the groove's lip from being a thin ridge |

## Command strips for the dock

The dock hangs on four plain Command strips (E-D19), in shear. 3M's ratings, read on command.com on 2026-12-14 (ratings are for one strip under a hook, on a smooth painted wall):

| Strip | 3M number | Rating each | Strip size | Four hold |
|---|---|---|---|---|
| Small Replacement Strips | 17022 | 1 lb | about 46 × 16 mm (1.81 × 0.63 in) | 4 lb |
| **Medium Replacement Strips** | **17021** | **3 lb** | **about 70 × 15 mm (2.77 × 0.60 in)** | **12 lb** |
| Large Replacement Strips | 17023 | 5 lb | about 92 × 19 mm (3.64 × 0.75 in) | 20 lb |

**Weight (estimate until Josh weighs the badge):** bezel ~38 g, display ~75 g, PCB and parts ~45 g, battery ~33 g, so the badge with its battery is about **190 g**. Add the case (E1 aims well under the old cover's 147 g; say 70 g) and the dock (say 60 g): about **320 g (0.71 lb)** on the strips.

**Choice: Medium (17021).** Four hold 12 lb, about **17× the estimated load**, far over the 2× the plan asks for. Small would pass (4 lb, about 5.6×), but the case is lifted off and put back often, and a lift can pull a little outward before it slides, which peels a strip. A medium strip has twice a small one's area for that, and it still fits the dock easily. The fallback is **Large (17023)**. The pads in the dock (E1) take the size Josh buys.

3M's page notes that the replacement strips are "not recommended for mounting or hanging frames" (it points to the Picture Hanging Strips for that). Josh chose the plain strips (E-D19) because they're the stretch-release kind that come off cleanly; the dock is a flat plate loaded in shear, which is what they're rated for.

This gets finished with Josh's weight in the E0 handoff.
