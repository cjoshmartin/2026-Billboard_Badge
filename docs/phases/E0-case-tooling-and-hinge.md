# E0: Case tooling, reference models and the test coupons

**Wave:** 4, last (D-38), after T1. **Unblocks:** E1.
**Read first:** [`README.md`](README.md), [`../case-plan.md`](../case-plan.md) (all), `hardware/back_cover/README.md` and `billboard_back_cover.py` (the reference: its coordinates, its `--check`, its keepouts), and Sleeper Agent's dovetail dock: `gh api repos/cjoshmartin/sleeper-agent/contents/3d-model/docs/case-plan.md` §3.13 (read only; reuse the ideas and numbers, write your own OpenSCAD).

## Goal
OpenSCAD and the check tools work from `make check`, the badge's parts exist as reference STLs to check against, Josh has printed the hinge and dovetail coupons and picked clearances, and the badge's weight and battery size are known so E1 can size the strips and place the bay.

## In scope
1. **Install OpenSCAD** (`brew install --cask openscad`; pre-approved, D-39). Record the version in the README; the Makefile checks it.
2. `hardware/calendar_case/tools/step_to_stl.py`: build123d (as the old cover uses) exports reference STLs from `hardware/billboard_mockup-Frame.step` and `hardware/billboard_pcb/billboard_pcb.step`: the bezel, the PCB with its back-side parts, the display block, the display flex loops. Plus simple blocks for the 505060P battery (Josh's measured size, protection board included) and a typical straight USB-C plug (12.4 × 25 × 6 mm overmold, as the old cover's check used). Commit the STLs in `reference/`; check they line up with the old cover's coordinates (case plan §1).
3. `tools/check_fit.py`, `check_dock.py`, `check_mesh.py`, `check_print.py`, `check_stand.py` (case plan §3), with tests that **fail** on known-bad fixtures (an overlapping box, an open mesh, an oversized part, a stand that tips, a tongue with no gap).
4. `dovetail.scad`: the joint profile as a module with every parameter (case plan §2.3), used later by the case, the dock and the coupon.
5. `coupons.scad`, exported as `3mf/coupons.3mf`, printing flat without supports in under 45 min on the Bambu:
   - four short print-in-place hinges at **0.25, 0.30, 0.35 and 0.40 mm** clearance, each with the 40° stop and a stub leg, labelled
   - three short dovetail pairs (a 40 mm groove block with its stop and snug zone, and a matching tongue block) at **0.15, 0.20 and 0.25 mm** gap, labelled
6. `Makefile`: `stl`, `3mf`, `previews`, `check`, `all`; runs OpenSCAD headless.
7. Strips: from Josh's weight (badge + battery, plus an estimate for the case from E1 later), pick the plain **Command adhesive strips** size (E-D19) that four strips hold with ≥ 2× margin, from the pack's rating or 3M's site (dated). Write down the strip dimensions. Josh buys that size.

## Out of scope
The case and the dock themselves (E1).

## Acceptance checks
**Agent verifies:**
- [x] `make check` runs on a trivial test `.scad` and every check reports; each bad fixture makes its check fail
- [x] Reference STLs overlay the old cover with no interference (run the checks on the old cover's STL: it must pass, since it was fit-tested)
- [x] Coupons sliced: no supports, time under 45 min (from Bambu Studio or Josh)
- [x] Strip size chosen with the weight, rating and margin written down (weight: Josh's upper bound, ≤ 1 lb; E2 weighs it)

**Owner checklist (Josh):**
1. Print the coupons on the Bambu in **PLA** (E-D12). Hinges: does each break free by hand, turn smoothly, hold at the stop under a light push? Dovetails: does each slide on without forcing, grip at the end, and not rattle? Which hinge and which dovetail would you pick?
2. Weigh the badge with the battery (kitchen scale is fine).
3. Measure the battery with its protection board (length × width × thickness), and the lead length from the cell to the J1 plug.
4. Measure your USB-C cable's plug (width × thickness × length of the hard part).
5. Buy the Command strips the agent names.

All in one session (phases README, "Josh's touchpoints").

## Handoff must include
The OpenSCAD version, the chosen hinge and dovetail clearances and why, the weight, the battery and plug sizes, the strip size and dimensions, and how to run every check.
