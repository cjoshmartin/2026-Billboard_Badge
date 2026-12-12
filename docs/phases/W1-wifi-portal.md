# W1: Wi-Fi captive portal

**Wave:** 1, with R1 and S1. **Unblocks:** I1.
**Read first:** [`README.md`](README.md), `handoffs/P0.md`, `calendar-plan.md` §0 (D-11 to D-13), §3 (all), §6 (C-3, C-5), §8, §12 (OQ-3, OQ-9), [`../design/README.md`](../design/README.md) (setup screens and phone page), `user_apps/photo_upload/photo_upload.py` and its README (a working softAP + captive DNS on this badge).

## Goal
`portal.run()` starts a WPA2 access point and captive portal; a phone opens the setup page by itself, picks the home network, and the badge joins it, saves the credentials and time zone, and returns `"joined"`.

## In scope
1. Josh's answers: no Wi-Fi ever saved + timeout → sleep until the next scheduled wake and open the portal again (D-28); plain-text credentials are fine (D-27).
2. `cal/wifi.py`: the real `join`, `scan`, `off`, with reasons `wrong_password`, `not_found`, `timeout`, `no_ip`, and multiple saved networks (newest first). Same signatures as P0's stub.
3. `cal/portal/ap.py`: STA scan → AP on the strongest network's channel; SSID `Calendar-XXX` (MAC), 8-digit password generated once into `secrets.json`; WPA2; one client.
4. `cal/portal/dns.py`: captive DNS (credit Photo Upload / Travis Foss in the header).
5. `cal/portal/http.py`: asyncio HTTP server; routes `GET /`, `GET /networks` (JSON), `POST /connect`, `GET /status`, `POST /done`, and the captive probe routes from plan §3.2. HTML-escape every SSID. Request size limits.
6. `cal/portal/www/`: the setup page from `setup-page-flow.png`, five states, `Intl` time zone with a no-JavaScript fallback, light text only; total size budget **16 KB raw** (fail a test if over).
7. Connect flow: AP_STA join, 20 s timeout, save Wi-Fi + `tz_name` **only after an IP**, "Connected" → AP off after `/done` or 60 s. Calls `tz.posix_for(name)` from S1 if present; until S1 lands, store `tz_name` and leave `tz_posix` empty.
8. Draws the setup screen through R1's `screens.wifi_setup()` if R1 has merged; until then a plain-text placeholder through `display.black.text`.
9. The automatic-fallback mode: `portal.run(notice=…)` keeps the old credentials until new ones join.
10. 10-minute timeout → returns `"timeout"`.

## Out of scope
The TickTick step of the page (T1 adds it once T0 decides). When the portal is triggered (I1). Time zone rules (S1).

## Acceptance checks
**Agent verifies:**
- [x] With saved Wi-Fi removed, the badge shows the setup screen; the QR decodes to the exact `WIFI:` string
- [x] From the Mac (`networksetup`; pre-approved, D-39: restore the Mac's Wi-Fi afterwards): join the AP; every probe route returns or redirects to the page; `POST /connect` with a wrong password → failed state, nothing saved; with the right one → connected, saved, AP off after `/done`
- [ ] Hidden network path works
- [x] An SSID with `<script>` in its name is shown escaped (fake one via a test fixture of scan results)
- [x] Credentials survive reset; the badge joins without the AP
- [x] Page assets under budget; heap minimum during the portal logged
- [x] 10-minute timeout returns `"timeout"` (test with a shortened timeout)

**Owner checklist (Josh):** none in W1. Test everything from the Mac. The one real-phone check (does the setup page open by itself on Josh's phone, is the time zone right) happens in I1's session. Other phones go untested; note that in the handoff.

## Handoff must include
Captive-portal behaviour per OS, page sizes, the heap minimum, and any phone-specific workarounds.
