# C1 Remote control through a file on GitHub

*Phase brief. Read `docs/phases/README.md` first. Decisions D-49 to D-53 (plan §0), Josh, 2026-12-14.*

## Goal

Josh changes the badge from his phone by editing **`remote/badge.json`** on `main`. The badge reads it on every wake, right after Wi-Fi and the clock, so a change lands at the **next scheduled wake** (00:05, 07:00, 12:00, 18:00) or the next SW6 press. No extra wakes (D-49): the battery stays at about 125 days.

He can set (D-50):

* **Refresh:** a value (`"refresh"`) the badge remembers; a new one forces **one full refresh** at the next wake. Every scheduled wake already fetches, so "update now" from afar means "redraw the panel", useful against ghosting.
* **Settings:** city, °F/°C, wake times, the low-battery level.
* **Firmware:** `"firmware": "<tag or sha>"`. The badge downloads and installs that version when it differs from what it runs, and rolls back by itself if it fails.

No status goes back to GitHub (D-53). Each remote change and its result goes in the badge's own log.

## Design

| Part | Where | What |
|---|---|---|
| The file | `remote/badge.json` on `main`; `remote/README.md` (phone-readable keys and examples); `remote/RELEASING.md` | `{"v": 1, "city", "units", "wake_times", "low_battery", "refresh", "firmware"}`, all but `v` optional. Public (D-52): **never secrets**; examples use a neutral city |
| Fetching | `cal/remote.py` `check()` | `GET https://raw.githubusercontent.com/cjoshmartin/E-paper-TickTick-calendar/main/remote/badge.json`, HTTP/1.0, **verified TLS** with pinned roots (`cal/certs/isrg_x1.der` first: the chain is Let's Encrypt YR2 → ISRG Root YR, cross-signed by ISRG Root X1; then DigiCert Global Root G2 and USERTrust RSA in case GitHub changes CA). 4 KB cap. Unknown keys ignored; a bad value ignored with a log line (as if absent); a missing, unreachable or non-v1 file changes nothing: the last good overrides stay (`/data/remote.json`) |
| Precedence | `remote.effective()` | **A key in the file wins; remove it and the local setting is back.** The setup page still saves locally (config.json), and that value shows again when the key goes. Overrides are applied in memory only; `config.json` never holds a remote value. A remote city is geocoded once and its coordinates kept in `/data/remote_state.json`, so the IP guess / typed city stays underneath |
| Wake times | `remote.norm_wake_times()` | 1 to 6 `HH:MM`; **00:05 is added** when none is in 00:00–00:59 (the date must change), and the result must still be ≤ 6. `main.next_wake()` passes them to S1's `clock.next_wake()` |
| Order in the wake | `main.remote_step()` | After `clock.sync()` (TLS needs the date) and before tasks and weather, so settings apply to this same wake. Never fails the wake, never touches `w.s["fetch"]` (the LED colour) or `failed_wakes`. `low_battery` is read before Wi-Fi, so it applies from the wake after |
| Firmware build | `tools/make_manifest.py`, `.github/workflows/badge-build.yml` | Every pushed tag → `builds/<tag>/manifest.json` + `bundle.bin` on the **`badge-builds`** branch: deploy.py's file set, `/cal` precompiled (PyPI `mpy-cross==1.24.1.post3`, byte-identical to the firmware tree's), `/cal/version.json`, without `fwguard.py`. Manifest: paths, sizes, sha256 |
| Install | `remote.stage()` | Only when `firmware` differs from `/cal/version.json` (pinned, not automatic). Wipes `/upd/{new,prev,bad}`, fetches the manifest, checks paths against the allowed units, free flash, streams the bundle into `/upd/new/` checking **every sha256**, checks the new `boot.py` starts with the guard block and that `boot.py`/`main.py` compile, then writes `/upd/state.json` `staged` and resets |
| Swap, trial, rollback | `fwguard.py` (root; **never updated remotely**, only by USB) | `boot.py`'s first block imports it only if `/upd/state.json` exists. Swap by units (`/cal`, `/lib`, `/data/fonts` directories; `/main.py`, `/boot.py`, `/README.md`, two data files): live → `/upd/prev/`, new → live, one rename each, each step idempotent. Then reset. Trial: each boot counts a try and arms a 300 s watchdog; `main.py`'s summary calls `fwguard.confirm()`. **2 boots in a row without finishing a wake → the 3rd boot puts `/upd/prev/` back**, logs it, and that ref isn't tried again until the line changes |
| Version | `tools/deploy.py` | Writes `/cal/version.json` (`ref` = the tag at HEAD if clean, else the short sha) and clears `/upd` (a USB deploy ends any remote update) |

Never: the MicroPython/LVGL binary, the font format, eFuses, flash encryption, secure boot. The partition table and free flash are recorded in the handoff.

## Files (C1 owns)

`cal/remote.py`, `fwguard.py`, `cal/certs/isrg_x1.der`, `cal/certs/digicert_g2.der`, `remote/`, `tools/make_manifest.py`, `.github/workflows/badge-build.yml`, `tests/test_c1_*.py`. Small edits: `boot.py` (the guard block, the carried wake), `main.py` (remote step, effective config, forced refresh, confirm, `wakes.txt` v3), `tools/deploy.py`, `tools/readlog.py` (v3), I1's and X1's tests (v3 columns, no network in the harness), `firmware/badge/README.md`, plan §0/§2.1/§7.

## Acceptance checks

Host (`pytest firmware/badge/tests -k c1`):
- [x] Parsing and validation, unknown keys, every bad value, a bad file, an unreachable file
- [x] Precedence: remote wins while present, local back when removed; the setup page's change stays local; config.json never gets a remote value; the remote city's lookup kept apart
- [x] Wake times: normalising, 00:05 added, ≤ 6, next wake through S1's `clock.next_wake()`
- [x] Forced refresh: once per new value
- [x] Update: manifest checks, a real build staged, corrupt/short/long/missing downloads refused with nothing live touched, guard-less `boot.py` refused, the staged swap, rollback after 2 failed wakes, a **power cut before every filesystem step** of swap and rollback (old or new, never a mix)

On the badge:
- [x] A real remote file changes the units and the city at the next wake
- [x] A forced refresh
- [x] A firmware update to a `c1-test-*` tag with a harmless marker
- [x] A rollback from a deliberately broken `c1-test-*` tag
- [x] The awake-time cost recorded
- [ ] Final state: stay-awake off, real schedule, TickTick, city automatic, °F, the merged build, `remote/badge.json` = `{"v": 1, "firmware": "badge-1"}`
