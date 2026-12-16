# Calendar case, folding stand and wall dock: plan

*Written 2026-12-12 by Claude from Josh's answers in the session. Status: **Draft, waiting for Josh's review.** Part of [`calendar-plan.md`](calendar-plan.md) (track E, §9).*

Two parts, modelled in **OpenSCAD**, plus small TPU feet:

1. **The case**: a new back for the calendar that uses much less material than the existing back cover, with a **print-in-place folding stand** for a desk (like a picture frame).
2. **The wall dock**: a plate that stays on the wall on **Command strips**. The case **slides down onto it** on two dovetails and **lifts off** to press RESET or to stand on a desk, like an iPad wall mount. While it's docked you can still charge it (a USB-C channel in the dock) and press **User A** and **update now** (two pads on the case's sides, E-D28).

![Back of the case](design/case-back-sketch.png)

![The wall dock](design/case-dock-sketch.png)

![Side views](design/case-side-sketch.png)

*Concept sketches, to scale, drawn from the badge's real coordinates by [`design/tools/make_case_sketch.py`](design/tools/make_case_sketch.py). E1's OpenSCAD model replaces them: see the previews in [`hardware/calendar_case/previews/`](../hardware/calendar_case/previews/) (`case_back`, `leg_open`, `docked`, `dock_wall`, …) and §2 below, which E1 updated to the model.*

## 0. Inputs (Josh's answers, 2026-12-12)

| # | Question | Josh's answer |
|---|---|---|
| E-D1 | Tool | **OpenSCAD** |
| E-D2 | Relationship to `hardware/back_cover/` | **Use it as a reference**, but it "uses too much material". A new part replaces it. |
| E-D3 | How to save material | **Thin back with cut-outs** (a full back plate, about 1.2 mm, with a pattern cut through it) |
| E-D4 | Stand | **Print-in-place hinge**, folds flat |
| E-D5 | Lean on a desk | **20° back from vertical** |
| E-D6 | Wall | ~~Command Picture Hanging Strips on the case~~ → superseded by the wall dock (E-D17, E-D19) |
| E-D7 | Printer | **Bambu (X1 / P1 / A1)**: 256 × 256 × 256 mm. Josh's is an **A1** (2026-12-14); the exports target it. |
| E-D8 | Reachable when mounted | ~~RESET, setup button, USB-C by lifting it off~~ → superseded by E-D20, E-D21 |
| E-D9 | Setup button | **User A**: User B is broken (calendar plan D-19) |
| E-D10 | BOOT | **Add a BOOT paper-clip hole** (needed to reflash the firmware) |
| E-D11 | Power switch | **Covered is fine** |
| E-D12 | Material | **PLA** |
| E-D13 | Stand feet | **Printed TPU pads** pressed into the foot |
| E-D14 | Charging | ~~Lift it off to charge, no channel~~ → superseded by E-D20 (charge in the dock) |
| E-D15 | Material target | **As light as stays stiff.** No fixed number; E1 reports the volume. |
| E-D16 | Orientation | **Landscape only**, on the wall and on the stand |
| E-D17 | Wall mounting | **Two parts: a wall dock that stays on the wall, and the case that slides out of it** ("like an iPad wall mount"). Taking it down never means removing the strips. |
| E-D18 | Joint | **Sliding dovetails, as on Sleeper Agent**: the case slides down onto the dock into a stop, snug over the last few mm, and lifts up to come off |
| E-D19 | Dock to wall | ~~Command adhesive strips (the plain stretch-release ones)~~ → **Command Large Picture Hanging Strips**, the interlocking pairs (Josh, 2026-12-14: "17206-12ES"). Four pairs hold 15 lb (3M). The dock sits a mated pair's thickness off the wall, and it can come off the wall and go back on without new strips. |
| E-D20 | Reachable while docked | **User A** and **USB-C charging** |
| E-D21 | Wi-Fi setup while docked | **Slide it out for setup**: RESET (and BOOT) are only reachable out of the dock. The automatic fallback after 3 failed wakes still works docked. |
| E-D22 | Desk stand | **Keep the folding leg** on the case; the dock leaves room for it folded |
| E-D23 | User A while docked | ~~A top-edge push pad (a printed lever from SW4 up to the case's top edge)~~ → superseded by E-D28 (side buttons) |
| E-D24 | Update now | **SW6 (GPIO15)** means "update now" (calendar plan D-33), with its own pad ~~on the top edge~~ (→ on the side, E-D28), so it works docked |
| E-D25 | Dock levelling | **Yes**: an engraved level line and a centre notch |
| E-D26 | Cover the PCB band | **Yes, the whole back**, PCB strip included (Josh, 2026-12-14, looking at E0's battery overlay: "Oh the black part should be covered as well ... look at the example case that is already in the project"). The case's outline runs past the PCB's top edge like the old cover's (`hardware/back_cover/`), with the lanyard holes open in their bosses, posts pressing on the PCB and the rim round the band. The band is solid PLA (no metal-like features over the ESP32's antenna); the buttons, RESET, BOOT and the USB-C window work through it. `check_cover.py` checks it. |
| E-D27 | Groove mouths (E2a, after the first print) | **An entry funnel, a stiffer mouth and brim ears, on the case only** (Josh, 2026-12-16, after printing plate 1 in PLA on his A1: "it curls where you first start to slide it in, so it's hard to take it on and off"). Most likely the case's bottom edge lifted near its corners while printing: the grooves' mouths are 20 mm from them, each groove splits the first layers there into two narrow lips, and E1's lead-in only opened the mouth by about 0.2 mm, so any curl pinched the tongue. The case now has (1) a funnel: the groove is 0.8 mm wider each side at the mouth, narrowing to the 0.20 mm gap over 12 mm, with a 1 mm 45° chamfer round the mouth's edge; (2) a 20 × 16 × 6 mm block round each mouth (the strip is 14 × 3.4), tied into the bottom wall, inside the case where nothing else is; (3) **brim ears** on plate 1: eight one-layer discs (r 8) at the four corners and either side of each mouth, never in a groove (an outer brim would fill both grooves). The tongue, the dock and the feet are unchanged: reprint plate 1 only. An older print can be eased with a file on the first 10 mm of each groove (README). `make check` checks the funnel's gap and the brim. |
| E-D28 | Side buttons (E2b, after the first print) | **A pad on each side wall, beside its switch, on a bell crank** (Josh, 2026-12-16: "The buttons don't actually work. I cannot get enough angle and force to press the buttons with the buttons you have designed."). E1's top-edge levers put the pads 20 to 37 mm from their switches about an 0.84 mm flexure: the pad needed 2.4 to 4.5 times the switch's force and moved only 0.12 to 0.23 mm, and the flexure bent across the print layers. Now each button is one rigid crank printed in place: the **pad** is an 8 mm stretch of the side wall (its lower part stands out 1.2 mm and is engraved `A` or the update arrow); a **foot** runs from the pad's bottom along the back to a domed **nub 0.30 mm under the switch's plunger**; two **torsion bars** (1.1 × 1.2 mm, 4.2 mm long) at the top of the wall, one at each end of the pad, are the pivot. Pressing the pad inward tips it about the bars and the foot lifts the nub into the plunger (toward the PCB, +Z). The pad's arm (pivot to the middle of the press zone) is 10.65 mm and the switch's 7.6 (A) / 6.7 mm (update), so the pad needs **0.72× / 0.63× the switch's force** and moves **0.83 / 0.93 mm**; the foot's inner end meets a **stop block** on the back plate at 0.60 mm of nub lift (the switch's 0.25 mm travel plus 0.05), so a hard press can't crush the switch. Why this mechanism: a pad that pushes straight in needs its pivot near the wall and high, with the pad below it; the only places a pivot prints strongly are a flat web on the bed (which puts the pad above the pivot and makes it slide forward, not in) or bars along the wall's top whose lines run along their length (twisting shears them along the layers; nothing bends across them). A wedge or ramp was rejected: PLA sliding on PLA at the printable 45° needs about twice the force. Seen from the front, **User A is on the left side, update now on the right**, both near the top. The top edge is closed again (no slits or ears). Each side wall rises to the bezel's front plane (Z 5.15) along its button, so on the right it stands beside the PCB band from the bezel's corner round to the PCB's (y 80 to 102). Clear of the dock (it ends 13 mm inside the pads) and of the stand. A test piece (the case's corner round each button, 22 min, 9 g) comes first. `check_buttons.py` checks it; E1's numbers are its bad fixture. |

## 1. Reference: what the existing back cover tells us

From `hardware/back_cover/billboard_back_cover.py`, its README and `keepouts.json` (coordinates in mm, origin at the bezel centre, X as seen from the front, +Y toward the lanyard holes, Z 0 = back face of the bezel):

| Item | Value |
|---|---|
| Printed front bezel | 227.6 × 167.12 × 5.0 mm, R3 corners (`hardware/billboard_mockup-Frame.step`). Josh's is printed (red, in his photo). |
| PCB | 225.6 × 50 mm strip, 1.6 mm, behind the top of the display, sticking out 22.2 mm above the bezel |
| Deepest part on the PCB back | ~6.6 mm; display flex loops reach 6.05 mm behind the bezel |
| Old cover | 232 × 194 × 17 mm, 2 mm walls, 2 mm floor, 8.5 mm cavity, snap lips 1 mm in 7 segments, 12 support posts. **119 cm³ (~147 g of PLA)**, measured from its STL. |
| Lanyard holes | Ø8 at (±106.8, 99.74) |
| User A (SW4) | (-106.8, 70.0): near the right edge seen from the back |
| RESET (SW1) / BOOT (SW2) | (-13.0, 96.0) / (-39.25, 84.0), paper-clip holes |
| USB-C (USB1) | x -8.92…0.92, y 55.0…62.93, **opens downward (-Y)**; the old cover's plug window is x -13…5, y 12…57 |
| Battery connector J1 | x -78.9…-70.6, y 58.25…67.45, vertical, 5.6 mm tall |
| Power slide (SW3) | x -94…-86.3, y 67.4…76.6 |
| Josh's battery | **Novacell 505060P LiPo, 1800 mAh**, with a **protection board along one 50 mm edge** and a red/black lead to J1. ~~Sits loose~~ → it is **stuck flat on the display's metal back** (Josh, 2026-12-14). His calipers: 59.32 × 49.64 mm with the board, **5.32 mm proud** of the display back. Placed from his photo (E0): centre (−47.6, −18.6), long side along X, board toward J1, ±0.7 mm. So the case needs a **clearance pocket**, not a bay. See `hardware/calendar_case/README.md`. |
| Old cover tested on | Prusa XL, PLA, 0.20 mm layers, no supports |
| Sleeper Agent's dock | `cjoshmartin/sleeper-agent`, `3d-model/docs/case-plan.md` §3.13: the dovetail profile, clearances and checks this dock reuses (see §2.3) |

## 2. Design

*E1 (2026-12-14) replaced the proposals below with the model's design; E2 fills in the final numbers after printing. Every value is a parameter at the top of `calendar_case.scad` or `wall_dock.scad`.*

### 2.1 The case

| Part | Proposal |
|---|---|
| Rim | The old cover's idea: 1.6 mm side walls round the bezel and the PCB, snap lips in 7 segments over the bezel's front face (1.0 reach, now with an 0.8 mm flat at the tip), seat ribs on the bezel's border. Outside 231.3 × 193.2 × 16.65 mm (232.9 wide at the side buttons' pads, E-D28). |
| Back plate | **1.2 mm** (E-D3) with 11 mm hex holes, 2 mm webs. Solid round the grooves, the leg and its hinges, the USB-C window and the walls, and **solid over the whole PCB band** (E-D26): the outline runs past the PCB's top edge as on the old cover, the lanyard holes open in their bosses, 10 posts press on the PCB. Only the lanyard, RESET, BOOT and two LED holes and the side buttons' slits and stop gaps open the band. |
| Dovetail grooves | **Two, at x = ±95** (not ±78: there the −X groove's strip would sit on the battery's protection board). 132 mm from the open bottom edge to the stop at y 46.6, in 14 × 3.4 mm strips standing **inward**: the back stays flat outside, and at ±95 both strips are 4.3 mm clear of the battery's lead lane. **Mouths** (E-D27): a 12 mm entry funnel (0.8 mm extra each side at the mouth) with a 1 mm chamfer, in a 20 × 16 × 6 mm block tied into the bottom wall. |
| Cavity | 8.5 mm behind the bezel, as the old cover: J1 reaches 7.2 mm. |
| Battery | **No bay** (it's stuck to the display, E0). A keep-out: nothing within 2 mm of it round or 1 mm above. The stand's −X arm crosses it 1.26 mm above its top. |
| Stand | A **U-shaped leg**: arms at x ±40 either side of the USB-C window, 12 × 2.2 mm, a 5.6 mm foot bar along the bottom edge. It folds into slots in the back, flush with it; 45° rails overhang the leg's chamfered edges so it can't swing into the case. **Two print-in-place hinges** (E0's: 18 mm, 0.30 mm gaps) at y 34. The stop is at **35°** between leg and back, which gives the **20° lean** (E-D5; check_stand: 20.25°): 40° assumed the leg as long as the hinge is high, and the folded leg has to stop inside the bottom wall. The foot's end face is cut at 15° to sit flat on the desk, with a pocket for each **TPU foot** (E-D13). |
| USB-C | A window x −11.5 … 3.5, y 6 … 57, over the dock's channel: the plug goes in through it and the cable bends out through it. |
| Side buttons | **Two bell cranks** (E-D28; E1's top-edge levers are gone), each one piece printed in place: a pad in the side wall (y 66 … 74 for User A on the −X wall; 87.5 … 95.5 for update now on the +X wall, which with its bars fills the straight wall between the bezel's and the PCB's corners, so its foot reaches down to SW6 at y 87), a foot along the back to a domed nub 0.30 mm under the plunger, and two 1.1 × 1.2 × 4.2 mm torsion bars at the wall's top (Z 3.95 … 5.15), over 1 mm windows. Press zone: from the back face to Z −2.5, 1.2 mm proud, engraved. Force ratio 0.72 (A) / 0.63 (update); pad travel 0.83 / 0.93 mm to the stop, 0.41 / 0.46 mm of it before the nub meets the plunger; stop block on the back plate at 1.03 / 1.16 mm from the foot's end (0.60 mm of nub lift). |
| RESET, BOOT | 3.2 mm paper-clip holes with guide tubes over SW1 and SW2, **reachable with the case out of the dock** (E-D21); engraved. Two LED light holes. |
| Power switch, other buttons | Covered (E-D11). |
| Labels | `RESET`, `BOOT` and a `LIFT ↑` arrow on the back; `A` and the update arrow on the side pads. |

### 2.2 The wall dock

| Part | Proposal |
|---|---|
| Size | **206 × 130 mm, 8.4 mm thick** plus the 2.2 mm tongues (E1: wider for the grooves at ±95, thicker for the plug's channel). A frame, not a plate. Behind the case and below the PCB band, so it's hidden when docked. Prints flat, wall side down. |
| Tongues | Two dovetail tongues (§2.3) on two tongue bars, the only part touching the case: the rest stays 1 mm off its back. 130 mm of each tongue engages its groove. |
| USB-C channel | 16 mm wide, 7.2 mm deep, a **1.2 mm floor** on the wall side, the dock's full height at x −4, under the case's USB-C window: Josh's plug (10.04 × 5.5) passes it with 3 mm a side. **Plug in, then slide the case down**: the cable runs down the channel and out of the bottom edge. Pushing a plug up the channel into a docked case doesn't work (the receptacle is 11 mm in front of the channel). |
| Wall side | **4 strip bars**, one Command Large Picture Hanging Strip (17206, 19.1 × 92.7 mm, E-D19) each, outlined by a shallow groove so the strips go on straight; clear of the channel. About 5 mm (a mated pair) off the wall; nothing depends on that number. |
| Levelling | An engraved **level line** across the top rail and V **centre notches** at x 0 in the channel floor's top and bottom edges (E-D25: the channel takes the top edge's centre) |
| Taking the case off | **Lift straight up.** The dovetails stop it being pulled outward, so outward force would go into the strips; the README says to lift, never pull. |

### 2.3 The dovetail joint (from Sleeper Agent, scaled up)

Sleeper Agent's dock (§3.13 of its case plan) works and Josh chose it. Reuse its profile and rules, scaled for a part about 10× heavier:

* Grooves in the case, **open at the bottom, closed at the top** (the stop). Tongues on the dock. Gravity pushes the case down into the stop.
* A **0.2 mm gap** all round, closing to **0.05 mm over the last 5 mm** before the stop, so it slides on loose and grips at the end. A lead-in at each groove's mouth: on the case (E-D27) an entry funnel 0.8 mm wider each side, narrowing over 12 mm, with a 1 mm chamfer round the mouth.
* **No knife edges:** a 45° flare at the groove mouth and chamfers on the tongue's top edges keep every feature above the 0.8 mm minimum.
* **Scaled up** *(E1 sizes and checks)*: wider tongues and a longer engagement than Sleeper Agent's 2.0 mm tongues, since this case is far heavier. E0's coupon tests the profile on Josh's printer first.
* Checks like Sleeper Agent's: `dock_vs_case` (contact only), `dock_tongue_gap`, `dock_tongue_snug` (still clear at the stop) and `dock_tongue_snug_max`.

### 2.4 Both parts

| Topic | Proposal |
|---|---|
| Material budget | **As light as stays stiff** (E-D15). E1: the case is 85.4 cm³ (72 % of the old cover's 119), 98 g in Bambu Studio (E2b: 86.3 cm³, 98 g); the dock 63 g; the feet 0.2 g (TPU). |
| Print | The case and the dock print separately, each flat, **no supports**, each within 240 × 240 mm (E-D7). **PLA** (E-D12); the feet in **TPU**. The case prints with **brim ears** at its corners and groove mouths (E-D27): 2 h 48 min, 98 g with E2b's side buttons (E2a's: 2 h 50 min, 99 g). |
| Strip size | Picked in E0 from the **weighed** total (badge + battery + case), against 3M's rating on the pack, with at least **2× margin**. Josh then buys that size. |

## 3. Repository layout

Like Sleeper Agent's `3d-model/`:

```
hardware/calendar_case/
  calendar_case.scad      the case: every parameter at the top; leg, hinge, grooves, side buttons as modules
  wall_dock.scad          the dock (shares the dovetail parameters with the case through dovetail.scad)
  dovetail.scad           the joint profile, used by both parts and the coupon
  tpu_feet.scad           the two press-in TPU feet for the stand's foot bar
  coupons.scad            E0's test prints: the hinge at four clearances, the dovetail at three
  Makefile                make stl | 3mf | previews | check | all
  reference/              STLs of the bezel, PCB + parts, display block, the 505060P battery and a USB-C plug,
                          made once from the repo's STEP files by tools/step_to_stl.py (build123d)
  tools/
    step_to_stl.py        STEP → reference STL (build123d, the same library the old cover uses)
    check_fit.py          interference between each part and each reference part (trimesh); must be zero
    check_dock.py         dock_vs_case, tongue gap, snug zone, USB-C channel vs the plug, folded leg vs dock face
    check_mesh.py         watertight, no non-manifold edges
    check_print.py        bed fit (≤ 240 × 240), volume and grams, minimum wall and web thickness
    check_stand.py        lean angle from the hinge, stop and leg geometry; centre of mass inside the footprint
    render_previews.py    PNG previews (case back/front, leg open, docked, dock both sides, sections)
  stl/ 3mf/               exported prints: case, wall_dock, tpu_feet, coupons
  previews/               PNGs
  README.md               printing, assembly, putting the dock on the wall, docking, charging, freeing the hinge
```

`make check` runs every check and ends with `CASE OK` or a list of failures.

## 4. Phases

| Phase | Brief | Builds | Josh's part |
|---|---|---|---|
| **E0** | [`phases/E0-case-tooling-and-hinge.md`](phases/E0-case-tooling-and-hinge.md) | OpenSCAD set up, reference STLs, the check tools, the **hinge and dovetail coupons** (PLA) | **Print the coupons** and report; **weigh** the badge; measure the battery and its lead |
| **E1** | [`phases/E1-case-and-stand.md`](phases/E1-case-and-stand.md) | `calendar_case.scad`, `wall_dock.scad`, `tpu_feet.scad`: rim, thin back, grooves, battery bay, openings, top-edge levers (side buttons since E2b), stand, dock; all checks pass; previews | Look at the previews |
| **E2** | [`phases/E2-case-print-and-fit.md`](phases/E2-case-print-and-fit.md) | Fixes from the real prints, the README, final exports | **Print both**, fit the badge, try the stand, the dock on the wall, docking, charging docked |

The case track comes **last** (D-38: it needs the most of Josh's time: printing and fitting). It doesn't touch firmware or the USB lock. OpenSCAD's install is pre-approved (D-39).

## 5. Risks

| ID | Risk | Mitigation |
|---|---|---|
| E-R1 | Print-in-place hinge fuses or is too loose on Josh's printer | E0's coupon with four clearances, printed before E1 picks one |
| E-R2 | The stop wears and the lean creeps | A solid stop face (not a detent), tested by Josh with the badge on it for a day |
| E-R3 | The thin rim's snap lips are too weak or crack | E1 keeps the old lip geometry; E2 prints and snaps it 10 times |
| E-R4 | The badge tips forward or slides on the stand (it's light) | `check_stand.py`; TPU feet (E-D13) |
| E-R5 | The dovetail binds, or is so loose the case rattles, on Josh's printer | E0's dovetail coupon at three clearances; the snug zone |
| E-R6 | Pulling the case outward instead of lifting peels the dock's strips | Lift-only joint; the README and an engraved `LIFT` arrow; strips sized with 2× margin |
| E-R7 | The hex pattern makes the back flex, so the grooves, the buttons or the RESET tube move | Solid strips round the grooves and openings; E2 docks it 20 times and presses each 20 times |
| E-R8 | Josh's USB-C plug is bigger than the channel | The channel is a parameter; E2 checks his cable |
| E-R9 | ~~A top-edge lever is fiddly, or its button won't release~~ It happened: Josh couldn't press E1's levers (E2b) → side buttons (E-D28). Now: a side button too stiff, too light or one that self-presses | The test piece (22 min) on the real badge first; the pre-gap, travel and stop are parameters (`nub_gap`, `btn_over`, `bar_len`); E2 presses each 20 times, docked and undocked |
| E-R10 | The battery lead won't reach J1 from the new bay | E0 measures the lead before E1 places the bay |

## 6. Open questions for Josh

All answered on 2026-12-12 (E-D10 to E-D25).

| ID | Question | Answer |
|---|---|---|
| E-OQ1 | Reach the power switch? | Covered is fine (E-D11) |
| E-OQ2 | PLA or PETG? | PLA (E-D12) |
| E-OQ3 | Anti-slip feet? | Printed TPU pads (E-D13) |
| E-OQ4 | Charging | ~~Lift it off~~ → charge in the dock (E-D20) |
| E-OQ5 | Material target | As light as stays stiff (E-D15) |
| E-OQ6 | BOOT hole? | Yes (E-D10) |
| E-OQ7 | Orientation | Landscape only (E-D16) |
| E-OQ8 | Wall mounting | A wall dock that stays up; the case slides out (E-D17) |
| E-OQ9 | Joint | Sliding dovetails (E-D18) |
| E-OQ10 | Dock to wall | ~~Plain Command adhesive strips~~ → Large Picture Hanging Strips, 17206 (E-D19) |
| E-OQ11 | Reachable while docked | User A and USB-C (E-D20); setup means sliding it out (E-D21) |
| E-OQ12 | Desk stand | Keep the folding leg (E-D22) |
| E-OQ13 | User A while docked | ~~Top-edge pad (E-D23)~~ → side pad (E-D28) |
| E-OQ14 | Update now while docked | SW6 with its own pad (E-D24; on the side since E-D28) |
| E-OQ15 | Dock level line | Yes (E-D25) |
