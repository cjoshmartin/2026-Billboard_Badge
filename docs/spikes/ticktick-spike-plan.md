# Spike T0: getting my to-dos out of TickTick

*Written 2026-12-12 by Claude. Status: **Draft.** Brief for the agent: [`../phases/T0-ticktick-spike.md`](../phases/T0-ticktick-spike.md).*

## 1. Goal

Answer, with measurements on Josh's real account, the questions that decide **how** the calendar gets Josh's TickTick tasks:

1. Where the sign-in and token live: option **A** (laptop helper), **B** (the badge does OAuth) or **C** (a small web service) from [`../calendar-plan.md`](../calendar-plan.md) §4.2. This is decision D-2, which Josh left to the spike.
2. Which API calls return exactly "every open task due this month, plus everything overdue" (D-3, D-4).
3. Whether the badge itself can make those calls: TLS with a verified certificate, memory and time.

The spike's outputs are a findings doc, a recommendation that Josh approves, and **recorded JSON fixtures** that T1 and R1 can test against.

## 2. Ground rules

* **Josh's lists are read-only.** The spike's own dev app asks for `tasks:read tasks:write` so it can **create, change and finally delete its own `Calendar spike` list** (pre-approved, D-39). It never touches any other list. The badge's real client asks for `tasks:read` only.
* **Secrets stay out of git.** The client ID, client secret and tokens go in `tools/ticktick_spike/.env` (git-ignored) or the shell environment. Nothing is printed in full: tokens are shown as the first 4 characters + `…`.
* **Fixtures are scrubbed.** Before a recording is committed, task titles from Josh's real lists are replaced with placeholders, and only tasks from the `Calendar spike` list are kept as they are.
* **Josh clicks the consoles.** The agent writes exact steps and waits.
* **The board is shared.** Use the lock from the phases README for the board step.
* Every finding notes the **date** and the **source**: a doc URL, or the request and response.

## 3. Sources

* TickTick Open API docs: <https://developer.ticktick.com/> (through Context7, `/websites/developer_ticktick`)
* TickTick developer console: <https://developer.ticktick.com/manage>
* MicroPython `ssl` and `requests` on ESP32: the badge's own build (MicroPython 1.24.1, lv_micropython `44aa2b1`)
* Community clients, read only for behaviour (token lifetime, quirks), never copied: `/dev-mirzabicer/ticktick-sdk`, `/jacepark12/ticktick-mcp` (Context7)

## 4. Questions → method

| ID | Question | How it's answered | Feeds |
|---|---|---|---|
| Q-1 | How long does an access token last? Is there a `refresh_token`? | The full token response (`expires_in`, every key) from phase 2; a call with the token on day 0 and again at the end of the spike | A vs C, R-2 |
| Q-2 | Which `redirect_uri` values does TickTick accept? | Register and try: `http://localhost:8765/cb`, `http://127.0.0.1:8765/cb`, `http://192.168.1.57/cb` (a LAN IP), `http://calendar.local/cb`, `https://<a domain Josh owns>/cb` | B, R-3 |
| Q-3 | Which call(s) return exactly "open, due ≤ end of month"? | Run all three on the same test data: `/project` + `/project/{id}/data` (with `inbox`), `/task/filter` (status [0], date range), `/task/undone` (3 calls of ≤ 14 days, plus one for overdue). Diff each against the expected list. | T1, R-4 |
| Q-4 | Is the inbox reachable as `inbox` in every call? | Same runs | T1 |
| Q-5 | How big are the responses, and how many calls per wake? | Byte counts and call counts per method, for the test list and for Josh's whole account | T1, badge memory |
| Q-6 | How are all-day and timed dates stored, and in which zone? | Test tasks made in Josh's zone and in another zone (TickTick lets a task have its own zone); compare `dueDate`, `startDate`, `timeZone`, `isAllDay` | T1 date conversion, R-5 |
| Q-7 | What do recurring tasks, subtasks and checklist items look like? Are open/done items told apart? | Test tasks | T1, D-25 |
| Q-8 | Does `/task/filter` filter on `startDate` or `dueDate`, as the docs hint? | A test task whose start date and due date are in different months | T1 |
| Q-9 | Rate limits and error shapes (401, 403, 429)? | A revoked token, a wrong project ID, response headers | T1 retries |
| Q-10 | Can the badge call `api.ticktick.com` with a **verified** certificate, and what does it cost in time and internal RAM? | The board step (phase 4) | R-7, all options |
| Q-11 | ticktick.com vs dida365.com hosts | ticktick.com (D-24) | Config |

## 5. Phases

### Phase 0: desk research (no code, no console)
Read the docs end to end. Fill in everything the docs answer for Q-1 to Q-11, each with the doc's words and the date read. List what only experiments can answer. **Checkpoint:** a short note to Josh with what's already known.

### Phase 1: register the app (Josh clicks, the agent waits)
Steps the agent gives Josh:
1. Sign in at <https://developer.ticktick.com/manage> with the TickTick account the calendar should read.
2. **New App** → name `Badge Calendar (dev)`.
3. Add every redirect URI from Q-2 that the form accepts, one per line, and note any it rejects (with the error text).
4. Copy the **Client ID** and **Client Secret** into `tools/ticktick_spike/.env` yourself (the agent gives the exact two lines). Don't paste them into the chat.

### Phase 2: OAuth from the Mac (option A's path)
`tools/ticktick_spike/oauth_local.py`: starts a one-shot HTTP listener on `localhost:8765`, opens the authorize URL in the browser, swaps the code for a token, and saves the **whole** token response (keys and `expires_in`, token masked) to `findings/token-response.json`. Then calls `GET /open/v1/project` to prove the token works. Josh clicks **Allow** once.
Then tries each Q-2 redirect URI in the authorize step and records what TickTick does with each.

### Phase 3: data experiments (the agent makes the test tasks)
`tools/ticktick_spike/make_test_list.py` creates a list called **`Calendar spike`** through the API (`POST /open/v1/project`, `POST /open/v1/task`; task 12 is completed through the API) with these tasks, dated relative to the day it runs:

| # | Task | Due | Notes |
|---|---|---|---|
| 1 | all-day today | today | |
| 2 | timed today | today 3:30 PM | |
| 3 | overdue last month | a date in November | priority High |
| 4 | overdue this month | 3 days ago | |
| 5 | later this month | the 28th | priority Medium |
| 6 | next month | the 5th of next month | must **not** show |
| 7 | no date | none | shows under ANYTIME (D-26) |
| 8 | weekly recurring | every Monday | |
| 9 | with subtasks | tomorrow | 2 checklist items, 1 of them ticked: only the open one shows (D-25) |
| 10 | other zone | tomorrow 9:00 AM | task time zone Asia/Tokyo |
| 11 | start ≠ due | start last month, due this month | Q-8 |
| 12 | completed | today, then checked off | must not show |
| 13 | in Inbox | tomorrow | Q-4 |

`tools/ticktick_spike/compare_endpoints.py` runs the three methods from Q-3, writes each raw response to `findings/raw/` (git-ignored) and a scrubbed copy to `firmware/badge/tests/fixtures/ticktick/`, and prints a table: method × task → shown / missing / wrongly shown, plus bytes and calls.

### Phase 4: the badge (needs the board lock, ~15 min)
`tools/ticktick_spike/badge_tls.py`, run through `tools/badge.py`, on the P0-updated firmware:
1. Join the saved Wi-Fi (`cal/wifi.join`, W1 is merged by wave 3); set the clock by NTP (TLS needs a real date).
2. `requests.get("https://api.ticktick.com/open/v1/project")` with the token: first **without** certificate checks, then **with** the root CA pinned through `ssl` (`cadata` / `SSLContext.load_verify_locations`), and once with a **wrong** root to prove that verification actually rejects it.
3. Record: time to the first byte, total time, `gc.mem_free()` and `esp32.idf_heap_info(esp32.HEAP_DATA)` (internal RAM) before, at the minimum and after.

### Phase 5: write-up and recommendation
`docs/spikes/ticktick-spike-findings.md`:
* Q-1 to Q-11, each with the answer, the evidence and the date.
* The **scoring table** for A, B and C: secrets on the badge, re-auth effort (with Q-1's real lifetime), what's blocked (Q-2), build and hosting effort, and battery and wake time (Q-5, Q-10). End with **one recommendation and the reason**.
* The exact call sequence T1 should implement.
* Ask Josh to choose. Record his choice in `calendar-plan.md` §11 row 21, and the token shape in contract C-3.

## 6. Safety and privacy checklist
- [ ] `.env`, `findings/raw/` and `findings/token-response.json` are git-ignored before the first run
- [ ] No token, secret or real task title appears in a commit (check with `git grep` and the diff before committing)
- [ ] The badge's client requests `tasks:read` only; the spike's dev app wrote only to its own `Calendar spike` list
- [ ] The `Calendar spike` list is deleted at the end (`DELETE /open/v1/project/{id}`)
- [ ] At the end, Josh decides whether to keep the dev app's token or revoke it

## 7. Risks seen now
* **No refresh token**, so tokens may need a manual re-auth (Q-1). That makes option C or an easy re-auth screen more valuable.
* **LAN `http://` redirects are often refused** by OAuth providers, which would rule out option B (Q-2).
* **200-task caps** on `/task/filter` and `/task/completed`; a 14-day window on `/task/undone` (Q-3, Q-5).
* **Undocumented filter field**: the docs say `/task/filter` filters on startDate (Q-8).

## 8. Sequence and checkpoints

| Step | Who | Checkpoint |
|---|---|---|
| Phase 0 | Agent | Note to Josh |
| Phase 1 | **Josh** | App registered, `.env` filled |
| Phase 2 | Agent + Josh (one click) | Token works; Q-1, Q-2 answered |
| Phase 3 | Agent (creates the test list through the API) | Endpoint table |
| Phase 4 | Agent (board lock) | TLS verified, numbers recorded |
| Phase 5 | Agent → **Josh decides** | Option chosen; T1 can start |
