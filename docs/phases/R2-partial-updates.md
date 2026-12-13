# R2: Partial updates (only redraw what changed)

**Wave:** 1, after R1 (alongside W1 and S1). **Unblocks:** I1.
**Read first:** [`README.md`](README.md), `handoffs/P0.md`, `handoffs/R1.md`, `calendar-plan.md` §0 (D-32, D-35, D-36, D-37), §5 (the redraw rules), §6 (C-4), `firmware/badge/lib/epd_partial.py` (all of it: its header and `start()` explain the limits), `firmware/badge/lib/epd.py` (the full refresh), `user_apps/pong/` (a working user of `epd_partial`).

## Goal
`screens.refresh.update(hash)` puts R1's freshly drawn frame on the panel the cheapest safe way: nothing when nothing changed, a **partial update** of just the changed areas when only black and white change, and a **full refresh** otherwise. It's proved on the real panel with red already showing.

## Why this is a phase of its own
Josh asked for partial updates (D-36), but `lib/epd_partial.py` is **black and white only**. Its `start()` runs a full refresh first if there's any red in the framebuffer ("nothing fast removes red"), and this calendar always shows red (today, overdue, priority). Whether a partial update leaves existing red pixels alone is unknown. This phase finds out before I1 depends on it.

## In scope
1. **Spike first (board lock, a few sessions):** on the real panel, with the calendar drawn by a full refresh (red today cell, red overdue rows):
   - Run a partial update that changes only black/white text in the list, with `start(clean_red=False)` or a variant that keeps the red plane untouched. Does the red stay crisp? Does the changed text come out clean?
   - Repeat 4, 12 and 30 partial updates in a row (a day is at most ~6). Use `tools/badge.py fbdump` for the intended image, and leave the panel showing the 30-update result for Josh's end-of-wave look (don't ask him for photos mid-phase). Does ghosting build up? Does the red fade or speckle?
   - Time each partial update, from `show()` to the panel idle.
   - Check the 00:05 full refresh clears whatever ghosting built up.
   - If the stock module can't do it, try the smallest change to its session (in a copy under `cal/screens/`, never by editing `lib/epd_partial.py` in place without asking Josh). Stop after 2 sessions of trying and report.
2. **Decide with Josh** in the end-of-wave-1 session (one message with what to look at): partial updates on, or every change a full refresh. Record it in `calendar-plan.md` §11.
3. `cal/screens/refresh.py`:
   - Keep the last frame shown in `/data/last_frame.bin` (both planes, 161 KB; write a temp file, then rename).
   - `update(hash)`: same hash as RTC memory → nothing. Otherwise compare the planes, collect the changed boxes, and choose a partial update (every changed pixel black or white, before and after; a saved frame exists; partial updates are on) or a full refresh. Return what it did, for the log.
   - **Full refreshes now and then** (D-37): a cap on partial updates in a row, from the spike (for example 8), and always a full refresh at the 00:05 wake.
   - The footer's `Updated · Next` changes every wake (D-37), so most wakes are a partial update of just the footer box. If partial updates end up off, tell I1 to use the D-35 footer (`Changed …`) so wakes don't all become full refreshes.
4. Keep `lib/epd_partial.py` (P0 must not delete it: D-21's clean-up excludes it).

## Out of scope
What's drawn (R1). When a wake happens (S1, I1). Gray levels.

## Acceptance checks
**Agent verifies:**
- [x] Host tests (`tests/test_r2_*.py`): the choice is right for nothing changed, a text-only change, a change touching red, no saved frame, the 00:05 wake, and the cap
- [x] On the panel: a text-only change in the list takes the partial path and finishes in under 2 s; a change to today's cell takes the full path
- [x] The spike's findings (photos, timings, ghosting after 4/12/30 updates) are in the handoff (timings after 4, 12 and 30; Josh judged red and ghosting on the panel after a full refresh + 8 partial updates; no photos: no camera)
- [x] `last_frame.bin` survives a reset, and a missing or corrupt one falls back to a full refresh

**Outcome (2026-12-13, D-40):** red clean, but the ghosting bothered Josh → **partial updates off**, full refreshes only; the code stays behind `refresh.PARTIAL`. See `handoffs/R2.md`.

**Owner checklist (Josh):** in the end-of-wave-1 session (done 2026-12-13):
1. Look at the panel after the spike's 4, 12 and 30 partial updates: is the red still clean, and is there ghosting you mind?
2. Say partial updates on, or always full refreshes.

## Handoff must include
The spike's findings and Josh's decision, the partial-update cap, the timings, and how I1 calls `update()`.
