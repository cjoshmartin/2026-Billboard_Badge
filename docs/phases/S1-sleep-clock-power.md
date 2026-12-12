# S1: Sleep, clock, time zone and battery

**Wave:** 1, with R1 and W1. **Unblocks:** I1.
**Read first:** [`README.md`](README.md), `handoffs/P0.md` (the sleep-current estimate), `calendar-plan.md` §0 (D-8, D-9, D-13), §1 (battery sense on ADC2, LEDs), §2.1, §6 (C-2, C-6), §7, §12 (OQ-5, OQ-10, OQ-11).

## Goal
The badge knows the local date and time with daylight saving time, sleeps until the next of 00:05 / 07:00 / 12:00 / 18:00, wakes close to it, and reports its battery.

## In scope
1. Josh's answers: LED feedback only on button/RESET wakes (D-41, which replaced D-29: blue chase while working, then a green or red flash; I1 wires it; `power.leds_busy(on)` stays the building block); up to **5 min late** is fine (D-30); low battery at **10 %** (D-31).
2. `cal/tzdata.json`: IANA name → POSIX rule, generated from posix_tz_db (MIT; keep its notice). Check the size on flash.
3. `cal/tz.py` (pure, host-tested): parse POSIX rules (`Mm.w.d/time`, `Jn`, `n`, offsets with minutes, no-DST zones); `utc_to_local(epoch, rule)`; `local_to_utc` with the DST gap and overlap rules written down; `posix_for(name)`.
4. `cal/clock.py`: `sync()` through `ntptime` with 3 servers and retries; `local_now()`; `next_wake(now)` over the configured wake times, crossing midnight, month and DST changes correctly.
5. `cal/power.py`: `battery_pct()` read **before** Wi-Fi is turned on (ADC2), with a single-cell LiPo voltage → % curve (4.20 V full, MCP73831-2; plan §1) and the divider from P0's handoff; detect USB power (the sense pin reads ~2.35 V on USB vs ≤ 2.1 V on a full cell); RTC-memory get/set as a small JSON blob in `machine.RTC().memory()`; `sleep_until(epoch)`: LEDs and status LED off, panel power off, Wi-Fi off, then `machine.deepsleep(ms)`; honour `/data/dev.json stay_awake`. Arm the **GPIO15 button wake** (SW6, update now, D-33) as well as the timer: `esp32.wake_on_ext0` (or `ext1`) on GPIO15, active low, with its RTC pull-up held through deep sleep. `wake_reason()` tells I1 which woke it.
6. Early-wake rule: if the clock after NTP says the wake is more than 2 min early, sleep again for the rest.
7. Drift measurement: one **6-hour** deep sleep, comparing the RTC with NTP on wake (hold the board lock for the whole test; tell the other agents through Josh).

## Out of scope
What happens in a wake (I1). Wi-Fi joins (W1; use P0's stub to reach NTP).

## Acceptance checks
**Agent verifies:**
- [x] `tz` tests: New York, London, Los Angeles, Kolkata (+5:30, no DST), Lord Howe (30-minute DST), Sydney (southern hemisphere), UTC; both DST changes in 2026 and 2027
- [x] `next_wake` tests: 23:59 → 00:05 next day; 18:00:30 → 00:05; 31 Dec → 1 Jan; the night of a DST change in New York
- [x] On the board: NTP sets the clock; `local_now()` matches the Mac's clock to within 2 s
- [x] A 2-minute timer deep sleep wakes and logs `wake_reason=timer`; RTC memory kept `failed_wakes` across it
- [x] Pressing SW6 (GPIO15) during deep sleep wakes it and logs `wake_reason=button`; it never wakes by itself over a 6-hour sleep (checked in the drift test) *(Josh pressed it 2026-12-13: `wake=button`; no wake by itself over the drift test, shortened to 2 h as allowed)*
- [x] 6-hour drift recorded, and wakes land within 5 min of the target (D-30) *(2 h test, shortened as allowed while R2/W1 shared the board: RTC +62.9 s = 8 729 ppm fast, so ~+188 s over 6 h uncorrected; the corrected wake landed 21 s early)*
- [x] `battery_pct()` on USB recorded (the on-battery reading is taken in I1's battery run); it returns `None` instead of junk if read after Wi-Fi started

**Owner checklist (Josh):** in the end-of-wave-1 session: press SW6 (the button whose silkscreen says "Menu −", next to the broken User B) once while the badge sleeps, to test the button wake. Have a test waiting for it so it can run whenever Josh gets to it.

## Handoff must include
Drift numbers, the battery curve used, `tzdata.json` size, and the exact order I1 must call things in (battery before Wi-Fi!).
