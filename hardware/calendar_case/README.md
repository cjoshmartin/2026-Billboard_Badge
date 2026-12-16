# Calendar case, stand and wall dock

A printable case for the e-paper calendar (this fork's Billboard Badge). It snaps over the printed front bezel like the old [back cover](../back_cover/), covers the whole back including the PCB strip along the top, and has two ways to stand:

* **On a desk:** a U-shaped leg folds flat into the back and swings out to a stop that leans the calendar back 20°. Two small TPU feet stop it sliding.
* **On a wall:** a dock goes on the wall with four Command picture-hanging strips. The case slides down onto it on two dovetails and lifts straight off. It charges on the wall through a cable channel in the dock, and two pads on the case's sides press **User A** (left, seen from the front) and **update now** (right).

> **Being fit-tested (phase E2).** Everything here passes the model's checks (fit against the badge's parts, the hinge, the dock's joint, the stand's balance, the buttons, printability). The first printed case curled at the grooves' mouths, so the tongues bound as they went in; the case now has an entry funnel and a stiffer mouth, and prints with brim ears (E2a, below). The first case's top-edge buttons couldn't be pressed, so the buttons are now **side pads on small bell cranks** (E2b, below): print the **button test piece** first and try it on the badge. The dock and the feet didn't change.

![The back of the case, leg folded](previews/case_back.png)

| | |
|---|---|
| ![On a desk, from the side](previews/leg_open.png) | ![On a desk, from behind](previews/stand.png) |
| On a desk: the leg's stop holds it at 20° | From behind: the leg and its two hinges |
| ![Docked, from behind](previews/docked.png) | ![The dock's wall side](previews/dock_wall.png) |
| Docked, seen from behind with the wall taken away: the dock (green), its strips (red), a charging cable | The dock's wall side: one strip on each bar, the cable channel in the middle |
| ![The back with the badge's outlines](previews/case_cover.png) | ![A dovetail, docked, in section](previews/docked_section.png) |
| The whole back is covered: the PCB (red) and the bezel (black) outlines lie inside the case | Across a dovetail (6×): the dock's tongue in the case's groove, 0.20 mm all round |

## Files

| File | Use |
|---|---|
| `3mf/calendar_case_all.3mf` | **Print this.** One Bambu Studio project for the A1 with everything on three named plates: 1 the case, 2 the wall dock, 3 the TPU feet |
| `3mf/calendar_case.3mf`, `3mf/wall_dock.3mf`, `3mf/tpu_feet.3mf` | The same parts, one project each |
| `stl/calendar_case.stl`, `stl/wall_dock.stl`, `stl/tpu_feet.stl` | The parts as STLs, as they lie on the bed (the case STL holds the case and its leg, printed in place) |
| `calendar_case.scad` | The case: parametric OpenSCAD source, every parameter at the top, one module per feature |
| `wall_dock.scad`, `tpu_feet.scad` | The dock and the feet (they take the joint's and the leg's numbers from `calendar_case.scad`) |
| `badge.scad` | The badge's measured geometry: bezel, PCB, switches, battery, USB-C plug |
| `dovetail.scad`, `hinge.scad` | The sliding dovetail and the print-in-place hinge, shared with the test coupons |
| `3mf/button_coupon.3mf`, `stl/button_coupon_A.stl`, `stl/button_coupon_U.stl` | **The button test piece** (E2b): the case's top corner round each side button, to try on the badge before printing the case. One plate, both corners, 22 min |
| `coupons.scad`, `3mf/coupons.3mf` | The hinge and dovetail test prints (phase E0) |
| `previews/` | Renders: the back, the front, the inside with the badge's parts, the stand, docked, the dock's two sides, sections through a dovetail and the side buttons, the update button from outside, the button test piece |
| `reference/` | The badge's parts as STLs, for the fit checks |
| `tools/`, `Makefile` | The checks and build tools (see Rebuilding) |

## Printing

### First: the button test piece (22 min)

Before the ~3 h case, print `3mf/button_coupon.3mf` (one plate, Bambu PLA Basic, 22 min, 9 g). It is the case's top corner round each side button, cut from the case itself: the left piece has **User A**'s button (seen from the front, the badge's top-left corner), the right one **update now**'s (top-right). Each sits on the badge the way the case will: the lanyard boss's pin goes into the PCB's lanyard hole and the walls go round the PCB's corner.

1. Free its button (After printing, step 2, below).
2. Hold the badge face down. Put the piece on its corner from behind, pin in the lanyard hole, and hold it down on the PCB with your thumb on its back.
3. With your other hand press the pad on the side, the part that stands out, toward the middle of the badge. It should move a little under 1 mm, click near the end, stop firmly, and spring back. The badge should do what that button does (update now wakes it and the LEDs run; User A on its own does nothing visible, so try it with RESET: hold the pad, press RESET, keep holding until the blue LEDs start).
4. Tell the agent: does it click, is the force OK, does it ever press by itself, does it come back.

If it is good, print the case (plate 1). The parameters to change if not are under Parameters (`nub_gap`, `btn_over`, `bar_len`).

### The case, dock and feet

Made for a **Bambu Lab A1** (0.4 mm nozzle). Open `3mf/calendar_case_all.3mf` in Bambu Studio, then slice and print **one plate at a time**. The project already has the settings: *0.20mm Standard @BBL A1*, supports **off**, Textured PEI plate.

| Plate | Part | Filament | Time | Filament used |
|---|---|---|---|---|
| 1 | Case (with its leg, printed folded in place), with 8 brim ears | Bambu PLA Basic | 2 h 48 min | 98 g |
| 2 | Wall dock | Bambu PLA Basic | 1 h 41 min | 63 g |
| 3 | TPU feet (two) | Bambu TPU 95A HF | 2 min | 0.2 g |

* **TPU from the external spool.** Bambu says not to run TPU 95A HF through the AMS lite. When you send plate 3, map its filament to the **external spool** in the print dialog. (A project file can't fix which spool feeds which filament.)
* **Bed:** the case is 232.9 × 193.2 × 16.7 mm (with the button pads), so it needs the A1's full 256 mm bed (or any bed of at least 235 × 200 mm). Other Bambu printers: open the per-part projects, or the STLs, and pick your printer.
* **Orientation:** as in the files. The case prints back face down, the dock wall side down. No supports: every overhang is 45° or less, and the slicer reports none.
* **Brim ears on the case (plate 1).** Eight small one-layer discs hold the case's four corners and its bottom edge either side of each groove's mouth down on the bed, so the bottom edge can't curl up where the dock's tongues slide in. They're stored in the project (Bambu Studio's brim type "brim ears"; open plate 1's case and use the **Brim Ears** tool to see or move them). A plain outer brim would run up inside both grooves, so don't switch to one. With the ears the case and its brim span 246 × 208 mm of the A1's 256 × 256 bed.
* Times and grams are Bambu Studio's estimates (2026-12-14; the case 2026-12-17, with its ears and side buttons; the test piece 2026-12-17).

## After printing

1. **Peel off the brim ears.** Let the plate cool, take the case off, then peel each ear away from the case with a fingernail, or flex it off; a hobby knife cleans up any nub. Check that the grooves' mouths are clean: they should be, since no ear touches a groove.
2. **Free the buttons.** Each side pad prints in place in its wall, joined to the case only by its two thin torsion bars at the top of the wall. Run a fingernail or a hobby knife's back down the slit at each end of the pad and along the slot in the back where the foot ends (the stop gap, about 1 mm), in case a strand bridged them. Then press the pad in and let it go a few times: it should tip in, stop, and spring back. Don't lever it outward; the bars twist, they don't like bending out.
3. **Free the hinge.** The leg prints in place in its slot. Lift its foot end gently out of the back and work the leg back and forth until both hinges turn freely. Open it to its stop: it should stop firmly, with the leg at about 35° to the back.
4. **Press in the feet.** Each TPU foot goes into one of the two pockets in the leg's angled end face, flat face out. Push it in until it's flush. They're a press fit; a drop of glue is fine if they come out.
5. **Snap in the badge.** Lay the case on the table, inside up. Lower the badge in face up, with the PCB's lanyard holes over the two bosses at the top. Press along the left, right and bottom edges until the lips click over the bezel's front. To take it out, flex a side wall outward at a lip and lift that edge.

### If the groove mouth is tight on an older print

A case printed before E2a (2026-12-16) can be curled at the grooves' mouths, so the dock's tongues pinch as they go in. You can fix it without reprinting:

* Run a **needle file** or a strip of **sandpaper** (about 240 grit, folded over a thin ruler) along the first 10 mm or so of each groove, inside the mouth, a few strokes at a time, until a tongue starts in without catching. Work the sides of the groove, not the back face.
* If a lip at the mouth has curled up into the groove, shave it back flush with a **hobby knife**, cutting away from you.
* Don't open the rest of the groove: the gap there is what stops the case rattling.

Reprinting plate 1 fixes it properly: the new case has a 12 mm entry funnel and a chamfer round each mouth.

## Putting the dock on the wall

The dock uses **Command Large Picture Hanging Strips (17206)**: four interlocking pairs, one on each of the dock's four bars (the four outlined areas on its back).

1. **Clean the wall** with rubbing alcohol (not a household cleaner) and let it dry.
2. **Prepare the strips.** Press each pair together until it clicks. Peel one liner and press the strip onto the dock inside one of the outlines, pull tab toward the dock's bottom edge.
3. **Line it up.** The engraved **level line** across the dock's front runs along its top; hold a level on it. The two V **notches** in the channel's top and bottom edges mark the dock's centre (and the calendar's).
4. **Stick it.** Peel the other liners, press the dock on the wall, then press each strip firmly for **30 seconds**.
5. **Wait an hour** before sliding the calendar on.

The dock sits about 5 mm (a strip pair's thickness) off the wall. To take it down, pull the dock's bottom edge away from the wall to unclick the strips, then pull each strip's tab slowly straight down along the wall.

## Docking and undocking

* **On:** hold the calendar upright above the dock, line the two grooves in the case's back up with the dock's two tongues, and **slide it straight down** until it stops. It grips over the last few millimetres.
* **Off:** **lift it straight up.** Never pull it outward from the wall: the dovetails hold it in, so a pull goes into the strips. There's a `LIFT ↑` arrow on the back and on the dock.

## Charging

Charge it on the wall: **lift the case off, plug the USB-C cable in, and slide it back on.** The cable bends out through the window in the case's back, runs down the dock's channel and out of its bottom edge. A plug can't be pushed up the channel into a calendar that's already on the dock (the socket sits in front of the channel), so plug in first. On a desk, plug in through the same window.

## Buttons and holes

* **Side buttons**, reachable on the wall and on the desk. Seen from the front, the pad on the **left** side near the top (engraved `A`) is **User A**; the pad on the **right** side near the top (an update arrow) is **update now**. Each is a short stretch of the side wall; its lower half, by the back, stands out 1.2 mm so you can find it by feel. **Press it inward, toward the middle**, at the raised part. It moves a little under 1 mm, clicks, and stops firmly; it needs a bit less force than the bare switch. On the wall the dock holds the case, so one finger is enough; on the desk, hold the opposite side with your thumb (below the other pad).
* **RESET and BOOT:** paper-clip holes in the back, engraved, with guide tubes down to the switches. Take the calendar off the dock to reach them. To open Wi-Fi setup again, hold **User A**, press and release RESET, and keep holding User A until the blue LEDs start ([firmware README](../../firmware/badge/README.md)).
* **Power switch** and the other buttons are covered. The charge and status LEDs show through two small holes.

## What's in the design

* **Shell:** 1.6 mm walls round the bezel and the PCB, the old cover's 8.5 mm cavity behind the display, a **1.2 mm back** with 11 mm hex holes, solid over the PCB band and round everything that needs it. Snap lips in 7 segments, seat ribs on the bezel's border, lanyard bosses with the lanyard holes open, 10 posts pressing on the PCB.
* **Dovetail grooves** at x = ±95, 132 mm long from the open bottom edge to a closed stop, in 3.4 mm strips inside the case. They miss the battery (which is stuck to the display's back) and its lead. **Each mouth** (E2a) is an entry funnel, 0.8 mm wider each side at the mouth and narrowing to the normal 0.20 mm gap over 12 mm, with a 1 mm 45° chamfer round its edge, in a block 20 × 16 × 6 mm that ties the strip's end into the bottom wall.
* **Battery:** no bay. Nothing comes within 2 mm of it round or 1 mm above it.
* **Stand:** arms 12 × 2.2 mm either side of the USB-C window and a 5.6 mm foot bar, folding into slots whose 45° rails stop it swinging into the case. Two print-in-place hinges (0.30 mm gaps, Josh's pick from the test coupons) with a hard stop at 35°.
* **Side buttons** (E2b, E-D28): each is one rigid bell crank printed in place. The **pad** is an 8 mm stretch of the side wall; a **foot** runs from its bottom along the back to a domed **nub** 0.30 mm under the switch's plunger; two **torsion bars** (1.1 × 1.2 × 4.2 mm) at the top of the wall, over small windows, are the pivot. Pressing the pad in tips the crank about the bars and the foot lifts the nub into the plunger; the foot's inner end then meets a **stop block** on the back plate, 0.05 mm past the switch's travel. The pad's arm is longer than the switch's (10.65 mm against 7.6 for A and 6.7 for update now), so it needs 0.72× / 0.63× the switch's force, and it moves 0.83 / 0.93 mm. The bars twist rather than bend, along their printed lines, so they don't split between layers. Along each button the side wall rises to the bezel's front (on the right that's beside the PCB band). E1's top-edge levers (4.5:1 and 2.4:1, 0.12 / 0.23 mm of travel) are gone and the top edge is closed.

![The side buttons in section, at rest (orange) and at the stop (blue)](previews/button_section.png)

![The update-now button from outside](previews/button_side.png)
* **Wall dock:** 206 × 130 × 8.4 mm (plus the tongues), a frame; only its two tongue bars touch the case. The cable channel is 16 × 7.2 mm, for a plug up to about 13 × 6.5 mm.

### Parameters

All at the top of `calendar_case.scad` and `wall_dock.scad` (mm, degrees). The ones most likely to need changing after a print:

| Name | Default | Meaning |
|---|---|---|
| `clear_bezel`, `clear_pcb` | 0.25, 0.40 | Gap between the bezel / PCB edge and the wall, per side. Raise if your bezel prints large |
| `lip`, `lip_gap` | 1.0, 0.15 | How far the snap lips reach over the bezel, and their vertical play |
| `hinge_clear` (`hinge.scad`) | 0.30 | Every gap round the hinge and the leg (from the coupons) |
| `hinge_stop` | 35 | Leg-to-back angle at the stop: more = more lean (about 0.45° of lean per degree) |
| `dt_clear`, `dt_snug_clear` (`dovetail.scad`) | 0.20, 0.05 | The dovetail's gap, and its gap over the last 5 mm before the stop |
| `mouth_lead`, `mouth_lead_len` | 0.8, 12 | The grooves' entry funnel: extra gap each side at the mouth, and the length it narrows over |
| `mouth_ch` | 1.0 | 45° chamfer round each groove's mouth |
| `mouth_w`, `mouth_len`, `mouth_t` | 20, 16, 6.0 | The block round each mouth (the strip is 14 wide, 3.4 thick) |
| `CORNER_R`, `MOUTH_R` (`tools/brim_ears.py`) | 8, 8 | The brim ears' radii, at the corners and beside the mouths |
| `nub_gap` | 0.30 | Side buttons: the pre-gap, nub to plunger at rest. Smaller = less dead travel (but keep it > 0: it must never press by itself) |
| `btn_over` | 0.05 | How far past the switch's 0.25 mm travel the nub goes before the stop. Raise a little if a press doesn't always click |
| `bar_len`, `bar_h` | 4.2, 1.2 | The torsion bars: longer or thinner = lighter, softer spring back |
| `btn_proud`, `btn_zone_top` | 1.2, −2.5 | How far the press zone stands out, and how high it reaches (Z) |
| `tpu_press` (`tpu_feet.scad`) | 0.10 | The feet's press fit |
| `chan_w`, `chan_depth` (`wall_dock.scad`) | 16, 7.2 | The dock's cable channel |

## Rebuilding

You only need this to change the design; the files in `3mf/` and `stl/` are ready to print.

### Setup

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
* **Bambu Studio** (optional): `brew install --cask bambu-studio`. With it, `make 3mf` writes the Bambu Studio projects and `make check` slices every part and every plate. Without it, the slice checks are skipped. Tested with Bambu Studio 02.09.02.62.

### Building and checking

Run everything from this folder:

```sh
cd hardware/calendar_case
make all        # stl/, 3mf/, previews/, then every check
make check      # renders what it needs into build/, runs every check, ends with CASE OK
make reference  # rebuild reference/*.stl from the STEP files (about a minute)
```

`make check` runs `tools/run_checks.py`. It checks the tools first, then the old cover, then the coupons, then E1's parts:

1. **The tools.** Each check runs on a trivial part (`tools/fixtures/trivial.scad`, which must pass) and on a bad fixture made to fail it: an open mesh, a box cut into the bezel, a 250 mm part, a 0.4 mm wall, a stand that tips, a tongue with no gap, a fused hinge. A check that passes its bad fixture is reported as broken.
2. **The old back cover** (`hardware/back_cover/`, fit-tested at Supercon) against the reference parts: zero overlap with every one of them. This is what shows the reference parts are in the right place.
3. **The coupons**: clean meshes; bed fit and walls; each hinge's printed gap, free swing and stop angle; each dovetail's gap, snug zone and slide; and a Bambu Studio slice (no support warnings, under 45 min).
4. **The case, dock and feet** (E1): clean meshes (the case is two bodies: case and leg); bed fit, walls ≥ 0.8 mm (without the engraving), volume; zero overlap with every reference part and with the battery and lead keep-outs; the whole back covered, PCB band included; the stand's hinge in place (0.30 gap, swings free, stops at 35°); the stand's lean and tipping margins for three weight cases;  RESET and BOOT over their switches; docked: tongue gap, snug zone, contact only on the dovetails, the folded leg (with its worst-case play), the feet and a plugged-in cable clear of the dock while the case lifts 0..140 mm; Bambu Studio slices with no support warnings. New bad fixtures: a window over the PCB band, a rib over the battery, holes 0.5 mm off, a dock touching outside the dovetails.
5. **The groove mouths and the brim** (E2a): docked, the gap 3 mm inside the mouth is the funnel's (0.85 mm); E1's mouth is the bad fixture. The all-in-one project's plate 1 has its brim ears, on the bed, and no brim inside either groove.
6. **The side buttons** (E2b): each crank at rest touches nothing and its nub is 0.30 mm under the plunger; force ratio ≤ 1; the pad moves ≥ 0.5 mm; turned further it meets the stop block on the back plate before twice its designed turn, with the nub into the switch by its travel to travel + 0.15; from rest to the stop it touches only its switch; docked, it and a finger on the pad miss the dock; the torsion bars' strain. The test pieces: clean meshes, and a slice under 30 min. Bad fixtures: E1's levers (their numbers), a nub with no pre-gap, a case with no stop block.

Each tool also runs on its own (`--help` on any of them):

| Tool | Checks |
|---|---|
| `tools/check_fit.py PART.stl` | Overlap between a part (in the badge's coordinates) and every reference part. Must be ≤ 0.05 mm³. |
| `tools/check_mesh.py PART.stl` | Watertight, no non-manifold edges, consistent winding, positive volume, one body (`--bodies N` for print-in-place parts). |
| `tools/check_print.py PART.stl` | Fits 240 × 240 mm, sits flat on the bed, walls ≥ 0.8 mm (ray casts from points spread over the surface), volume and grams of PLA. `--compare-cm3 119` compares with the old cover. |
| `tools/check_dock.py --case --dock …` | The docked case and dock touch only (no overlap); the tongue's gap at chosen heights; the snug zone still clear but as tight as designed; parts that move with the case (USB plug, folded leg) miss the dock; lifting the case off never binds. |
| `tools/check_stand.py stand.json` | The lean at the hinge stop (20° ± 1°) and the centre of mass inside the footprint with a margin. The JSON format is in the script's help. |
| `tools/check_hinge.py --back --leg …` | A hinge's printed gap, that it swings free to its stop, and the stop angle. |
| `tools/project_all.py OUT.3mf` | Writes `3mf/calendar_case_all.3mf`: one Bambu Studio project, a named plate per part, PLA for the case and dock, TPU for the feet, brim ears on the case. `--check` slices every plate: time, grams, which filament, support warnings, and plate 1's brim (on the bed, none in the grooves). |
| `tools/brim_ears.py --info build/case_info.json PROJECT.3mf` | E2a: adds the case's brim ears to a Bambu Studio project (writes `Metadata/brim_ear_points.txt`, the file Bambu Studio's Brim Ears tool saves, and sets the case's brim type to brim ears). |
| `tools/slice_bambu.py PART.stl` | Slices with Bambu Studio's CLI (A1 by default, or P1S or X1C; 0.20 mm Standard; Bambu PLA Basic; supports off): print time, grams, and any "floating" or "cantilever" warning. `--project OUT.3mf` writes an arranged project instead. |
| `tools/step_to_stl.py` | Writes `reference/` from the STEP files. `--battery X,Y,Z --battery-at X,Y --battery-rot DEG` moves the battery block. |
| `tools/check_buttons.py` | E2b: each side button at rest (clear, its pre-gap), the force ratio and pad travel, turned to its hard stop (the stop block, the nub's depth in the switch), the sweep in between, docked, the torsion bars. `--geometry JSON` checks only the numbers (E1's levers are `tools/fixtures/e1_levers.json`). |
| `tools/check_cover.py` | E1: the case's outline covers the bezel and the PCB, and the PCB band has no opening but the planned ones (E-D26). |
| `tools/check_holes.py` | E1: the RESET and BOOT holes over their switches (≤ 0.3 mm), open all the way. |
| `tools/stand_json.py` | E1: writes check_stand.py's inputs from the model, with three centres of mass. |
| `tools/case_info.py` | E1: collects the numbers the .scad files echo into `build/case_info.json` for the checks. |
| `tools/clean_mesh.py` | E1: OpenSCAD's .off → a clean STL (manifold3d removes zero-area slivers STL can't express). |
| `check_dock.py --touch-band` | E1 added: outside the given X bands, the dock stays `--relief` mm off the case. |

## Background

How the model was worked out (phases E0 and E1). The plan and the decisions are in [`docs/case-plan.md`](../../docs/case-plan.md); the phase handoffs in [`docs/handoffs/`](../../docs/handoffs/).

### Coordinates

* **Badge frame** (everything in `reference/`, and the case and dock when assembled): mm, origin at the bezel's centre, X as seen from the front, +Y toward the lanyard holes, Z 0 = back face of the bezel, +Z toward the viewer. The same as `hardware/back_cover/`.
* **`dovetail.scad`**: Y is the slide axis (groove mouth at y 0, stop at y = len), z 0 is the face where case and dock meet, and both parts print with that face down. The groove cuts into +Z; the tongue stands on z 0. The case slides down (−Y) onto the dock and lifts up off it.
* **`hinge.scad`**: the axis runs along X at (y 0, z = `hinge_r`), the back on +Y, the leg on −Y, outer face on the bed. The leg opens by turning so its free end goes to −Z.

### Reference parts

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

### The coupons

All ten pieces print flat on one plate in PLA, with no supports. Bambu Studio's CLI estimates (0.20 mm Standard, Bambu PLA Basic, 2026-12-14): **44 min on Josh's A1** (including its start-up routine), 42 min on a P1S or X1C, 16 g of filament. Josh printed them on 2026-12-14 and picked **hinge 0.30, dovetail 0.20**.

**Hinges** (`coupon_hinge_*.stl`): an 18 mm slice of the stand's hinge, a back stub and a stub leg, with the clearance engraved on the leg. The knuckles are 6 mm across (`hinge_r` 3.0) with a 2.5 mm pin. At each end a stop segment has two flat faces that meet when the leg is open 40°. `check_hinge.py` confirms each one prints with its gap all round, swings free to 39.5°, and stops at 40.0°.
* Break it free by bending the leg gently back and forth until it turns.
* A good one turns smoothly, stays where you leave it, and hits a firm stop at about 40°.

**Dovetails** (`coupon_dovetail_groove_*.stl`, `coupon_dovetail_tongue.stl`): a groove block 18 × 43 × 3.6 mm (as thick as the case's groove strip) with the gap engraved, and a 30 mm tongue on a thin plate. The groove has the lead-in, the gap for most of its length, a 3 mm taper, then 5 mm at 0.05 mm before the closed end. The gap is all in the groove, so **any tongue fits any groove**.
* Slide a tongue in from the groove's open end until it stops.
* A good one slides in without forcing, grips over the last few mm, and doesn't rattle.

### Joint numbers (`dovetail.scad` defaults)

| Parameter | Value | Note |
|---|---|---|
| Tongue neck | 8.0 wide, 0.8 tall | Sleeper Agent: 4.8 wide, 0.6 tall |
| Undercut | 0.8 per side, 45° | the hold against pulling outward |
| Top chamfer | 0.6 | |
| Tongue height | 2.2 | widest part 9.6 |
| Gap | **0.20** (coupons 0.15 / 0.20 / 0.25) | Josh's pick |
| Snug zone | 0.05 over the last 5 mm, after a 3 mm taper | |
| Lead-in, flare | 0.6, 0.6 | no knife edges: walls ≥ 0.8 mm everywhere. The coupons keep this short lead-in; the case's grooves have the E2a funnel (`dt_lead_len` > 0, see Parameters) |
| Groove strip | 3.4 thick at 0.2 gap (`dt_strip_t()`) | the plan said about 3.2; the longer neck keeps the groove's lip from being a thin ridge |

### Where the battery is

Josh's battery is stuck flat on the display's metal back, so the case needs a **clearance pocket** over it, not a bay. His calipers (2026-12-14): **59.32 mm long** (protection board included), **49.64 mm wide**, **5.32 mm proud** of the display back. He didn't measure its position; it comes from his photo (badge back-up, from above):

1. The photo was mapped onto the board with a homography fitted to edges whose positions are known, all in the bezel's back plane: the bezel's outer left, right and bottom edges, the PCB's bottom edge, and the lanyard holes. The fit's residuals are 0.2–0.3 mm. Seen from the back the photo is mirrored, so the photo's left edge is the bezel's +X edge.
2. Check: the display's edges, which weren't used in the fit, land 0.3–0.5 mm from the bezel pocket's walls (the panel fills its pocket; the old cover's `display` block is 1.2 mm smaller each side).
3. Parallax: the battery's top is 5.32 mm nearer the camera than the board. The four tact switch tops (6.6 mm up) and the lanyard holes give the camera's position (about 400 mm up, over the board's lower middle). The correction is under 0.6 mm.
4. Result: centre **(−47.6, −18.6)**, long side along X, turned **1.8°**, protection board on the −X edge (toward J1). **About ±0.7 mm** for the centre, ±1 mm for each edge.
5. The photo shows the pack **62–63 mm** along X (its folded side seal, opposite the board), against Josh's 59.32. The reference block takes the larger of each, 63.0 × 49.7 × 5.32, so it's a safe keep-out.
6. The lead leaves the protection board at about (−80, 7) and runs up along x ≈ −72 … −80 to J1. It's loose; `battery_lead.stl` is a 7 mm lane for it.

![The reference parts on Josh's photo](previews/battery_from_photo.png)

### Command strips for the dock

The dock hangs on **Command Large Picture Hanging Strips, 17206** (Josh bought 17206-12ES, 12 pairs; E-D19). They're interlocking pairs, so the dock can come off the wall and go back on without new strips. 3M's product page, read on command.com on 2026-12-14:

| | Value |
|---|---|
| Rating | four pairs hold **15 lb** (about 6.8 kg) |
| Strip size | 3.649 × 0.751 in, about **92.7 × 19.1 mm** |
| Thickness | 0.1 in (2.5 mm) as listed; a mated pair is thicker, about 5 mm, so the dock sits about that far off the wall (E2 measures it) |
| Removal | pull each strip's tab slowly down along the wall |

**Load:** Josh's badge with its battery is "less than 1 pound" (he couldn't weigh it yet), so the upper bound is **454 g**. Add the case (98 g, Bambu Studio's estimate) and the dock (63 g): at most about **615 g (1.36 lb)** on the strips. My estimate for the badge alone was about 190 g.

**Margin:** 15 lb ÷ 1.36 lb is about **11×** at the upper bound (about 19× with the estimate), far over the 2× the plan asks for. The four strips stand upright on the dock's four pad bars. The real weight is still open; E2 records it.

## Licence

These files are contributed to this repository under the repository's own licence terms. (At the time of writing the repo has no top-level `LICENSE` file; whatever licence the maintainers apply to the rest of the hardware applies here too.)
