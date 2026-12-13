# Calendar case, stand and wall dock

The new back for the calendar badge: a thin case with a folding stand, and a wall dock it slides onto. The plan is [`docs/case-plan.md`](../../docs/case-plan.md). This folder is built in three phases: E0 (tools, reference parts, test coupons), E1 (the case and dock), E2 (print and fit).

**Status: E0 done (2026-12-14).** The tools, the reference parts and the test coupons are here. Josh printed the coupons and picked **0.30 mm** for the hinge and **0.20 mm** for the dovetail (the defaults in `hinge.scad` and `dovetail.scad`). The case and the dock come in E1.

![The coupon plate](previews/coupons.png)

## Files

| Path | What |
|---|---|
| `dovetail.scad` | The sliding dovetail joint (groove and tongue), every parameter at the top. Used by the coupons now, and by the case and dock in E1. |
| `hinge.scad` | The print-in-place hinge with its 40° stop. Used by the coupons now, and by the case's stand in E1. |
| `coupons.scad` | E0's test prints: four hinges (0.25, 0.30, 0.35, 0.40 mm) and three dovetails (0.15, 0.20, 0.25 mm). |
| `3mf/coupons.3mf` | **Open this to print the coupons.** A Bambu Studio project for Josh's **A1**: Bambu PLA Basic, 0.20mm Standard @BBL A1, no supports, Textured PEI, all ten pieces on one plate. |
| `stl/` | The coupons as STLs: the whole plate, and each piece. |
| `reference/` | The badge as STLs, in the old cover's coordinates: bezel, PCB with its back-side parts, display, display flex loops, battery, battery lead lane, USB-C plug. `placement.json` lists each one's bounds and source. |
| `previews/` | PNGs: the plate, a hinge open at its stop, hinge sections, a dovetail section, the old cover over the reference parts, and `battery_from_photo.png` (the reference parts drawn back onto Josh's photo). |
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
| `tools/slice_bambu.py PART.stl` | Slices with Bambu Studio's CLI (A1 by default, or P1S or X1C; 0.20 mm Standard; Bambu PLA Basic; supports off): print time, grams, and any "floating" or "cantilever" warning. `--project OUT.3mf` writes an arranged project instead. |
| `tools/step_to_stl.py` | Writes `reference/` from the STEP files. `--battery X,Y,Z --battery-at X,Y --battery-rot DEG` moves the battery block. |

## Coordinates

* **Badge frame** (everything in `reference/`, and the case and dock when assembled): mm, origin at the bezel's centre, X as seen from the front, +Y toward the lanyard holes, Z 0 = back face of the bezel, +Z toward the viewer. The same as `hardware/back_cover/`.
* **`dovetail.scad`**: Y is the slide axis (groove mouth at y 0, stop at y = len), z 0 is the face where case and dock meet, and both parts print with that face down. The groove cuts into +Z; the tongue stands on z 0. The case slides down (−Y) onto the dock and lifts up off it.
* **`hinge.scad`**: the axis runs along X at (y 0, z = `hinge_r`), the back on +Y, the leg on −Y, outer face on the bed. The leg opens by turning so its free end goes to −Z.

## Reference parts

Made by `tools/step_to_stl.py` from `hardware/billboard_mockup-Frame.step` and `hardware/billboard_pcb/billboard_pcb.step`, through the old cover's own `badge_reference()` so they sit exactly where the old cover's fit check put them. The battery, its lead and the USB-C plug are E0's, from Josh's measurements and photo. Each STL is one watertight body (the solids are unioned with manifold3d; 26 zero-volume pads in the PCB STEP are skipped, and one PCB solid whose mesh wasn't closed is replaced by its convex hull).

| File | What | Bounds (mm) |
|---|---|---|
| `bezel.stl` | Printed front bezel, 227.6 × 167.12 × 5 | Z 0 … 5 |
| `display.stl` | E-paper panel block in the bezel's pocket (the photo shows the panel fills the pocket: −111.4 … 105.6 × −75.76 … 81.94) | Z 0 … 3 |
| `pcb.stl` | PCB with its parts, plus blocks for the parts the STEP has no model for (tact switches, power slide, USB-C, J1, RESET, BOOT, SAO tails) | Z −7.2 … 2.1 |
| `display_flex.stl` | The two display flex loops | Z −6.05 … 0 |
| `battery_505060.stl` | Josh's battery, **stuck on the display's back**: 63.0 × 49.7 × 5.32 mm, centre (−47.6, −18.6), turned 1.8° | x −79.9 … −15.3, y −44.4 … 7.2, Z −5.32 … 0 |
| `battery_lead.stl` | A 7 mm lane, 3 mm proud, for the loose lead from the protection board up to J1 | x −83.7 … −68.7, y 3.2 … 61.8 |
| `usb_plug.stl` | **Josh's USB-C plug**, the hard part: 10.04 wide × 5.5 thick × 22.97 long, centred on the receptacle, running down from its mouth | x −9.0 … 1.0, y 32.0 … 55, Z −5.5 … 0 |

Found while checking them:
* The deepest part on the PCB's back is the battery connector **J1, down to Z −7.2** (5.6 mm tall), not 6.6. The old cover has a hole over it.
* Josh's photo shows three round holes in the display's metal back, at about (2.3, 49.2), (−87.1, 49.4) and (−87.0, −40.4) (±1 mm). They're recesses, not bumps.
* The PCB sits about 0.5 mm toward −X of where the mockup puts it (from the lanyard holes in the photo). It doesn't matter for the case: it registers on the bezel.
* The old cover's snap lips end in a 0.4 mm flat with a 45° ramp, so its lip tips are thinner than 0.8 mm. `check_print.py` reports about 300 mm² of it; `make check` only checks the old cover's bed fit and volume (118.84 cm³, ~147 g).

## The coupons

All ten pieces print flat on one plate in PLA, with no supports. Bambu Studio's CLI estimates (0.20 mm Standard, Bambu PLA Basic, 2026-12-14): **44 min on Josh's A1** (including its start-up routine), 42 min on a P1S or X1C, 16 g of filament. Josh printed them on 2026-12-14 and picked **hinge 0.30, dovetail 0.20**.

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
| Gap | **0.20** (coupons 0.15 / 0.20 / 0.25) | Josh's pick |
| Snug zone | 0.05 over the last 5 mm, after a 3 mm taper | |
| Lead-in, flare | 0.6, 0.6 | no knife edges: walls ≥ 0.8 mm everywhere |
| Groove strip | 3.4 thick at 0.2 gap (`dt_strip_t()`) | the plan said about 3.2; the longer neck keeps the groove's lip from being a thin ridge |

## Where the battery is

Josh's battery is stuck flat on the display's metal back, so the case needs a **clearance pocket** over it, not a bay. His calipers (2026-12-14): **59.32 mm long** (protection board included), **49.64 mm wide**, **5.32 mm proud** of the display back. He didn't measure its position; it comes from his photo (badge back-up, from above):

1. The photo was mapped onto the board with a homography fitted to edges whose positions are known, all in the bezel's back plane: the bezel's outer left, right and bottom edges, the PCB's bottom edge, and the lanyard holes. The fit's residuals are 0.2–0.3 mm. Seen from the back the photo is mirrored, so the photo's left edge is the bezel's +X edge.
2. Check: the display's edges, which weren't used in the fit, land 0.3–0.5 mm from the bezel pocket's walls (the panel fills its pocket; the old cover's `display` block is 1.2 mm smaller each side).
3. Parallax: the battery's top is 5.32 mm nearer the camera than the board. The four tact switch tops (6.6 mm up) and the lanyard holes give the camera's position (about 400 mm up, over the board's lower middle). The correction is under 0.6 mm.
4. Result: centre **(−47.6, −18.6)**, long side along X, turned **1.8°**, protection board on the −X edge (toward J1). **About ±0.7 mm** for the centre, ±1 mm for each edge.
5. The photo shows the pack **62–63 mm** along X (its folded side seal, opposite the board), against Josh's 59.32. The reference block takes the larger of each, 63.0 × 49.7 × 5.32, so it's a safe keep-out.
6. The lead leaves the protection board at about (−80, 7) and runs up along x ≈ −72 … −80 to J1. It's loose; `battery_lead.stl` is a 7 mm lane for it.

![The reference parts on Josh's photo](previews/battery_from_photo.png)

## Command strips for the dock

The dock hangs on **Command Large Picture Hanging Strips, 17206** (Josh bought 17206-12ES, 12 pairs; E-D19). They're interlocking pairs, so the dock can come off the wall and go back on without new strips. 3M's product page, read on command.com on 2026-12-14:

| | Value |
|---|---|
| Rating | four pairs hold **15 lb** (about 6.8 kg) |
| Strip size | 3.649 × 0.751 in, about **92.7 × 19.1 mm** |
| Thickness | 0.1 in (2.5 mm) as listed; a mated pair is thicker, about 5 mm, so the dock sits about that far off the wall (E2 measures it) |
| Removal | pull each strip's tab slowly down along the wall |

**Load:** Josh's badge with its battery is "less than 1 pound" (he couldn't weigh it yet), so the upper bound is **454 g**. Add the case (E1 aims well under the old cover's 147 g; say 70 g) and the dock (say 60 g): at most about **584 g (1.29 lb)** on the strips. My estimate for the badge alone was about 190 g.

**Margin:** 15 lb ÷ 1.29 lb is about **11.6×** at the upper bound (about 21× with the estimate), far over the 2× the plan asks for. Four pairs, about 19 × 93 mm each, fit the dock's 192 × 134 mm wall side standing upright. The real weight is still open; E2 records it.
