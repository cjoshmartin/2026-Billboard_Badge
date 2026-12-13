# E1: The case, folding stand and wall dock in OpenSCAD

**Wave:** 4, after E0. **Unblocks:** E2.
**Read first:** [`README.md`](README.md), `handoffs/E0.md`, [`../case-plan.md`](../case-plan.md) (all; §2 is the spec), `hardware/back_cover/billboard_back_cover.py` (lips, seat ribs, RESET tube: reuse the ideas, not the code), Sleeper Agent's case plan §3.13 (the dovetail dock).

## Goal
`calendar_case.scad` and `wall_dock.scad` model the thin-backed case with the print-in-place stand and the dock it slides onto. Every check passes, and the previews are ready for Josh.

## In scope
1. Josh's answers are all in the case plan §0 (E-D1 to E-D25); nothing is open.
2. `calendar_case.scad`, every parameter at the top:
   - rim with snap lips and seat ribs
   - **1.2 mm back** with the hex cut-out pattern and solid zones
   - **two dovetail grooves** from `dovetail.scad` with E0's gap: open at the bottom, a stop at the top, the snug zone, in thickened strips that clear the PCB parts, the battery and its lead (choose inward or outward, and say why)
   - battery bay for the 505060P (E0's size) between the leg arms, or wherever E0's lead length allows, with clips or strap slots
   - USB-C window
   - RESET and **BOOT** paper-clip holes with guide tubes (SW1 at (-13.0, 96.0), SW2 at (-39.25, 84.0))
   - **two top-edge levers**: pads on the case's top edge pressing **User A** (SW4) and **update now** (SW6, GPIO15), routed clear of the lanyard bosses and the power switch (SW3)
   - **U-shaped leg** with the print-in-place hinge (E0's clearance), the stop that gives **20°**, folding into a recess **entirely inside the back plane** so the dock slides past it; recesses for the two TPU feet
   - engraved `RESET`, `BOOT`, `A`, `↻` and a `LIFT ↑` arrow
3. `wall_dock.scad`: about 192 × 134 × 6 mm (case plan §2.2), the two tongues, the **USB-C channel** sized for Josh's plug (E0) with a wall-side floor of at least 1.2 mm, four strip pads for E0's strip size, the level line and centre notch.
4. `tpu_feet.scad`: the two press-in feet.
5. One module per feature so E2 can tune them alone.
6. Exports: `stl/` and `3mf/` for the case (back face down), the dock (wall side down) and the feet. Previews: case back and front, leg open, docked (from the side and in section through a dovetail), the dock's two sides.

## Out of scope
Printing (E2). Changing the old `hardware/back_cover/` (leave it as the reference).

## Acceptance checks
**Agent verifies:**
- [x] `make check` ends with `CASE OK`: zero interference with every reference part (bezel, PCB parts, flex loops, battery, USB plug); watertight meshes; each part fits 240 × 240 mm; no feature thinner than its minimum
- [x] `check_dock.py`: the docked case and dock touch only on the dovetails and the stop; the tongue gap and the snug zone are as designed; the folded leg and the TPU feet clear the dock's face; the USB plug fits the channel docked and while sliding
- [x] Volume and grams of each part printed by the check, the case next to the old cover's 119 cm³ (target: as light as stays stiff, E-D15)
- [x] `check_stand.py`: lean **20° ± 1°** at the stop; centre of mass inside the footprint with margin
- [x] The hinge clearance and dovetail gap equal E0's picks
- [x] Each lever presses its switch at the end of its travel (SW4 at (-106.8, 70.0), SW6 at (106.8, 87.0)) and lets it go when released, and the RESET and BOOT holes sit over SW1 and SW2 within 0.3 mm (checked against the reference STL)
- [x] Sliced in Bambu Studio (or by Josh): no supports needed for any part

**Owner checklist (Josh):**
1. *(Optional)* Look at the previews. If Josh doesn't answer, go on to E2: the print is the real check.

## Handoff must include
Volume and estimated grams per part, the stand numbers, the joint numbers, every parameter's final value, and anything E2 should watch when printing.
