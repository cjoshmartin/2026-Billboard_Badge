# T1: TickTick client

**Wave:** 3, after T0 **and** Josh's yes to a sign-in option. **Unblocks:** the case (wave 4). I1 has already built the whole wake cycle on demo tasks; T1 plugs TickTick in.
**Read first:** [`README.md`](README.md), `handoffs/P0.md`, `handoffs/T0.md`, `docs/spikes/ticktick-spike-findings.md`, `calendar-plan.md` §0 (D-2 to D-4), §4, §6 (C-1, C-3, C-7), §8, §11 row 21, §12 (OQ-4, OQ-8, OQ-9).

## Goal
`ticktick.fetch(now)` returns exactly the tasks the calendar should show, as contract C-1, using the option Josh chose in T0, with a verified TLS connection, and the calendar runs on it instead of the demo tasks.

## In scope
1. Josh's answers: next occurrence only, open checklist items as `items` (D-25); undated tasks with `due: null` for the ANYTIME group (D-26); plain-text token is fine (D-27).
2. `cal/tasks.py` (pure, host-tested): TickTick JSON → C-1 tasks: the include/exclude rules and date conversion in plan §4.3 (all-day dates in the **task's** zone, timed tasks in the badge's), sort order, the 200-task cap, write `tasks.json` atomically (write a temp file, then rename).
3. `cal/ticktick.py`: the call sequence from T0's handoff; TLS with the pinned root CA from T0; timeouts; `AuthError` on 401/403 (I1 then shows the Connect-TickTick screen), `FetchError` otherwise; small retry with backoff inside one wake.
4. The sign-in route for the chosen option:
   - **A:** `tools/ticktick_login.py` on the Mac, plus a `/ticktick` page on the badge's portal to paste the token (add the page and its route to `cal/portal/`; W1 is merged by now).
   - **B:** the `/ticktick` authorize + callback routes on the badge.
   - **C:** only the badge side (device key, the service's JSON); the service itself is a separate project Josh scopes.
5. Update `screen-05-connect-ticktick-draft.png` in `docs/design/tools/make_mockups.py` to match the chosen route (and drop "DRAFT").
6. **At the end, as the last firmware phase: set `/data/dev.json` to `{"stay_awake": false}`** (no test schedule, no demo clock), so the badge sleeps on its real schedule (moved here from I1 by the coordinator, 2026-12-13; see `docs/handoffs/I1.md`). I1's hook for the source and `AuthError` is in that handoff (`main.source()`, `fetch_tasks()`, `need_auth()` with `connect_urls()`).

## Out of scope
When fetching happens (I1 built it). Writing to TickTick.

## Acceptance checks
**Agent verifies:**
- [x] `tasks.py` tests against every T0 fixture produce T0's `expected.json` exactly (`project-data` and `filter-all` match it whole; `filter`, `undone` and `search` match it for every task they return, missing only what T0 measured they miss)
- [x] Date tests: an all-day task in Asia/Tokyo seen from New York lands on the right date; a task due 23:30 on the last day of the month is included; one due 00:30 on the 1st of next month isn't
- [x] On the board: a real fetch writes a valid `tasks.json`; time and heap minimum recorded
- [x] A revoked or garbage token raises `AuthError`; Wi-Fi up but DNS failing raises `FetchError`
- [x] TLS verification is on (a wrong root CA fails)
- [x] No token appears in logs (`tools/badge.py run` the fetch with logging on, grep the output)
- [x] `task_source` switched to `ticktick` (and the default in `cal/config.py`); the demo source stays for tests
- [x] End to end on the badge, with the spike's API access to make test changes: a task added in TickTick appears after the update button; a renamed one gets a ~~partial~~ full update (D-40: partial updates are off); a revoked token shows the Connect-TickTick screen and signing in again recovers

**Owner checklist (Josh):**
1. Sign in once through the new route.
2. Glance at the panel: is anything missing or extra compared with TickTick?

## Handoff must include
The call sequence, timing and memory per fetch, the re-auth steps for Josh, and how "needs sign-in" is told from "offline".
