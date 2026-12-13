# T0: TickTick spike

**Wave:** 3 (second to last, D-38), after I1. **Unblocks:** T1 (with Josh's yes to the recommended option).
**Read first:** [`README.md`](README.md), [`../spikes/ticktick-spike-plan.md`](../spikes/ticktick-spike-plan.md) (the whole thing: it's the detailed plan), `calendar-plan.md` §0 (D-2 to D-4), §4, §6 (C-1, C-3), §8, §12 (OQ-2, OQ-4, OQ-8).

## Goal
Answer Q-1 to Q-11 from the spike plan with evidence, recommend option A, B or C, and leave recorded fixtures for T1.

## In scope
1. Spike phases 0 to 5 as written in the spike plan.
2. `tools/ticktick_spike/`: `oauth_local.py`, `compare_endpoints.py`, `badge_tls.py`, `scrub.py`, `README.md`, `.gitignore` (`.env`, `findings/raw/`, `findings/token-response.json`).
3. Scrubbed fixtures in `firmware/badge/tests/fixtures/ticktick/`: one per endpoint method, plus `expected.json` (what should show on 12 Dec 2026 style data, in C-1 shape).
4. `docs/spikes/ticktick-spike-findings.md`.

Josh's part is kept small (D-38): register the app, click Allow once, say yes to the recommendation. The spike's own dev app **creates its test list and tasks through the API and deletes them at the end** (pre-approved, D-39); Josh's real lists are only read.

## Out of scope
The real client (T1). Writing to any list except the spike's own `Calendar spike` list. Building option C's service (only its estimate).

## Acceptance checks
**Agent verifies:**
- [x] Q-1 to Q-11 each answered with evidence and a date (`docs/spikes/ticktick-spike-findings.md`, 2026-12-13)
- [x] The endpoint comparison table shows, for each method, which of the 13 test tasks it got right (16 tasks; `tools/ticktick_spike/findings/compare.md`, 2026-12-13)
- [x] The badge fetched `/open/v1/project` with a **verified** certificate, and a wrong root CA was **rejected**; time and memory recorded (1.6 s, internal RAM min 114 839 B, 2026-12-13)
- [x] Fixtures contain no real titles outside the `Calendar spike` list; `git grep` finds no token or secret (checked against all 77 real titles/ids and the four secrets, 2026-12-13)
- [x] The `Calendar spike` list was created and then deleted through the API; nothing else in Josh's account changed (before/after fingerprint identical; the deleted Inbox test task, made with Josh's OK, is still readable by id, so it's probably in TickTick's Trash)
- [x] Scoring table for A/B/C with one recommendation (A, plus D the personal token; Josh chose A)

**Owner checklist (Josh):**
1. Register the app on ticktick.com (D-24: no app yet) and paste its client ID and secret into `tools/ticktick_spike/.env` (spike phase 1 steps).
2. Click **Allow** once (spike phase 2).
3. Read the one-page recommendation and say yes, or pick another option. The agent records it in `calendar-plan.md` §11 row 21 and fills C-3's `ticktick` shape: the one contract change T0 may make, with Josh's choice quoted.

## Handoff must include
The chosen option, the exact call sequence for T1, the token shape and lifetime, TLS setup on the badge (which root CA, how it's loaded), and the measured fetch time and memory.
