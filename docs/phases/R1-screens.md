# R1: Calendar screens

**Wave:** 1, with W1 and S1. **Unblocks:** R2.
**Read first:** [`README.md`](README.md), `handoffs/P0.md`, `calendar-plan.md` §0 (D-4 to D-7), §2.3, §4.3 (order), §5, §6 (C-1, C-4), [`../design/README.md`](../design/README.md) and every image there, `firmware/badge/apps/schedule.py` from git history (how LVGL is used on this panel).

## Goal
Every screen in `docs/design/` is drawn by the firmware in LVGL from fixtures, matching the mockups' layout and red rules, and returns a render hash.

## In scope
1. `cal/screens/layout.py` (pure, host-tested): which tasks fit, group headers never orphaned, the `+ N more` line, title cutting by measured width, the group order (overdue → today → later days → ANYTIME for undated tasks, only if there's room, D-26), open checklist items as indented smaller rows under their task (D-25), counted as rows but not as tasks in `+ N more`; plan §4.3).
2. `cal/screens/month.py` (pure, host-tested): month grid with **Monday first**, 5 or 6 rows, today, per-day task squares (max 4 then `+`), which squares are red.
3. `cal/screens/todo.py`, `calendar.py`, `status.py`: LVGL drawing for C-4's four calls, the offline bar, the footer (12-hour `Updated 12:00 PM · Next 6:00 PM`, D-37, in its **own fixed box** so it can be partial-updated alone; the D-35 fallback `Changed 7:00 AM` as an option; battery icon in 5 levels).
4. `fonts.py`: font choices from the design README, using built-in Montserrat sizes. If a weight isn't built in (ExtraBold, for example), pick the closest built-in and note it; don't add fonts without asking Josh.
5. Render hash: a stable hash of the **inputs that change pixels** (date, visible rows, banner, battery bucket, the footer's text). Draw into the framebuffers only; **don't start a refresh** (R2's `refresh.update()` does that). Keep the list, the grid and the footer in fixed regions, so a text change stays inside a small box for R2's partial update.
6. Overdue is computed from `today` passed in, not stored, so the offline screen re-buckets correctly.
7. Golden images: draw each fixture (from P0 and, once T0 lands, T0's `expected.json`) in the simulator (or on the board with `tools/badge.py fbdump`; T0's fixtures come later, in wave 3), save them to `firmware/badge/tests/golden/`, and add a test that flags a changed image.

## Out of scope
Deciding when to refresh (I1), fetching (T1), the clock (S1). Gray or partial refresh. Any button behaviour (D-10).

## Acceptance checks
**Agent verifies:**
- [x] Layout tests: empty list; 1 task; overflow fixture (60 tasks) shows `+ N more` with the correct N; no orphan header; long titles cut with `…`; checklist items never split from their task's row at the bottom edge; ANYTIME appears in the light-month fixture and not in the overflow one (matches `screen-07` and `screen-01`)
- [x] Month tests: Dec 2026 (5 rows, starts Tuesday), a 6-row month, February 2027, today in the first and last cell
- [x] Red appears **only** for today, overdue tasks/squares, the priority-5 `!` and the offline bar (checked on the golden images by counting red pixels per region)
- [x] Each of the seven screens rendered from fixtures, golden images committed, side by side with the mockups in the handoff
- [x] The render hash is the same for the same inputs, and changes when a visible input changes
- [x] Drawing a screen takes under 3 s on the board, not counting the panel refresh (measured)

**Owner checklist (Josh):** in the end-of-wave-1 session (phases README, "Josh's touchpoints"): look at the main screen and the setup screen on the real panel. Readable from across the room? Anything to change? Until then, check everything with `fbdump`.

## Handoff must include
Golden-image paths, render times, font substitutions, and how I1 should call C-4.
