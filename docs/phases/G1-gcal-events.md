# G1: Multi-day events from Google Calendar

**Wave:** after C1 and D1 (the badge runs `badge-2`). **Unblocks:** nothing; the next release (`badge-3`).
**Read first:** [`README.md`](README.md), every handoff (I1's wake cycle, R1/R3/R4 for the grid and fonts, X1 for the weather box and the wake order, T1 for secrets and the paste page, C1 for remote control and releases, D1 for demo mode), `calendar-plan.md` §0 (D-40, D-42, D-43, D-46 to D-55), §2.1, §5, §6.

## Goal
The month grid shows Josh's **multi-day all-day events from Google Calendar** as red bars, like a wall calendar.

## Josh's answers (2026-12-15, D-55)
| Question | Answer |
|---|---|
| Which calendar | **"Google Calendar"**, read from its **"Secret address in iCal format"** (a private read-only `.ics` link); no sign-in on the badge |
| How it shows | **"Bars across the month grid"**: a thin labelled bar spanning the event's days; wraps at the week's end and carries on in the next row |
| Which events | **"All-day events of 2+ days"** (`DTSTART;VALUE=DATE`, `DTEND` exclusive); timed and single-day events ignored |
| Colour | **"Red"**; a bar over today's red square must read clearly |
| Anything else | **"Only for now"**: events only, no TickTick changes |

## In scope
1. **The link is a credential.** Never committed, logged or printed (`log.add_secret`). On the badge: `/data/secrets.json`, key `gcal` (C-3). Getting it there hands-off: a one-time page on the Mac (random path, LAN only) where Josh pastes it from his phone, then a USB install with `tools/`; an optional paste step on the setup page. A git-ignored copy in the main checkout (`gcal.env`, chmod 600). Never asked for in chat.
2. **Size and memory.** Measure Josh's real feed from the Mac first (size, download time, VEVENTs, multi-day all-day ones; numbers only). Stream-parse on the badge over verified TLS: line by line, unfold folded lines, keep only matching events that touch the visible month, cap them. Check whether Google's endpoint can shrink the download. A size and time ceiling; past it, keep the last good events and log it.
3. **Recurring events**: simple YEARLY/WEEKLY if cheap, else documented as skipped; EXDATE; `STATUS:CANCELLED`.
4. **Time zones**: all-day dates are floating; use the badge's local date.
5. **Layout**: at most 2 lanes per week row, then `+N`; don't shrink the day numbers; keep the weather box's space; bars never overlap the day numbers, today's number or the weather box; labels in R3's fonts, at least 16 px if it fits, cut with an ellipsis, at the start of each week's piece; 6-row months still work.
6. **The wake**: after the tasks and the weather (C1's remote step and order kept). A failure keeps the last good events, never turns the LEDs red, never counts as a failed wake. Events in the render hash.
7. **Demo mode (D1)** hides the real events: none, or a sample on fixed dates. Pick one, document it.
8. **Contract C-9** for `/data/events.json`, with fixtures. **Synthetic** ICS fixtures only.

## Out of scope
Timed and single-day events, writing to Google Calendar, the Google Calendar API (OAuth), any TickTick change.

## Acceptance checks
**Agent verifies:**
- [x] Host tests: parser (folding, CRLF/LF, any chunk boundary, escapes, VALARM/VTIMEZONE ignored, DURATION, caps), recurrence against python-dateutil, EXDATE, moved and cancelled instances, unsupported rules skipped, C-9, the update step (ok, failed, too big, partial), the link never in a log line
- [x] Host tests: bars stay in their band in every month 2026 to 2031 (no day number, task square, row line or weather box touched), lanes ≤ 2 (1 in 6-row months), `+N` counts what's hidden, today's square, no events = the same ops and hash as before
- [x] Host tests: the wake (after the weather; failure keeps the last good, green LEDs, `failed_wakes` untouched; events change the hash; demo mode never fetches or shows them; removing the link removes the bars); the setup page's `/calendar` step
- [x] Golden images in the simulator (`g1-*`), every existing golden image unchanged
- [ ] Josh's feed measured from the Mac (size, time, counts; nothing else kept)
- [x] Google's endpoint checked for ways to shrink it (gzip yes; ranges, ETag, Last-Modified, date filters no)
- [ ] On the badge: verified TLS to calendar.google.com with the pinned roots; a wrong root fails fast
- [ ] On the badge: Josh's feed fetched, streamed and parsed inside the ceilings; wake time recorded; the bars on the panel (`fbdump`, kept private)
- [ ] On the badge: a failure (bad link) keeps the last good events, green flash, the wake finishes
- [ ] Board left as found: stay-awake off, real schedule, demo off, `remote_off` gone, the merged build (`badge-3`)

**Owner checklist (Josh):** paste the link on the Mac's page from his phone (done in one message); later, one look at the panel with his events (batched).

## Handoff must include
Josh's feed numbers (no titles), the download and parse cost per wake, what's supported in repeat rules and what's skipped, how to change or remove the link, and the release.
