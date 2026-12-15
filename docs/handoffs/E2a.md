# Handoff: E2a Groove mouths (a print-and-fit fix within E2)

*Agent finished on: 2026-12-16 · Branch: `cjoshmartin/cal-e2a-groove-mouth` · PR: see the PR into `cjoshmartin/e-paper-calender`*

## Status
- [x] `make all` in `hardware/calendar_case/` ends with **`CASE OK`** (stl, 3mf, previews, check), including the docked checks (gaps, snug zone, contact only on the dovetails, lift 0..140 mm) and every Bambu Studio slice
- n/a `pytest firmware/badge/tests`, `tools/deploy.py`, the board: the case track doesn't touch firmware or the badge
- [ ] Owner check: Josh reprints plate 1 and tries docking (E2's checklist, "slides down onto it and lifts off 20 times without binding")
- n/a The board: not used

## Josh's report
2026-12-16, after printing plate 1 of `3mf/calendar_case_all.3mf` (PLA, Bambu A1, textured PEI, back face down): "Can you fix the back case the part where it slides in on the case that goes over the board — it curls where you first start to slide it in, so it's hard to take it on and off." The dock (plate 2) is fine.

## Mechanism (from the geometry; no photo)
- The grooves' mouths are on the open bottom edge at x = ±95, about 20 mm from the bottom corners of a 231 × 193 mm flat PLA part with 16.6 mm walls all round: the usual place for corner lift. E1's slicer settings gave **no brim at all** (Bambu's auto brim decides none for a flat part).
- Each groove splits the bed contact at the mouth: the bottom face there is two lips, about 2.2–2.8 mm wide, either side of a 9.6 mm slot, under a 3.4 mm strip whose end is only joined to a 1.6 mm wall. A strip end like that curls up easily as the layers above shrink.
- E1's lead-in barely opened the mouth: `dt_lead` 0.6 tapered from 1 mm outside the part to 0.6 mm inside, so at the mouth the gap was about **0.42 mm instead of 0.20**, gone after 0.6 mm. Any curl or elephant's foot at the entry pinched the tongue.
- (b) in the brief, the groove's ceiling as a bridge, is unlikely to be the cause: each ceiling line spans across X between the lips and the bottom wall, anchored at both ends.

## What was built
| File | What |
|---|---|
| `dovetail.scad` | `dt_groove()` takes `lead_len` and `mouth_ch` (and `dt_lead_len`, `dt_mouth_ch` defaults, 0): with `lead_len` > 0 the lead-in is an entry funnel, `lead` extra each side at the mouth narrowing to `clear` over `lead_len`, with a 45° `mouth_ch` chamfer round the mouth's edge. `lead_len` 0 is E0's lead-in, so the **coupons are byte-identical** (and the Makefile's `dt_case_nogap` fixture still passes `-D dt_lead=0`) |
| `calendar_case.scad` | `mouth_lead` 0.8, `mouth_lead_len` 12, `mouth_ch` 1.0; `mouth_blocks()`: a 20 × 16 × 6 mm block round each mouth (strip 14 × 3.4), ramping back down to the strip over 4 mm, inside the case, merged with the bottom wall (nothing of the badge is within 3 mm of it); hex holes kept off it; two asserts keep ≥ 1 mm round the funnel; echoes `mouth_lead`, `mouth_lead_len`, `mouth_ch`, `mouth_half`, `mouth_roof` |
| `tools/brim_ears.py` (new) | Adds brim ears to a project: brim type `brim_ears` on the case object and `Metadata/brim_ear_points.txt` (format v1, points in the volume's mesh frame, `volume_idx` 0; found by reading Bambu Studio's source and confirmed by slicing). 8 ears, r 8: the four corners and the bottom edge either side of each mouth, 1 mm outside the mouth's slot |
| `tools/project_all.py` | Adds the ears to plate 1's case; `--check` also checks plate 1's first-layer brim: present, on the bed, no brim point inside either groove's slot (`--info build/case_info.json`) |
| `tools/check_cover.py` | Adds a cut just above the funnel's roof (the funnel opens the bottom edge up to 4.2 mm; it's roofed by the block) |
| `tools/run_checks.py` | New check: docked, the gap 3 mm inside each mouth is the funnel's (0.855 mm); bad fixture: E1's mouth (0.200, fails) |
| `Makefile` | `3mf/calendar_case.3mf` and `calendar_case_all.3mf` get the ears (they now depend on `build/case_info.json` and `brim_ears.py`); `build/case_e1_mouth.stl` fixture; **fixed** `make previews`, which never rebuilt E1's views (`E1_VIEWS` was defined after `PREVIEWS` expanded it) |
| `stl/calendar_case.stl`, `3mf/calendar_case.3mf`, `3mf/calendar_case_all.3mf`, `previews/case_*.png`, `docked.png`, `stand.png` | Regenerated |
| `README.md` (top level), `hardware/calendar_case/README.md`, `docs/case-plan.md` (E-D27, §2.1, §2.3, §2.4) | Docs |

**Unchanged:** `stl/wall_dock.stl`, `stl/tpu_feet.stl` and every coupon STL are byte-identical to before. In `3mf/calendar_case_all.3mf`, plates 2 and 3's meshes (`object_2.model`, `object_3.model`, vertices and triangles), their placements and the project settings are identical; only plate 1's mesh and its brim ears changed. `3mf/wall_dock.3mf`, `tpu_feet.3mf`, `coupons.3mf` are not touched.

## How to run / test it
```sh
cd hardware/calendar_case
make all       # ~1 min with the build/ cache; ends with CASE OK
python tools/project_all.py --check --info build/case_info.json 3mf/calendar_case_all.3mf   # plates + brim
```

## Measurements
| Item | Before (E1) | After (E2a) |
|---|---|---|
| Plate 1 (case), Bambu Studio 02.09.02.62, A1 | 2 h 47 min (9998 s), 98.1 g, no brim | **2 h 50 min (10184 s), 98.9 g**, 8 brim ears |
| Plate 2 (dock) / plate 3 (feet) | 1 h 41 min, 63.3 g / 2 min, 0.2 g | the same |
| Case volume | 85.4 cm³ | 87.1 cm³ |
| Gap at the mouth / 3 mm in | ~0.42 / 0.20 mm | 2.0 (chamfer) / **0.855 mm**, 0.20 from 12 mm in |
| Brim footprint on the bed | none | x 5.1 … 250.9, y 24.2 … 231.8 (246 × 208 mm) on the 256 × 256 bed |
| Walls round the funnel | | ≥ 1.8 mm over its roof at the mouth, ≥ 3.2 mm beside it |

## Owner checks and results
| Check | Result |
|---|---|
| Reprint plate 1, peel the ears, dock and undock 20 times | Not done yet |

## Changes from the plan
- E-D27 added to the case plan (Josh's report, quoted). The joint's profile, `dt_clear` (0.20), the snug zone and the tongue are unchanged.
- The brief suggested an outer brim or brim ears; an outer brim (tried) runs up inside both grooves for their whole length, so the case uses placed ears. Bambu's `brim_ears` type has no automatic corner detection in 02.09 (it draws only placed points), so the points are written into the project.

## Known issues / tech debt
- **The mechanism is inferred** (low): no photo of the curl. If the reprint still binds, ask which way the lip moved (up into the groove, or the whole corner lifting) and look at `mouth_lead` / `mouth_t`, or a raised bed temperature for plate 1.
- `brim_ear_points.txt` is an undocumented Bambu Studio format (low): if a future Bambu Studio changes it, `project_all.py --check` fails ("no brim on the first layer") rather than silently printing without ears.
- `check_cover.py`'s second outline cut now includes the funnel's roof height; the check's teeth (band_closed, the back-face cut) are unchanged.

## Notes for the next phase (E2)
- Josh reprints **plate 1 only**. His current print can be eased (README: "If the groove mouth is tight on an older print").
- If the ears ever need moving, they're in `tools/brim_ears.py` (`ear_points()`), or by hand in Bambu Studio's Brim Ears tool.
