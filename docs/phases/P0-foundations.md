# P0: Foundations (contracts, tools, board update, power check)

**Wave:** 0, alone. **Unblocks:** R1, W1, S1 (wave 1).
**Read first:** [`README.md`](README.md), `calendar-plan.md` §0, §1, §2, §6, §7, §9, §0 (D-18 to D-23), §12, `firmware/README.md`, `firmware/sim/SIMULATOR.md`.

## Goal
After P0, three agents can start at once: the contracts are frozen in code with fixtures, the board runs a current firmware with the calendar skeleton, every agent can drive the board safely through one tool, and the battery is connected the right way round.

## In scope
1. **Battery:** Josh's 505060P (D-18) is connected and its polarity was checked from a photo on 2026-12-12 (black to `BAT −`, red to `BAT +`). Battery tests are allowed. **Don't remove the battery-sense divider resistor** the silkscreen offers to save 18 µA: battery % needs it.
2. **`tools/badge.py`**: raw-REPL helper with pyserial. Commands: `lock --who --minutes`, `unlock`, `status`, `run <file|-c code> [--timeout]`, `put <local> <remote>`, `get`, `ls`, `rm`, `reset`, `fbdump <out.png>` (reads the two framebuffers and writes a 3-colour PNG), `wait-port` (after reset or sleep). Every command except `lock`/`status` refuses to run without the caller's lock (§9.4). Interrupting `main.py` must be clean: see the handoff note below about leftover asyncio tasks.
3. **`tools/deploy.py`**: copies `firmware/badge/` to the board, only changed files (hash compare), then resets. `--full` wipes `/cal` and `/apps` first.
4. **Bring the board up to date:** flash the current `firmware/bin/` build with esptool (or build it if the bins are stale), then deploy this repo's `firmware/badge/`. Write `/data/hwconf` if the panel isn't B1 (check with Josh's eyes if unsure).
5. **Remove what the calendar doesn't use** (hard fork, D-21): `apps/`, `lib/app_switcher.py`, `lib/app_list.py`, unused drivers (`presence.py`, `sao.py`, …; **keep `epd_partial.py`**, R2 needs it) and `user_apps/`. Keep what the calendar needs (`epd.py`, `large_png.py`, `led_bar.py`, `button.py`, `board.py`, `json_configs.py`, fonts). List every deletion in the handoff.
6. **Skeleton**: `main.py` runs the wake cycle of plan §2.1 with every step as a stub that logs (`cal/log.py`), then, because `/data/dev.json` has `stay_awake: true`, returns to the REPL instead of sleeping. `boot.py` reads GPIO39 (User A) at the very start and stores "held at reset" for the cycle, and logs the wake reason (`machine.wake_reason()`: timer, the GPIO15 button, reset or power-on).
7. **Contracts**: `cal/contracts.py` with C-1 to C-7 from plan §6 (constants, field names, validation helpers like `validate_tasks(doc)`). `cal/config.py` for C-2/C-3 with defaults. `cal/wifi.py` **stub** joining from `/data/dev_wifi.json` (git-ignored), same signatures W1 will keep.
8. **Demo task source** `cal/source_demo.py`: returns the fixture tasks as C-1 (dates shifted so they land around today), so the calendar runs end to end before TickTick (D-38). `task_source` in `config.json` defaults to `"demo"`.
9. **Fixtures** in `firmware/badge/tests/fixtures/`: `tasks_dec2026.json` (the 15 tasks from `docs/design/tools/make_mockups.py`, as C-1), `tasks_empty.json`, `tasks_overflow.json` (60 tasks), `tasks_long_titles.json`, `tasks_month_6_rows.json` (a month that needs 6 rows, for example August 2027 with Monday start), `config_default.json`.
10. **Host tests**: `pytest firmware/badge/tests` runs (a `conftest.py` that puts `firmware/badge` on the path and stubs `machine`, `network`, `lvgl`).
11. **Simulator on macOS**: try to build `firmware/sim/` (Homebrew SDL2). If it works, document the steps. If not, after 1 hour of trying, stop and record why; R1 falls back to `fbdump`.
12. **Measurements**: boot to REPL time; `import lvgl` + display init time; free heap; internal RAM; one full red refresh time; the battery divider values from the schematic; and a **datasheet estimate** of the sleep current (there's no meter, D-22; the LED drain is accepted, D-23).
13. Set `/data/dev.json {"stay_awake": true}` on the board and say so in the handoff.

## Out of scope
Real Wi-Fi setup (W1), screens (R1), time and sleep logic (S1), TickTick (T0/T1).

## Acceptance checks
**Agent verifies:**
- [x] `tools/badge.py lock` blocks a second caller; `run`, `put`, `get`, `reset`, `fbdump` work; `fbdump` of `docs/design/screen-01-calendar.png` drawn on the panel decodes back to the same image
- [x] The board runs this branch: `/apps` is gone, `boot.py` → `main.py` logs each stub step of the wake cycle and stops at the REPL
- [x] Holding User A at reset is logged as `setup_requested=True` (owner check; Josh, 2026-12-13, run by S1: `boot: reset_cause=1 setup_requested=True wake=power_on`). User B (GPIO16) is broken on this badge: never read it
  *(P0: simulated, GPIO39 held low in software across a reset logs `setup_requested=True`; the physical press is left for Josh's end-of-wave-1 session, see `handoffs/P0.md`)*
- [x] `cal/contracts.py` validates every fixture; `pytest firmware/badge/tests` passes
- [ ] `cal/wifi.py` stub joins the dev network and returns `(True, "ok")`; with a wrong password returns `(False, "wrong_password")`
  *(P0: wrong password, missing network and no saved network verified on the board; the join itself waits for Josh's `dev_wifi.json`, see `handoffs/P0.md`)*
- [x] Measurements table filled in
- [x] Simulator: built and documented, **or** the reason it couldn't be

**Owner checklist (Josh):** none. Check the panel with `tools/badge.py fbdump` (D-38).

## Handoff must include
The `tools/badge.py` command list, the datasheet sleep-current estimate and what it means for battery life (plan §7), every file deleted, how to stop `main.py` cleanly from the REPL, simulator status, and anything about the old firmware that surprised you.

> Note from planning (2026-12-12): after Ctrl-C, `main.py`'s asyncio tasks stay queued, and a later `asyncio.run()` from the REPL resumes them (the heartbeat printed again). `tools/badge.py` should reset rather than reuse that state.
