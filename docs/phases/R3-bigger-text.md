# R3: Bigger small text (runtime fonts)

**Wave:** 2, alongside I1 (it only changes how the screens draw text). **Unblocks:** X1 (weather draws with the same fonts).
**Read first:** [`README.md`](README.md), `handoffs/R1.md` and `handoffs/R2.md` (the font findings), `calendar-plan.md` §0 (D-42), [`../design/README.md`](../design/README.md), `firmware/tools/build_schedule_fonts.js`, `firmware/badge/lib/smooth_text.py`, `firmware/badge/lib/binfont.py`.

## Goal
The text Josh found too small from across the room is bigger, with real bold weights, and nothing else on the screens gets worse.

## Josh's answers (2026-12-13, looking at the panel)
* Main screen: the **16 px task titles are fine**. The **14 px group headers, times and footer are too small.**
* Setup screen: everything readable, but **the footer is a little hard to read**.
* The flashed firmware has Montserrat **14, 16, 24, 28–48** only (R2 checked on the board), so 18–20 px needs runtime `.bin` fonts. They load with the firmware's own `lvgl.binfont_create_from_buffer` (no reflash). D-42 chose this over a firmware rebuild.

## In scope
1. Build `.bin` fonts with the repo's pinned pipeline (`firmware/tools/build_schedule_fonts.js`, `lv_font_conv` 1.5.3), ASCII plus `°`, `·`, `…`, `↻`, and the characters the long-titles fixture needs or a clean fallback for them. Real Montserrat **Bold/SemiBold** weights where the design uses them. Put them in `firmware/badge/data/fonts/` with their OFL notice; keep the total under 120 KB.
2. Sizes (*proposed; adjust if the layout check says so*): group headers **18 px Bold caps**; times and overdue dates **18 px SemiBold**; footer **18 px**; the setup screen's labels and footer **20 px**. Task titles stay **16 px** (Josh said fine) unless 18 fits with no fewer rows on the busy fixture; then 18.
3. `cal/screens/fonts.py`: load the `.bin` fonts once per boot, fall back to the built-in size if a file is missing, and keep R1's measurements in step (regenerate the width tables or measure at runtime, whichever R1's `metrics.py` needs).
4. Regenerate R1's golden images and `docs/design/` mockups (`tools/make_mockups.py`: same sizes) and update `docs/design/README.md`'s size table.
5. Keep the **bottom of the right-hand panel free for the weather box** (X1): reserve at least 64 px under the calendar grid, in every month, including 6-row months. Shrink the grid's row height, not the day numbers, to make room.

## Out of scope
Weather data and its box (X1). Anything not about text size.

## Acceptance checks
**Agent verifies:**
- [ ] Every screen renders from the fixtures with the new fonts in the simulator and on the board; golden images updated; `pytest firmware/badge/tests` passes
- [ ] The busy fixture still shows `+ N more` correctly; no text overlaps or clips (check the long-titles and 6-row fixtures)
- [ ] A missing font file falls back to the built-in size without crashing
- [ ] Drawing a screen still takes under 3 s on the board, fonts loading included
- [ ] At least 64 px free under the grid in a 5-row and a 6-row month

**Owner checklist (Josh):** one look from across the room at the main and setup screens (batched with X1's look if X1 is close behind).

## Handoff must include
The sizes chosen and why, the font files and their sizes on flash, draw times, and how X1 should use the fonts and the reserved space.
