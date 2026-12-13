# Handoff: <ID> <phase name>

*Agent finished on: YYYY-MM-DD · Branch: `cjoshmartin/cal-<id>` · PR: <link>*

## Status
- [ ] Every acceptance check in the brief passes (list any that don't, with the reason)
- [ ] `pytest firmware/badge/tests` passes
- [ ] `tools/deploy.py` runs, and the badge boots the calendar branch with this PR merged in
- [ ] Owner checklist completed (paste Josh's answers below)
- [ ] The board was left as found: dev stay-awake flag on, lock released

## What was built
Short list of modules and files added or changed, one line each.

## Contract use
Which contracts (C-1 to C-7) this phase implements or calls. Any place it had to bend one, and Josh's OK (link or quote).

## How to run / test it
Exact commands, including `tools/badge.py` commands and fixtures.

## Measurements
| Item | Value |
|---|---|
| Free heap after boot / minimum seen | |
| Internal RAM minimum (`esp32.idf_heap_info`) | |
| Time for this phase's part of a wake | |
| Anything else this phase measured | |

## Owner checks and results
| Check | Result |
|---|---|

## Changes from the plan
Anything done differently from `calendar-plan.md` or the brief, and why.

## Known issues / tech debt
Each with its severity. Bugs found in other tracks' files go here too (with the file and line), not fixed.

## Notes for the next phase
Gotchas, stubs left to fill in, interfaces to use.
