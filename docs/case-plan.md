# Calendar case, folding stand and wall dock: plan

*Written 2026-12-12 by Claude from Josh's answers in the session. Status: **Draft, waiting for Josh's review.** Part of [`calendar-plan.md`](calendar-plan.md) (track E, §9).*

Two parts, modelled in **OpenSCAD**, plus small TPU feet:

1. **The case**: a new back for the calendar that uses much less material than the existing back cover, with a **print-in-place folding stand** for a desk (like a picture frame).
2. **The wall dock**: a plate that stays on the wall on **Command strips**. The case **slides down onto it** on two dovetails and **lifts off** to press RESET or to stand on a desk, like an iPad wall mount. While it's docked you can still charge it (a USB-C channel in the dock) and press **User A** and **update now** (two pads on the case's top edge).

![Back of the case](design/case-back-sketch.png)

![The wall dock](design/case-dock-sketch.png)

![Side views](design/case-side-sketch.png)

*Concept sketches, to scale, drawn from the badge's real coordinates by [`design/tools/make_case_sketch.py`](design/tools/make_case_sketch.py). The OpenSCAD model replaces them once E1 exists.*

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
| E-D23 | User A while docked | **A top-edge push pad** (a printed lever from SW4 up to the case's top edge) |
| E-D24 | Update now | **SW6 (GPIO15)** means "update now" (calendar plan D-33), with **its own top-edge pad** at the other end, so it works docked |
| E-D25 | Dock levelling | **Yes**: an engraved level line and a centre notch |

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

## 2. Design (proposals for E1, except where §0 decides)

### 2.1 The case

| Part | Proposal |
|---|---|
| Rim | Keep the old cover's idea: side walls with 1 mm snap lips over the bezel's front face, and seat ribs pressing on the bezel border, never the glass. Walls thinned to what the snap still needs (E1 tests 1.6 mm). |
| Back plate | **1.2 mm** (E-D3) with a **hex cut-out pattern** (about 11 mm hexes, 2 mm webs). Solid where things attach: the dovetail grooves, the hinge, the leg's recess edge, the battery bay, the USB-C window, the RESET/BOOT tubes and the PCB band. |
| Dovetail grooves | **Two**, at about x = ±78, running from the bottom edge up to a **closed end (the stop)** just below the PCB band. The groove needs about 3.2 mm of solid material, so the back is thickened in a strip round each groove. Whether that strip stands inward (into the cavity) or outward is E1's call, checked against the PCB parts, the battery and its lead (§2.3). |
| Cavity | Same 8.5 mm behind the bezel: fits the 5 mm battery and the PCB parts. |
| Battery bay | Moved **between the leg arms, below the USB-C window** (clear of the grooves and the leg recess). Holds the cell with two printed clips or a strap through two slots *(E1 picks)*. If the lead won't reach J1 from there (E0 measures it), E1 finds the nearest spot that clears the grooves. |
| Stand | A **U-shaped leg**: two arms joined by a foot bar, folding flat into a recess **entirely inside the back plane**, so the dock's face slides past it. The arms straddle the USB-C window and the battery. **Two TPU pads press into the foot bar** (E-D13), in recesses so they sit flush when folded. **Print-in-place hinge** (E-D4) printed lying flat with the back, with a **hard stop at about 40° between leg and back**, which gives the **20° lean** (E-D5). Hinge about 115 mm above the bottom edge; leg about 115 mm, foot about 110 mm behind the front edge. E1 computes the exact numbers in the `.scad` file and the stability check. |
| USB-C | The old plug window. It lines up with the dock's channel when docked. |
| Top-edge pads | **Two printed levers** (E-D23, E-D24), each turning a downward push on a pad in the case's **top edge** into a press on a switch on the PCB's back: **User A** (SW4, (-106.8, 70.0)) at one end, **update now** (SW6, (106.8, 87.0); its silkscreen says "Menu −") at the other. Routed clear of the lanyard bosses and the power switch. Labelled `A` and `↻`. (A flap on the back can't be pressed docked: the back faces the dock and the wall.) User A does nothing on its own today; setup is User A + RESET (calendar plan D-19). |
| RESET, BOOT | Paper-clip holes with guide tubes on the back, as on the old cover. **Reachable with the case out of the dock** (E-D21). |
| Power switch, other buttons | Covered (E-D11; Menu −, Menu + and User B are unused) |
| Labels | `RESET`, `BOOT` engraved by their holes; `A` and `↻` on the top-edge pads |

### 2.2 The wall dock

| Part | Proposal |
|---|---|
| Size | About **192 × 134 mm, ~6 mm thick**, behind the case and **below the PCB band**, so it's hidden when docked. Prints flat, wall side down. |
| Tongues | Two dovetail tongues matching the case's grooves (§2.3), running almost the dock's full height |
| USB-C channel | A channel in the case side of the dock, from its **bottom edge** to its top, in line with the case's USB-C window. Deep enough for a typical straight USB-C plug's overmold (the old cover's check used 12.4 × 25 × 6 mm), with a **floor of at least 1.2 mm on the wall side** so the dock stays one piece. Plug in before sliding the case down, or push the plug up the channel into the docked case; the cable leaves at the bottom. |
| Wall side | **4 pads for Command Large Picture Hanging Strips** (E-D19; about 19 × 93 mm each), 0.5 mm recessed outlines so the strips go on straight; clear of the channel |
| Levelling | An engraved **level line** and a centre notch on the top edge, so it goes on straight (E-D25) |
| Taking the case off | **Lift straight up.** The dovetails stop it being pulled outward, so outward force would go into the strips; the README says to lift, never pull. |

### 2.3 The dovetail joint (from Sleeper Agent, scaled up)

Sleeper Agent's dock (§3.13 of its case plan) works and Josh chose it. Reuse its profile and rules, scaled for a part about 10× heavier:

* Grooves in the case, **open at the bottom, closed at the top** (the stop). Tongues on the dock. Gravity pushes the case down into the stop.
* A **0.2 mm gap** all round, closing to **0.05 mm over the last 5 mm** before the stop, so it slides on loose and grips at the end. A lead-in chamfer at each groove's mouth.
* **No knife edges:** a 45° flare at the groove mouth and chamfers on the tongue's top edges keep every feature above the 0.8 mm minimum.
* **Scaled up** *(E1 sizes and checks)*: wider tongues and a longer engagement than Sleeper Agent's 2.0 mm tongues, since this case is far heavier. E0's coupon tests the profile on Josh's printer first.
* Checks like Sleeper Agent's: `dock_vs_case` (contact only), `dock_tongue_gap`, `dock_tongue_snug` (still clear at the stop) and `dock_tongue_snug_max`.

### 2.4 Both parts

| Topic | Proposal |
|---|---|
| Material budget | **As light as stays stiff** (E-D15). The check prints volume and grams for each part, and the case against the old cover's 119 cm³. |
| Print | The case and the dock print separately, each flat, **no supports**, each within 240 × 240 mm (E-D7). **PLA** (E-D12); the feet in **TPU**. |
| Strip size | Picked in E0 from the **weighed** total (badge + battery + case), against 3M's rating on the pack, with at least **2× margin**. Josh then buys that size. |

## 3. Repository layout

Like Sleeper Agent's `3d-model/`:

```
hardware/calendar_case/
  calendar_case.scad      the case: every parameter at the top; leg, hinge, grooves, lever as modules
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
| **E1** | [`phases/E1-case-and-stand.md`](phases/E1-case-and-stand.md) | `calendar_case.scad`, `wall_dock.scad`, `tpu_feet.scad`: rim, thin back, grooves, battery bay, openings, top-edge levers, stand, dock; all checks pass; previews | Look at the previews |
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
| E-R7 | The hex pattern makes the back flex, so the grooves, the lever or the RESET tube move | Solid strips round the grooves and openings; E2 docks it 20 times and presses each 20 times |
| E-R8 | Josh's USB-C plug is bigger than the channel | The channel is a parameter; E2 checks his cable |
| E-R9 | A top-edge lever is fiddly, or its button won't release | E2 presses each 20 times, docked and undocked; fallback: a back flap, pressed with the case out of the dock |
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
| E-OQ13 | User A while docked | Top-edge pad (E-D23) |
| E-OQ14 | Update now while docked | SW6 with its own top-edge pad (E-D24) |
| E-OQ15 | Dock level line | Yes (E-D25) |
