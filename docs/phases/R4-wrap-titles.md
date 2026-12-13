# R4: Wrap long task titles onto a second line

**Wave:** after T1 (a follow-up Josh asked for while looking at his real tasks). **Needs the board:** one short session (catch a wake).
**Read first:** [`README.md`](README.md), `handoffs/R1.md`, `R3.md`, `I1.md`, `X1.md`, `T1.md`, [`../design/README.md`](../design/README.md), `calendar-plan.md` §0 (D-25, D-26, D-40, D-42, D-46, D-47) and §5, and `firmware/badge/cal/screens/` (`todo.py`, `layout.py`, `metrics.py`, `fonts.py`).

## Goal
Josh, 2026-12-13: *"if there is space on the screen can you have the long worded task wrap to a second line if there is space on the screen"*. Today a long title is cut with `...` on one line.

## The rule (recorded as D-48)
* A title that doesn't fit wraps to a **second line** at a word boundary, hanging under the title's text. The second line ends in `...` if it still doesn't fit. Never three lines.
* **Wrapping only uses spare space; it never pushes a task off the screen.** The list is laid out with one-line titles first; the height left over is spare; cut titles wrap top first while it lasts. `+ N more` stays the same.
* Indented checklist items and subtasks (D-46) follow the same rule in their narrower column.
* Overdue red, the times/dates column and the group headers are unchanged. Widths are measured with R3's fonts and kerning (`metrics.py`).

## Out of scope
Fonts and sizes (R3), the order of tasks (T1), anything outside the to-do list.

## Acceptance checks
**Agent verifies:**
- [x] Host tests cover every fixture (long titles, busy/overflow, 6-row month), T1's real-shaped TickTick fixtures, a title with no spaces (breaks mid-word, no overflow), `+ N more` never growing, and no clipping or overlap with the calendar, the weather box or the footer (`tests/test_r4_wrap.py`)
- [x] Golden images (`r4-*`) and the `docs/design/` mockups updated; the main screen shows a wrapped title; `pytest firmware/badge/tests` passes
- [x] On the board, Josh's real tasks: an `fbdump` with wrapped titles; drawing under 3 s; the wake's awake time recorded
- [x] The badge left as found: stay-awake off, real schedule, TickTick, city automatic, °F, the merged branch deployed, back to sleep on its own

**Owner checklist (Josh):** a glance at the panel (or the fbdump) with his own tasks.

## Handoff must include
The rule as built, where it lives, the measured draw time and awake time, and what Josh's real list looked like (counts only: the titles are private).
