# I1: Integration and hardening: the wake cycle (on demo tasks)

**Wave:** 2. **Depends on:** R2, W1, S1 merged. **Unblocks:** T0 (wave 3). TickTick comes after this phase (D-38), so I1 runs on **demo tasks** (`cal/source_demo.py`, `task_source: "demo"`).
**Read first:** [`README.md`](README.md), **every** handoff in `docs/handoffs/`, `calendar-plan.md` §0, §1 (battery), §2.1 (the flowchart is the spec), §3.2 (triggers), §5 (redraw policy), §6, §7, §8, §10.

## Goal
`main.py` does plan §2.1 end to end on battery, with demo tasks: wake, set up if needed, get the tasks, update only what changed, sleep until the next wake. It's hardened, and its battery life is estimated. T1 later only has to switch the task source.

## In scope
1. `main.py` and `boot.py`: the wake cycle using C-4 to C-6 and the task source named by `task_source` in `config.json` (`demo` now; `ticktick` after T1, through C-7). No logic that belongs in a track's module; if something's missing there, list the fix in the handoff (small fixes are allowed when an acceptance check needs them).
2. Wakes: the timer, the **update-now button** (GPIO15, D-33; `power.wake_reason()`), RESET, power-on; all run the same cycle. Triggers: no Wi-Fi saved; User A held at reset (D-19); `failed_wakes >= 3`. Leave a clear hook for T1's "no TickTick token → Connect-TickTick screen" (`AuthError`).
3. Failure paths: Wi-Fi fails or the source fails → `failed_wakes += 1`, offline bar over the saved `tasks.json`.
4. Putting it on the panel: R2's `screens.refresh.update(hash)` picks nothing or a full refresh (§5, D-40: partial updates are off). The footer shows `Changed …` (D-35), so a wake where nothing changed doesn't touch the panel. Log which path ran. Pass `full=True` on the 00:05 wake (the date changes anyway).
5. LEDs (D-41): **only on a button or RESET wake** (`power.wake_reason()` is `button` or `reset`), start a **dim blue chase within a second of boot**, before Wi-Fi, and keep it running through the fetch and the draw; at the end a **short green flash** if the wake worked (changed or not) or **red** if Wi-Fi or the fetch failed; then dark. Scheduled (timer) wakes stay dark. Build on S1's `power.leds_busy(on)`; the result flash can live in `power` or `main.py`.
6. Portal timed out with no Wi-Fi ever saved → sleep until the next scheduled wake, which opens the portal again (D-28).
7. Low battery: below the threshold, draw "Charge me" once and sleep until USB power is seen (a long timer wake checks; S1's `power` tells USB from battery).
8. A whole-cycle watchdog (`machine.WDT`, for example 180 s), so a hang can't keep the radio on.
9. A **test schedule** switch in `/data/dev.json` (for example `{"wake_every_min": 10}`) so the timed checks take minutes, not days, and a **demo clock** switch so the 00:05 checks don't wait for midnight. Off by default.
10. `tools/readlog.py`: reads `/data/log.txt` when the badge is plugged in (USB serial is gone during sleep) and prints one line per wake: reason, awake time, refresh path (none / full; partial only if the switch is ever turned on), battery voltage and %, failures, heap minimum.
11. Hardening pass: no secrets in logs (grep a full run's log); `secrets.json`, `tasks.json` and `last_frame.bin` written atomically; the portal's request-size limits; a corrupt `tasks.json` or `config.json` falls back to defaults instead of crashing.
12. **Battery life, estimated:** there's no meter (D-22), so estimate from P0's datasheet sleep figure, this phase's measured awake **time** per wake type and the 1800 mAh cell (D-18). Write it into the handoff and plan §7.
13. `firmware/badge/README.md`: what the calendar does, which battery fits (plan §1), setup, re-setup (User A + RESET), the update-now button, flashing.
14. At the end: dev stay-awake flag, test schedule and demo clock **off**, calendar branch deployed. *(Changed 2026-12-13 by the coordinator: I1 leaves stay-awake **on**, because X1 and T1 still need the board; turning it off moves to T1, the last firmware phase. Test schedule and demo clock are off.)*

## Out of scope
TickTick (T0, T1). The case (E0–E2). A multi-day soak (D-17).

## Acceptance checks
**Agent verifies (stay-awake flag off for the timed tests):**
- [x] Fresh board (`tools/deploy.py --full`, no `secrets.json`) → setup screen → setup from the Mac's Wi-Fi (pre-approved) → calendar drawn with demo tasks → sleeps until the right wake time
- [x] Update button (SW6) during sleep → wake → nothing changed → **the panel isn't touched** (D-40); the LEDs show the blue chase within ~1 s of the press, then a green flash, then dark; back to sleep
- [ ] Same with Wi-Fi off (router off or a bad saved password): blue chase, then a **red** flash *(software path verified on the badge; the red flash wasn't watched by eye)*
- [x] A scheduled (timer) wake leaves the LEDs dark the whole time
- [x] A demo task renamed in `tasks_*.json` on the board → update button → **full refresh** with the new title and the footer's `Changed` time (D-40)
- [x] A demo task made overdue (red) → full refresh
- [x] Router off (or a wrong saved password) for 3 wakes (test schedule) → the setup screen with the red notice appears on the 3rd; fixing it keeps working
- [x] User A held at reset → setup screen
- [x] The 00:05 wake (demo clock) moves "today", re-buckets overdue and does a full refresh
- [x] **1-hour run on battery** with the test schedule (a wake every 10 min): all 6 wakes in `tools/readlog.py`, none more than 1 min late, no watchdog resets; `battery_pct()` on battery recorded
- [x] Awake time recorded for each wake type: nothing changed, full, offline
- [x] Battery-life estimate written down
- [x] Hardening checks in step 11 each pass

**Owner checklist (Josh), one session:**
1. Set it up once from your phone: forget the Wi-Fi (the agent does it), scan the QR, pick your Wi-Fi. Did the setup page open by itself? (This is the phone check W1 left for here.)
2. Unplug USB for the 1-hour battery run (the agent says when), then plug it back in.

## Handoff must include
Awake time per wake type and refresh path, the battery-life estimate and how to read the real one from the logs, every fix made in another track's files, the hook T1 uses for the task source and `AuthError`, and the final `/data/dev.json` state.
