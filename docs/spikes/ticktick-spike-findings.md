# Spike T0 findings: getting my to-dos out of TickTick

*Started 2026-12-13 by Claude (T0 agent). Status: **Josh chose option A (2026-12-13). The badge's read-only token is made and checked. Phase 4 passed on the badge. Spike done.** Plan: [`ticktick-spike-plan.md`](ticktick-spike-plan.md). Brief: [`../phases/T0-ticktick-spike.md`](../phases/T0-ticktick-spike.md).*

## Progress

| Phase | Status |
|---|---|
| 0 · Desk research | **Done, 2026-12-13** (this section) |
| 1 · Register the app | **Done, 2026-12-13 09:43 UTC.** Josh registered `Badge Calendar (dev)` with redirect `http://<mac-lan-ip>:8765/cb` (accepted, no error), sent the keys through the phone form, made a personal API token, and said yes to one Inbox test task |
| 2 · OAuth from the Mac | **Done, 09:47 UTC.** Josh tapped Allow on his phone |
| 3 · Data experiments | **Done, 09:48 to 10:00 UTC.** The list was created, compared and deleted; the rest of the account is unchanged |
| 4 · The badge (TLS) | **Done, 10:10 to 10:12 UTC**, with the badge's own read-only token. A verified fetch works and a wrong root is refused |
| 5 · Write-up and recommendation | **Done.** Josh chose **A** and "subtasks indented under the parent" (plan D-45, D-46, §11 rows 21 and 22, C-3) |

## Phase 0: what the docs say

**Source:** TickTick Open API docs, read **2026-12-13**. The site <https://developer.ticktick.com/docs#/openapi> is a docsify page that loads <https://developer.ticktick.com/docs/openapi.md> (HTTP `Last-Modified: Fri, 13 Nov 2026 01:38:14 GMT`). I read that file end to end. The developer console's form rules come from its own page script (`/static/js/main.e5fbab7a.chunk.js`, same date). A few facts were checked without signing in (marked *observed*). Community clients (Context7: `/dev-mirzabicer/ticktick-sdk`, `/jacepark12/ticktick-mcp`) were read only for hints, never as evidence.

### New since the plan was written (2026-12-12)

1. **Personal API token.** The docs now say: *"Quick option: create a personal API token. For personal use or testing, you can create a token directly in TickTick instead of completing the OAuth flow: … Click your avatar in the top-left corner, then select **Settings** > **Account** > **API Token**. Create and copy the token, then send it with each Open API request: `Authorization: Bearer YOUR_API_TOKEN`. Keep this token private. It provides access to your TickTick account; revoke and replace it immediately if it is exposed."* This could be a simpler option than A, B or C: no developer app and no OAuth, Josh pastes one token into the setup page. Not stated: its lifetime, and whether it can be limited to reading.
2. **`POST /open/v1/task/search`**, the only call that filters on the **due** date: *"Searches tasks by keywords and optional project, tag, status, and due-date filters."* Fields `status`, `dueFrom` (*"Include tasks due on or after this time"*), `dueTo` (*"Include tasks due on or before this time"*). Catch: *"A supplied `keywords` value must not be blank; a blank value returns an empty array."* Whether `keywords` can be left out is not said.
3. **`POST /oauth/revoke`**: *"Revokes an access token, invalidating it immediately for all subsequent requests."*
4. **`POST /open/v1/preference`** returns the user's `timeZone` (*"the user's IANA time zone"*).
5. **`GET /open/v1/project`** now pages: `offset`, `limit` (*"omitted or negative values default to `200`"*).
6. Tasks have **`parentId`** (*"Parent task identifier"*): real subtasks, separate from checklist `items`. D-25 covers checklist items; how child tasks should show is open (test task 15).

### Q-1 to Q-11

| ID | What the docs say (quoted, 2026-12-13) | Answered? | Still needs an experiment |
|---|---|---|---|
| **Q-1** Token lifetime, refresh token | Token step: *"grant type, now only authorization_code"*. The response is shown only as `{ ... "access_token": "access token value" ... }`. No `expires_in`, no `refresh_token`. Personal token: no lifetime given. | **No.** The docs say nothing about lifetime. Hints only: one community SDK says *"V1 ~180 days, Use refresh_token"*; another says a refresh token comes *"only on first exchange"*. Both contradict *"now only authorization_code"*. | The real token response (every key, `expires_in`) in phase 2; try `grant_type=refresh_token` if one is given; call again at the end of the spike. Personal token: what its page says. |
| **Q-2** Which `redirect_uri` values work | *"redirect_uri: User-configured redirect url"*, nothing more. **Console (its page script):** one field, *"OAuth redirect URL"*, saved as a one-item list, so **one redirect URL per app** through the website. The field's check is the standard "url" rule: it accepts `http://`, `localhost`, private IPs like `192.168.x.x` and `.local` names (I tested all five candidates against the same rule); max 254 characters. *Observed:* an unsigned-in authorize request goes straight to `/signin`, even with a made-up client ID, so redirect checks can't be probed without Josh's session. | **Partly.** The form takes one URL, and it doesn't reject LAN `http://` URLs. Whether TickTick's server saves and redirects to them is unknown. | Phase 1: Josh saves the Mac's LAN URL `http://<mac-lan-ip>:8765/cb` (the same kind of URL option B needs) and reports any error. Phase 2: the real redirect, plus one try with a URL that isn't registered (to see if matching is strict). |
| **Q-3** Which call gives "open, due ≤ end of month" | `/project/{id}/data`: `tasks` = *"Undone tasks under project"*. `/task/filter`: *"Filters tasks where the task's startDate ≥ startDate"* / *"startDate ≤ endDate"*, `status` *"[0] for Open"*, *"at most 200 tasks"*. `/task/undone`: *"within a date range of up to 14 days. `startDate` and `endDate` are required; an invalid range returns an empty array."* `/task/search`: `status`, `dueTo`. | **No single documented call.** `search` (`status [0]`, `dueTo` = end of month, no `dueFrom`) matches the rule exactly *if* it works without keywords. `project/data` gets everything open but costs one call per list. `filter` uses the start date and caps at 200. `undone` can't reach overdue tasks older than 14 days without many calls. | Phase 3: all six variants on the same test list (`compare_endpoints.py`). |
| **Q-4** Is the Inbox `inbox` everywhere? | `/task/undone`: *"use `inbox` for the inbox project"*. `completeTasks`: *"Defaults to the current user's inbox when omitted or empty."* Nothing for `/project/{id}/data` or `/task/filter`. | **Partly** (only `undone` says so). | Phase 3: `/project/inbox/data`, `undone` with `["inbox"]`, and whether Inbox tasks come back from `filter`/`search` with no `projectIds`. |
| **Q-5** Sizes and calls per wake | Only the caps: *"at most 200 tasks"* (filter, completed); project list `limit` defaults to 200. | **No.** | Phase 3: bytes and calls per method, test list and whole account. |
| **Q-6** All-day vs timed, zones | Dates are *"`yyyy-MM-dd'T'HH:mm:ssZ`"*, e.g. `"2019-11-13T03:00:00+0000"`; newer examples add milliseconds (`"2026-03-05T00:00:00.000+0000"`). Task `timeZone`: *"Task timezone"*. Create: *"The time zone in which the time is specified"*. `isAllDay`: *"All day"*. | **Partly.** The format is clear; how an all-day date is stored (which instant) is not. The parser accepts both forms. | Phase 3: tasks in Josh's zone and a far zone (tasks 10, 14). |
| **Q-7** Recurring, subtasks, checklist items | `repeatFlag` (RRULE), `repeatFrom`: *"`2`: default calendar recurrence … skips expired occurrences and advances to the next applicable occurrence … When omitted or empty, the server usually uses `2`."* Checklist item `status`: *"Normal: `0`, Completed: `1`"*. Task `status`: *"Abandoned: `-1`, Normal: `0`, Completed: `2`"*. `parentId` for child tasks. | **Mostly.** Open vs done items differ by `status` (0/1). The API returns one task with its current date, not expanded occurrences. | Phase 3: tasks 8, 9 and 15 show what comes back. |
| **Q-8** Does `/task/filter` filter on the start date? | *"Filters tasks where the task's startDate ≥ startDate"*, *"… startDate ≤ endDate"*. | **Yes, by the docs.** | Phase 3, task 11 (starts last month, due this month) confirms it. |
| **Q-9** Rate limits, error shapes | Every call lists `401 Unauthorized`, `403 Forbidden`, `404 Not Found` as *"No Content"*. No rate limits are mentioned. *Observed without a token:* `GET /open/v1/project` gives 401 JSON `{"error":"unauthorized","error_description":"Full authentication is required to access this resource",...}` with `WWW-Authenticate: Bearer realm="oauth"`. The token endpoint with a bad client gives 401 as an HTML Tomcat page. No rate-limit headers seen. | **Partly.** The 401 shape is known. | Phase 3: `compare_endpoints.py errors` (bad token, unknown list, unknown task, a 31-day `undone` range, a short burst of reads). |
| **Q-10** Verified TLS from the badge | Not in the docs. *Observed from the Mac with openssl:* `api.ticktick.com` and `ticktick.com` serve `*.ticktick.com` ← Sectigo DV R36 ← Sectigo Root R46 (cross-signed) ← **USERTrust RSA Certification Authority**. TLS 1.2, ECDHE-RSA-AES128-GCM-SHA256, **4096-bit RSA** server key. | **Not from docs.** Candidate pins: USERTrust RSA (to 2038) and Sectigo R46 (to 2046), both in macOS's system roots, copied by `badge_tls.py extract-ca` with SHA-256 checks. | Phase 4 on the board: verified fetch, wrong-root rejection, time and internal RAM. A 4096-bit key makes the handshake slower on the ESP32-S3. |
| **Q-11** ticktick.com vs dida365.com | Authorize `https://ticktick.com/oauth/authorize`, token `https://ticktick.com/oauth/token`, API `Host: api.ticktick.com`, revoke on `api.ticktick.com`. | **Yes** (D-24: ticktick.com). | None. |

### What the docs change for the options (preliminary, not the recommendation)

* **A (laptop helper)** and **C (web service)** work whatever Q-2 says. Their weak spot is Q-1: how often re-auth is needed.
* **B (badge does OAuth)** depends on Q-2: TickTick has to accept a LAN `http://` redirect, and the badge has to keep the client secret.
* **The personal API token** could make A almost free: no app, no OAuth, Josh pastes one token on the setup page. The cost is that it probably can't be limited to `tasks:read` (*"It provides access to your TickTick account"*). The spike checks its lifetime and access if Josh makes one (it's optional in phase 1).

## Phase 2: OAuth (2026-12-13)

| Q | Answer | Evidence |
|---|---|---|
| **Q-1** | The access token lasts **180 days** (`expires_in: 15551999`). There is **no refresh token**. The token response has exactly `access_token`, `token_type` (`bearer`), `expires_in` and `scope` (`"tasks:read tasks:write"`, as asked). The access token is an opaque 36-character UUID. The personal API token is `tp_` + 32 hex characters, and Josh's token page said nothing about expiry. | `tools/ticktick_spike/findings/token-response.json` (masked), 09:47:48 UTC |
| **Q-2** | **A home-network `http://` redirect works.** The console saved `http://<mac-lan-ip>:8765/cb` without complaint. After Allow, TickTick sent Josh's phone to it with `code`, `state` and also `iss` (RFC 9207 issuer). **Not tested:** whether TickTick insists on an exact match with the registered URL (it would cost Josh one more tap; it only matters for option B). | `findings/redirect-results.jsonl` |

## Phase 3: data (2026-12-13, run at 09:48 and 09:58 UTC)

The test list `Calendar spike` held 16 tasks made through the API (the plan's 1 to 13, plus 14: timed, in a far zone; 15: a child task of 9; 16: starts this month, due next month). Task 13 was in Josh's Inbox, with his OK. The user's zone (from `/open/v1/preference`) is **America/Matamoros** in these records (P1 replaced the real one with a zone that has the same rules). "Right" = after plan §4.3's client rule, the method shows every task it should and none it shouldn't.

| Method | Calls | Bytes (whole account) | Time from the Mac | Test tasks right | Misses |
|---|---|---|---|---|---|
| `project-data`: `/project` + `/project/{id}/data` per list + `inbox` | 6 | 26 088 | 3.9 s | **16/16** | none |
| `filter {status:[0], endDate: Dec 31}` | 1 | 12 033 | 0.65 s | 15/16 | 7: undated tasks never come back |
| **`filter {status:[0]}`** (no dates) | **1** | **24 979** | **0.8 s** | **16/16** | none; returns exactly the same open tasks as `project-data` (49, 0 different) |
| `undone`, three 14-day windows + one overdue window | 4 | 10 992 | 2.6 s | 14/16 | 3 (overdue more than 14 days), 7 (undated) |
| `search {status:[0], dueTo}` without keywords | 1 | 2 | 0.65 s | 3/16 (only the "must not show" ones) | everything: returns `[]` |

Full tables: `tools/ticktick_spike/findings/compare.md` (OAuth token) and `compare-personal-token.md` (the same results with the personal token). Fixtures: `firmware/badge/tests/fixtures/ticktick/` (one per method, the spike's own tasks only, plus `expected.json` in C-1 shape, which validates with `contracts.validate_tasks`).

| Q | Answer | Evidence |
|---|---|---|
| **Q-3** | **`POST /open/v1/task/filter` with `{"status":[0]}` and no dates**, filtered on the badge. One call returns every open task (dated and undated, Inbox included, completed excluded). With a date range it drops undated tasks. `undone` can't reach old overdue tasks, and its 14-day limit is real: a 31-day range returns `[]`, not an error. `search` needs keywords, and it seems to index new tasks late: `"S0"` and `"overdue"` found none of the test tasks a few minutes after they were made. | `compare.md`, `probes.json` |
| **Q-4** | **Yes.** `GET /project/inbox/data` works, `undone` with `["inbox"]` works, and `filter` with no `projectIds` includes Inbox tasks. In responses, Inbox tasks carry `projectId: "inbox<account number>"` (the scrubber replaces it with `inbox`). The Inbox is not in `GET /project`. | same |
| **Q-5** | Josh's account: 34 open real tasks plus the test tasks. That's **~25 KB in one call**, about 500 bytes per task. 4 lists. Per wake: 2 calls (`GET /project` for list names, 353 bytes, and the filter). Josh has 11 dated and 23 undated open tasks, so ANYTIME matters (D-26). | same |
| **Q-6** | **All-day = midnight in the task's own zone**, sent back as UTC with milliseconds (`2026-12-13T06:00:00.000+0000` for Matamoros; Tokyo's Dec 14 is `2026-12-13T15:00:00.000+0000`). Using the task's zone gives the right date. Using Matamoros for the Tokyo task would give Dec 13: **plan §4.3's rule is confirmed.** All 9 of Josh's real all-day tasks sit at 00:00 in their own zone. **His tasks are in two zones (16 and 18 tasks).** His TickTick profile's zone isn't his phone's; the badge's zone comes from his phone (D-44). Timed tasks are instants, so they convert to the badge's zone. New field `isFloating` is false on every task. | dates table in `compare.md`; `probes.json` |
| **Q-7** | Checklist `items` carry `status` 0 (open) / 1 (done), in order (D-25 works as planned). Recurring tasks come back as one task with `repeatFlag` and the next date; `repeatFrom` isn't echoed. **Child tasks (`parentId`) come back as separate tasks**; the parent lists them in `childIds`. **Josh uses child tasks heavily: 13 of his 34 open tasks are children (12 undated, 5 nested deeper than one level), and none of his tasks use checklist items.** How to show them is a question for Josh (below). | `probes.json` |
| **Q-8** | **No: `/task/filter` filters on the due date, not the start date as the docs say.** Task 11 (start Nov 25, due Dec 15) is returned for the range Dec 1 to Dec 31; task 16 (start Dec 20, due Jan 3) is not returned for `endDate` Dec 31. `undone` also uses the due date. | `probes.json` |
| **Q-9** | No rate-limit headers on any response, and 20 quick reads all returned 200. **A bad token → 401 JSON whose `error_description` repeats the token** (`"Invalid access token: <token>"`), so **T1 must never log a 401 body.** Unknown task → 404 `{"errorCode":"resource_not_found",...}`. Bad filter input → 400 `{"errorCode":"invalid_request",...}`. **Unknown list → 200 with `{}`** (no error). A >14-day `undone` range → 200 `[]`. | `findings/errors.json` |
| **Q-10** | **Yes.** The badge verifies `api.ticktick.com` with either pinned root, and a **wrong root is refused** (`ValueError: The certificate is not correctly signed by the trusted CA`, 0.8 s). A verified call costs ~1.6 s; the real filter call costs 2.4 s for 17.7 KB. Internal RAM never went below **114.8 KB**. Details below. | `findings/board-tls.json` |
| **Q-11** | ticktick.com works as documented (authorize and token on `ticktick.com`, API on `api.ticktick.com`). | phases 2 and 3 |

**Personal API token:** it reads exactly the same data as the OAuth token, and it **can write**: a test update to a spike task returned 200. So it has full access to the account.

**Cleanup:** the `Calendar spike` list (with its tasks) and the Inbox test task were deleted through the API (HTTP 200). A fingerprint of every other list and task (ids, etags, status, modified time) taken before and after is identical. **One trace remains:** the deleted Inbox task, `S13 in Inbox`, is still readable by its id, so it's probably in TickTick's Trash. Josh can empty the Trash, or leave it.

## Phase 4: the badge (2026-12-13, 10:10 to 10:12 UTC)

Run with `badge_tls.py board` under the board lock, on the calendar branch's firmware (MicroPython 1.24.1, lv_micropython `44aa2b1`), with the **badge's own `tasks:read` token**. The script joined the saved Wi-Fi (`cal.wifi.join()`, 3.2 s), set the clock with plain `ntptime` (0.1 s), then made each call on a fresh socket: `ssl.SSLContext(PROTOCOL_TLS_CLIENT)`, `verify_mode = CERT_REQUIRED`, `load_verify_locations(cadata=<root DER>)`, `wrap_socket(sock, server_hostname="api.ticktick.com")`, then a plain HTTP/1.0 request.

| Call | Root | TLS handshake | First byte | Total | Bytes | Result |
|---|---|---|---|---|---|---|
| GET `/open/v1/project` | none (no checks) | 1.02 s | 1.39 s | 1.39 s | 353 | 200, 3 lists |
| GET `/open/v1/project` | **USERTrust RSA** | 1.22 s | 1.58 s | 1.58 s | 353 | 200 |
| GET `/open/v1/project` | Sectigo R46 | 1.33 s | 1.69 s | 1.69 s | 353 | 200 |
| GET `/open/v1/project` | **ISRG X1 (wrong)** | — | — | 0.81 s | — | **refused**: `The certificate is not correctly signed by the trusted CA` |
| **POST `/open/v1/task/filter {"status":[0]}`** | USERTrust RSA | 1.24 s | 1.98 s | **2.39 s** | **17 675** | 200, 34 tasks |
| GET `/open/v1/project` (again) | USERTrust RSA | 1.23 s | 1.62 s | 1.62 s | 353 | 200 |

| Memory | Value |
|---|---|
| Internal RAM free (`esp32.idf_heap_info(HEAP_DATA)`, regions < 1 MB): at start / with Wi-Fi up | 275.8 KB / ~148.5 KB |
| Internal RAM right after a verified handshake | ~126 KB |
| **Internal RAM lowest ever** (the regions' `min_free`) | **114 839 B** (verification costs ~6 KB more than no checks: 120 487 B) |
| Heap (`gc.mem_free()`, PSRAM) for the filter call: before / after reading / after `json.loads` | 8 215 936 / 8 153 152 / 8 153 904 B: ~62 KB at the peak for a 17.7 KB response |

**TickTick's part of a wake:** about **4.0 s** (two verified calls) after Wi-Fi (3.2 s) and NTP. Checking the certificate adds ~0.2 s per handshake. The badge's log and the run's output don't contain the token. The temporary files (`/data/tt_*`) were removed; the only change to `/data` is the log's normal boot lines. The badge was reset into its own cycle (stay-awake still on) and the lock released.

**Root to pin:** **USERTrust RSA Certification Authority** (DER, 1 506 bytes, valid to 2038; SHA-256 `E793C9B0…CBD2`), loaded with `load_verify_locations(cadata=…)`. TickTick's server currently sends Sectigo R46 cross-signed by USERTrust. **Sectigo R46** (1 422 bytes, to 2046) also verifies today: keep it as the fallback T1 retries with if USERTrust is ever refused. Both files are in `tools/ticktick_spike/certs/`.

## Phase 5: scoring and recommendation

Option D is new: the **personal API token**, typed into the setup page. It's the same as A, minus the app and OAuth.

| | A · Mac helper, OAuth `tasks:read` | B · Badge does OAuth | C · Small web service | D · Personal API token |
|---|---|---|---|---|
| Secrets on the badge | Read-only token | Read-only token **+ client secret** | Device key only | **Full-access token** (read and write) |
| Re-auth (Q-1) | Every **180 days**: run `oauth_local.py authorize`, tap Allow on the phone, token goes to the badge (USB or setup page) | Every 180 days: scan a QR on the badge, tap Allow | Every 180 days on a web page (no refresh token there either) | **None stated.** A new token if it's ever revoked |
| What could block it (Q-2) | Nothing | A home-network redirect works ✓, but the console takes **one** URL, so the badge needs a fixed address (`calendar.local` or a DHCP reservation; untested). The phone can't use the badge's own AP (no internet there) | Nothing | Nothing |
| T1's build | Small: a token field on the setup page + this spike's Mac script | Largest on the badge: a portal route, code exchange, TLS to `ticktick.com` too, QR | Largest overall: a service, hosting, its own auth | Smallest: a token field on the setup page |
| Battery and wake (Q-5, Q-10) | 2 verified calls, ~4 s on the badge, 18 KB | Same, plus the code exchange on re-auth | One call to our service: ~1.6 s, but TLS costs the same | Same as A |
| Plan §8 "scope `tasks:read` only" | ✓ | ✓ | ✓ | ✗ |
| Josh's time now | One more Allow tap (for a `tasks:read` token) | Same, after T1 builds it | Hosting decisions | None (but a fresh token for the badge would be cleaner) |

**Recommendation: A, with a `tasks:read` OAuth token.** The data path is the same for every option. A keeps the plan's read-only rule and needs no server. Re-auth twice a year with one tap is small. B adds a secret on the badge and a fixed-address problem to save that one step. C costs a service for no gain in lifetime. D is the easiest, but it puts a full-access token in plain text on a device anyone can read over USB. **If Josh would rather never re-auth and accepts that, D is the runner-up**, and T1's code is the same apart from where the token comes from.

### Call sequence for T1 (any of A, B, D)

1. `GET https://api.ticktick.com/open/v1/project` with `Authorization: Bearer <token>` → list names (`id` → `name`). Inbox tasks (`projectId` starting `inbox`) are listed as `Inbox`.
2. `POST https://api.ticktick.com/open/v1/task/filter`, `Content-Type: application/json`, body `{"status":[0]}` → every open task.
3. If step 2 returns **200 tasks** (the documented cap), fall back to `GET /open/v1/project/{id}/data` for each open `TASK` list plus `inbox`. Treat a response without a `tasks` key as an error: an unknown list returns 200 `{}`.
4. On the badge (plan §4.3): keep `status == 0` and `kind != "NOTE"`. Due = `dueDate`, falling back to `startDate`. Parse with or without `.000`. All-day → the date in the **task's** `timeZone`; timed → the badge's zone. Show if due ≤ the last day of this month; undated → ANYTIME. Checklist items: only `status == 0`. Child tasks: see Josh's answer below.
5. Errors: 401 → `AuthError` (**never log the body: it contains the token**); 403 (scope) → `AuthError`; 400 / 404 / 5xx / timeouts → `FetchError` with a short retry. No rate limits were seen.
6. Subtasks (D-46): the open subtasks of a shown parent go into the parent's `items` after its open checklist items, one level deep. A subtask whose parent isn't shown is an ordinary task (`compare_endpoints.expected_c1()` is a reference implementation).

### Token shape for C-3 (final, D-45)

`"ticktick": {"access_token": "<opaque token>", "scope": "tasks:read", "obtained_at": <UTC epoch>, "expires_at": <UTC epoch>}`. `{}` means not connected. `contracts.ticktick_errors()` checks the types, leniently (other fields are kept, so W1's tests still pass), and `contracts.ticktick_connected()` says whether a token is there. The badge shows the Connect-TickTick screen on 401/403, or when `expires_at` is less than 7 days away.

### Josh's answers (2026-12-13)

1. **Option:** *"A: read-only, renew yearly-ish (Recommended)"*. Recorded as plan D-45 and §11 row 21. The token actually lasts 180 days, so "yearly-ish" means about two Allow taps a year.
2. **Subtasks:** *"Indented under parent (Recommended)"*. Recorded as plan D-46 and §11 row 22. `expected.json` now puts S15 under S09 (`items: ["open item", "S15 child task of 9"]`). Rebuild it with `compare_endpoints.py expected`.
3. **Cleanup:** he did **not** ask to revoke anything. **All three tokens are still live** and stored only in `ticktick_spike.env` in the main checkout (mode 600, git-ignored): the dev app's read-write spike token (`TICKTICK_ACCESS_TOKEN`), the personal API token (`TICKTICK_PERSONAL_TOKEN`), and the badge's read-only token (`TICKTICK_BADGE_ACCESS_TOKEN`). He'll empty TickTick's Trash (`S13 in Inbox`) himself in the app. To revoke one later, use `oauth_local.py revoke [--personal]`, or TickTick's settings.

### The badge's read-only token (option A), 2026-12-13 10:05 UTC

* Made with `oauth_local.py authorize --scope tasks:read --badge` (Josh tapped Allow on his phone). TickTick answered `scope: "tasks:read"`, `expires_in: 15551999` (180 days), no refresh token. It's saved apart from the spike's token, as `TICKTICK_BADGE_ACCESS_TOKEN`, `TICKTICK_BADGE_TOKEN_SAVED_AT` and `TICKTICK_BADGE_EXPIRES_AT`.
* **It really is read-only:** it reads (`filter` → 200, 34 tasks). Creating a task in a temporary `Calendar spike` list, creating a list, and deleting a list all return **403** `{"errorCode":"forbidden","errorMessage":"Access denied."}`. The temporary list was deleted with the spike token afterwards (`findings/badge-token-readonly.json`).
* A second authorisation of the same app **doesn't revoke the first token**: the spike token and the personal token both still work.
* **Where it goes on the badge (for T1):** `/data/secrets.json` → `"ticktick": {"access_token": …, "scope": "tasks:read", "obtained_at": …, "expires_at": …}` (C-3, `contracts.ticktick_errors()` / `ticktick_connected()`). T1 adds a way to get it there: a paste field on the setup page (`/ticktick`) and/or a Mac helper that writes it over USB with `tools/badge.py put`. The client secret stays on the Mac.
