# TickTick spike tools (T0)

Throwaway tools for [the spike](../../docs/spikes/ticktick-spike-plan.md). Findings go in [`docs/spikes/ticktick-spike-findings.md`](../../docs/spikes/ticktick-spike-findings.md). Standard-library Python only. Run them with the project venv from the repo root: `PY=.venv/bin/python` in the main checkout, or `../../.venv/bin/python` in a worktree.

## Secrets

* **One file:** `ticktick_spike.env` at the root of the **main checkout** (next to `dev_wifi.json`), chmod 600. It's git-ignored through the root `.gitignore` and the repo's `info/exclude`. Set `TICKTICK_SPIKE_ENV=/path` to use another file.
* It holds `TICKTICK_CLIENT_ID`, `TICKTICK_CLIENT_SECRET`, `TICKTICK_REDIRECT_URI`, the spike's read-write `TICKTICK_ACCESS_TOKEN` (+ `_TOKEN_SAVED_AT`), the optional `TICKTICK_PERSONAL_TOKEN`, and the **badge's read-only token** `TICKTICK_BADGE_ACCESS_TOKEN` (+ `_TOKEN_SAVED_AT`, `_EXPIRES_AT`). As of 2026-12-13 all three tokens are live (Josh chose to keep them).
* The tools never print a secret. Tokens show as their first 4 characters and `…`.
* Git-ignored in this folder: `findings/raw/` (raw responses, the test list record, Josh's phase 1 answers) and `findings/token-response.json` (masked anyway).
* **Write fence:** `common.api()` refuses every write except to the spike's own `Calendar spike` list (D-39). The one exception is the optional Inbox test task, and only if Josh ticked yes.

## Files

| File | Phase | What |
|---|---|---|
| `common.py` | all | env file, masking, HTTP, write fence |
| `ttdates.py` | 3 | TickTick date strings, plan §4.3's "what shows" rule |
| `oauth_local.py` | 1, 2 | `creds` (phone form or `--terminal`), `authorize [--scope tasks:read --badge]`, `check [--personal/--badge]`, `refresh`, `revoke`, `status` |
| `make_test_list.py` | 3 | create / `--delete` the `Calendar spike` list with test tasks 1 to 15 |
| `compare_endpoints.py` | 3 | the six methods; table → `findings/compare.md`; fixtures → `firmware/badge/tests/fixtures/ticktick/`; `errors` for Q-9; `expected` rebuilds `expected.json` from the fixtures (D-46) |
| `scrub.py` | 3 | anonymises anything outside the spike list before it's a fixture; refuses to write if original text remains |
| `badge_tls.py` | 4 | `extract-ca` (`certs/`); `board` puts the CAs and the badge token on the badge, runs `board_tls_check.py`, removes them |
| `board_tls_check.py` | 4 | runs **on the badge**: Wi-Fi, NTP, then GET/POST over TLS with no check, each root, and the wrong root; prints timings and heap |
| `certs/` | 4 | public root CA certificates (DER): USERTrust RSA, Sectigo R46, and ISRG X1 as the "wrong" root |

## Phase 1: Josh registers the app (about 10 minutes, phone is fine)

The console takes **one** redirect URL per app. We use the Mac's address on the home Wi-Fi, so you can do phase 2 from your phone too. It's also the kind of address option B would need, so this tests it.

1. On your phone, open **developer.ticktick.com/manage** and sign in with the TickTick account the calendar should read.
2. Tap **New App** (top right). Name: `Badge Calendar (dev)`. Leave the rest empty. Tap **Add**.
3. On the new app's row, tap **Edit**.
4. In **OAuth redirect URL**, type exactly:
   `http://192.168.254.109:8765/cb`
   Tap **Save** (the button says *Back* until you type something).
   *If it shows an error:* copy the error text, then enter `http://localhost:8765/cb` instead and tap **Save**.
5. Leave that page open. It shows the **Client ID** and **Client Secret**, each with a **Copy** button.
6. *Optional, 1 minute:* in the TickTick web app (ticktick.com/webapp), tap your avatar → **Settings** → **Account** → **API Token**, create a token and copy it. Note anything the page says about expiry or access. This lets the spike test a simpler sign-in with no app at all.
7. On your phone, **on the home Wi-Fi**, open the link Claude sends you (it starts with `http://192.168.254.109:8765/k/`). Paste the Client ID and Client Secret, pick the redirect URL you saved, and add any error text from step 4. Paste the optional token from step 6 if you made one. Tap **Save**. The page says *Saved*.

Please don't paste the secret or a token into the chat.

**At the Mac instead of the phone:** `.venv/bin/python .worktrees/t0/tools/ticktick_spike/oauth_local.py creds --terminal` (the secret is typed hidden). Or open `ticktick_spike.env` in the main checkout and fill in the empty lines.

**Agent:** start the form with `oauth_local.py creds` (it listens on port 8765 on every interface, accepts one Save at its random link, writes the env file with mode 600, then exits; 12 h timeout). Check the result with `oauth_local.py status`.

## Phase 2: OAuth (agent, plus one tap from Josh)

```sh
$PY tools/ticktick_spike/oauth_local.py authorize        # prints the link; Josh taps Allow on his phone (home Wi-Fi) or the Mac
$PY tools/ticktick_spike/oauth_local.py check            # GET /open/v1/project, logs the result (Q-1)
$PY tools/ticktick_spike/oauth_local.py refresh          # only if TickTick gave a refresh token
$PY tools/ticktick_spike/oauth_local.py authorize --redirect http://localhost:8765/cb --no-exchange   # Q-2: unregistered URL; strict match?
$PY tools/ticktick_spike/oauth_local.py check --personal # the optional personal token
```

## Renewing the badge's token (every 180 days, option A)

```sh
$PY tools/ticktick_spike/oauth_local.py authorize --scope tasks:read --badge   # Josh taps Allow on his phone (home Wi-Fi)
```
T1 replaces this with its own helper that also copies the token to the badge.

## Phase 4: the badge (board lock)

```sh
$PY tools/badge.py --who t0 lock --minutes 20
$PY tools/ticktick_spike/badge_tls.py board        # results -> findings/board-tls.json
$PY tools/badge.py --who t0 reset && $PY tools/badge.py --who t0 unlock
```

## Phase 3: data (agent only)

```sh
$PY tools/ticktick_spike/make_test_list.py --dry-run     # shows the 15 test tasks and their expected result
$PY tools/ticktick_spike/make_test_list.py               # creates "Calendar spike" and its tasks
$PY tools/ticktick_spike/compare_endpoints.py            # table + fixtures
$PY tools/ticktick_spike/compare_endpoints.py errors --burst 20
$PY tools/ticktick_spike/make_test_list.py --delete      # end of spike
```

The test tasks are the plan's 1 to 13, plus 14 (timed, in a far zone) and 15 (a child task of 9, through `parentId`). Task 13 goes in the **Inbox** only if Josh said yes in phase 1. Otherwise the Inbox is only read.
