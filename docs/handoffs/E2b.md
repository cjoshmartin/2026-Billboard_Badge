# Handoff: E2b Side buttons (a print-and-fit fix within E2)

*Agent finished on: 2026-12-17 · Branch: `cjoshmartin/cal-e2b-side-buttons` · PR: see the PR into `cjoshmartin/e-paper-calender`*

## Status
- [x] `make all` in `hardware/calendar_case/` ends with **`CASE OK`** (stl, 3mf, previews, check), including the new button checks and their three bad fixtures, and every Bambu Studio slice
- n/a `pytest firmware/badge/tests`, `tools/deploy.py`, the board: the case track doesn't touch firmware or the badge
- [ ] Owner check: Josh prints the button test piece (22 min), tries both buttons on the badge, then reprints plate 1
- n/a The board: not used

## Josh's report
2026-12-16, on the printed case (E1's top-edge levers, E-D23/E-D24): "The buttons don't actually work. I cannot get enough angle and force to press the buttons with the buttons you have designed."

Cause: the pads were 20 to 37 mm from their switches about an 0.84 mm flexure neck, so the pad needed 2.4× (update) to 4.5× (A) the switch's force and moved 0.12 to 0.23 mm, plus the neck's spring; and the neck bent across the print layers. Josh's decision (2026-12-16): **side buttons**, recorded as **E-D28** (supersedes E-D23/E-D24's mechanism).

## Mechanism (E-D28)
Each button is one rigid **bell crank**, printed in place in the case:

* **Pad:** an 8 mm stretch of the side wall beside its switch. Its lower part (back face to Z −2.5) stands out 1.2 mm, the rest 0.4 mm; engraved `A` / the update arrow. Seen from the front: **User A on the left side** (y 66 … 74), **update now on the right side** (y 87.5 … 95.5), both near the top.
* **Foot:** from the pad's bottom along the back plate to a **domed nub 0.30 mm under the plunger**. The tact plungers face the case's back (plunger face at Z −6.6); pressing one is **+Z**, toward the PCB.
* **Pivot:** two **torsion bars**, 1.1 × 1.2 mm, 4.2 mm long, at the top of the wall (Z 3.95 … 5.15), one at each end of the pad, each bridging a 1 mm window. Pressing the pad inward tips the crank about them.
* **Hard stop:** the foot's inner end meets a stop block on the back plate, 1.03 mm (A) / 1.16 mm (update) away, at 0.60 mm of nub lift: the switch's 0.25 mm travel + 0.05.

| | User A (SW4) | update now (SW6) |
|---|---|---|
| Switch arm (pivot to nub) / pad arm (pivot to the press zone's middle) | 7.62 / 10.65 mm | 6.68 / 10.65 mm |
| **Force ratio** (pad force ÷ switch force) | **0.72** | **0.63** |
| Pre-gap (nub lift before it meets the plunger) | 0.300 mm | 0.299 mm |
| Pad travel: to contact / to the switch's full travel / to the stop | 0.41 / 0.76 / 0.83 mm | 0.46 / 0.86 / 0.93 mm |
| Nub into the switch at the stop (checked: 0.25 … 0.40) | 0.33 mm | 0.33 mm |
| Torsion bars' shear strain at the stop (limit 2 %) | 1.4 % | 1.6 % |
| Estimated press force at the click (2.5 N switch, μ 0.3 on the plunger, the bars' twist) | ~3.6 N | ~3.5 N |
| Docked: dock edge inside the pad's face / the pad's back edge off the wall | 13.8 mm / 13.4 mm | 13.0 mm / 13.4 mm |

Why this mechanism (alternatives considered):
* A pad that moves straight in needs the pivot **near the wall and above the pad** (pad below the pivot, nub inward of it). A pad above a pivot on the bed, the other bell-crank layout, sends the pad mostly forward (toward the front face) rather than in, by about 2:1 here, so the finger would have to slide with it.
* A pivot axis along Y must bend about an axis in the layer plane. A **flat web on the bed** would be the strongest such flexure but forces the layout above. A **vertical blade** (like E1's neck) bends across the layers: rejected (that's E1's weakness). **Torsion bars** lying along Y, printed as short bridges, twist: shear along their own lines, no tension across layers.
* A **wedge/ramp** (pad on a cantilever pushing a ramp under the nub) needs a ≥ 45° ramp to print without supports, and PLA on PLA at 45° roughly doubles the force: rejected.

Printability: everything is vertical walls on the bed or the bars' 4.2 mm bridges; Bambu Studio reports no support warnings. The side wall rises to the bezel's front plane (Z 5.15) along each button; on the right that runs from inside the bezel wrap round to a radial face in the PCB's corner arc (a straight cut there left a 0.13 mm sliver, caught by the wall check).

## What was built
| File | What |
|---|---|
| `calendar_case.scad` | E1's levers, their slits, ears and pad labels removed (the top edge is closed). New side buttons: `BUTTONS`, parameters (`btn_len`, `btn_relief`, `btn_proud`, `btn_zone_top`, `bar_len`, `bar_h`, `win_h`, `anchor_len`, `anchor_deg`, `foot_*`, `nub_gap`, `nub_dome`, `btn_over`, `stop_w`, `btn_stop`), derived numbers (`b_*` functions: pivot, arms, the turn at the stop solved for the nub's arc, the stop gap, the nub's offset so it's centred mid-stroke), asserts (force ratio ≤ 1, foot under the switch body at the stop, the update pad and bars on the straight wall), modules `btn_crank`, `btn_bars`, `btn_cut`, `btn_fixed`, `buttons(t)`, the test pieces `coupon(side)`. Parts `buttons`, `buttons_stop`, `coupon_A`, `coupon_U`. Echoes `BUTTON={...}` |
| `tools/check_buttons.py` (new, replaces `check_levers.py`) | Turns each crank about its pivot: rest clear, pre-gap, force ratio, pad travel, first contact = the stop block, nub depth at the stop, the sweep, docked + a finger, bar strain; `--geometry` for numbers only |
| `tools/fixtures/e1_levers.json` (new) | E1's levers as numbers: the must-fail case (4.45:1, 2.40:1; 0.12 / 0.23 mm) |
| `tools/case_info.py`, `tools/run_checks.py`, `Makefile` | `BUTTON` lines; the new check and three bad fixtures (E1's levers, `-D nub_gap=0`, `-D btn_stop=false`); test-piece STLs, mesh, print, slice < 30 min; `3mf/button_coupon.3mf` |
| `tools/case_previews.scad` | `button_section`, `button_side`, `button_coupon` (replace `lever_section`) |
| `stl/calendar_case.stl`, `stl/button_coupon_A.stl`, `stl/button_coupon_U.stl`, `3mf/calendar_case.3mf`, `3mf/calendar_case_all.3mf`, `3mf/button_coupon.3mf`, `previews/` | Regenerated / new |
| `hardware/calendar_case/README.md`, `README.md`, `docs/case-plan.md` (E-D23, E-D24, E-D28, §2.1, E-R9, E-OQ13/14), `docs/phases/E2-case-print-and-fit.md` (checklist wording) | Docs. `firmware/badge/README.md` doesn't mention the case's pads: unchanged |

**Unchanged (confirmed byte-identical):** see Measurements.

## How to run / test it
```sh
cd hardware/calendar_case
make all                                     # ends with CASE OK
python tools/check_buttons.py --info build/case_info.json --buttons build/case_buttons.stl \
    --fixed build/case_fixed.stl --dock build/dock_docked.stl
python tools/check_buttons.py --geometry tools/fixtures/e1_levers.json      # must FAIL
```

## Measurements
| Item | Before (E2a) | After (E2b) |
|---|---|---|
| Plate 1 (case), Bambu Studio 02.09.02.62, A1, same slicer run for both | 2 h 50 min (170 min), 98.9 g | **2 h 48 min (168 min), 98.2 g** |
| Plate 2 (dock) / plate 3 (feet) | 1 h 41 min, 63.3 g / 2 min, 0.2 g | the same |
| Case volume | 87.1 cm³ | 86.3 cm³ (72 % of the old cover) |
| Case outside | 231.3 × 193.2 × 16.7 mm | 232.9 × 193.2 × 16.7 mm (the pads stand out 1.2 / 0.4 mm) |
| Button test piece (`3mf/button_coupon.3mf`, both corners on one plate) | | **22 min, 8.6 g**, no supports |
| Buttons | E1 levers: 4.45:1 / 2.40:1, pad travel 0.12 / 0.23 mm | 0.72 / 0.63, pad travel 0.83 / 0.93 mm (table above) |

**Unchanged:** `stl/wall_dock.stl` and `stl/tpu_feet.stl` are byte-identical (md5 `3d16d408…`, `d2840ea6…`), and so are `3mf/wall_dock.3mf`, `3mf/tpu_feet.3mf` and `3mf/coupons.3mf` (not committed: make had rewritten them with only a new date inside, so they were restored). In `3mf/calendar_case_all.3mf`, plates 2 and 3's meshes (`object_2.model`, `object_3.model`), their placements and the project settings are byte-identical; only plate 1's mesh, its placement (the case is 0.85 mm wider on one side than the other, so Bambu Studio re-centres it by 0.42 mm) and its brim-ear points changed, plus the random per-part UUIDs Bambu Studio writes on every export (as in E2a).

## Owner checks and results
| Check | Result |
|---|---|
| Print `3mf/button_coupon.3mf`, free the pads, try both on the badge (click, force, no self-press, springs back) | Not done yet |
| Reprint plate 1; both side pads 20 presses each, docked and undocked (E2's checklist) | Not done yet |

## Changes from the plan
- E-D23/E-D24's top-edge pads → side pads (E-D28, Josh's decision).
- The update pad sits 0.5 … 8.5 mm above SW6 (y 87.5 … 95.5): with both bars it fills the only straight stretch of the +X wall beside the PCB band (y 83.3 … 99.74); its foot reaches down to the switch. A pad centred on y 87 would put a bar across the bezel's corner, where the wall turns.
- The side walls rise to the bezel's front plane along each button (on the right, beside the PCB band, a 1.6 mm wall from y 80 round into the corner): the bars need that height for the pad's arm to beat the switch's.

## Known issues / tech debt
- **Feel is estimated** (medium): force ~3.5 N assumes a 2.5 N switch, μ 0.3 for the nub sliding ~0.4 mm on the plunger, and PLA's shear modulus for the bars. The test piece is the real check. Knobs: `bar_len` (longer = lighter), `nub_gap` (less dead travel), `btn_over` (more overtravel if a press doesn't always click).
- **Stop depth depends on the print** (low): nominal 0.33 mm into the switch at the stop (0.05 past its travel); a pre-gap printed 0.1 mm larger still reaches the switch's travel minus 0.05, which should still click (tact switches actuate a little before full travel).
- **The test piece is held by hand** (low): it locates on the lanyard pin and the corner walls but has no snap lips; hold it down with a thumb on its back while pressing.
- **check_print's thickness sampling** (low): seeded, but its sample points move when the mesh changes; one intermediate E2b mesh showed a 0.69 mm spot at E2a's groove-mouth chamfer (x 88.8, y −85.2, first layer), which the final mesh's samples miss. Not a new feature; noted in case it reappears.

## Notes for the next phase (E2)
- Josh prints **`3mf/button_coupon.3mf` first**, then **plate 1 only** (the dock and feet are unchanged).
- If the feel needs changing, the parameters above are all at the top of `calendar_case.scad`; `make all` re-derives the stop and checks it.
