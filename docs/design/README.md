# Calendar screens and setup page

*Drawn 2026-12-12 by Claude from Josh's answers. Status: **Draft for Josh's review.***

Every e-paper image here is **960 × 672**, the panel's real size, and has been snapped to the panel's three inks with the firmware's own rule (`README.md`, "Displaying Images"). What you see is what the panel shows. The main screen was also drawn on the real badge on 2026-12-12.

Regenerate them with `tools/make_mockups.py` (Pillow + segno + the Montserrat TTFs; usage is in the script's header). The sample data is fixed: **Saturday 12 December 2026, the 12:00 PM wake**, 15 open tasks.

R1 builds these screens in LVGL. They should **match in layout, sizes and colour rules**; pixel-exact isn't the goal.

## Main screen

![Calendar](screen-01-calendar.png)

| Region | Spec |
|---|---|
| To-do list | x 0 to 384 (40 %), 24 px padding. Title `TO DO` Montserrat ExtraBold 30, count `15 open` SemiBold 14 on the right. |
| Groups | `OVERDUE` (red), `TODAY · SAT DEC 12`, then one group per later day (`MON DEC 14`). Bold 14 caps with a 1 px rule under it. A group header is only drawn if at least one of its tasks fits under it. |
| Task row | 30 px. A 16 px checkbox outline, then the title in Medium 18 (cut with `…`), then on the right: the 12-hour time for timed tasks, or the due date for overdue tasks (SemiBold 14). A red `!` before the right-hand text marks priority 5. |
| Red in the list | The whole overdue group (header, boxes, titles, dates). The `!` on priority 5. |
| Overflow | When the next row wouldn't leave room, `+ N more in TickTick` (SemiBold 14). |
| Footer | A 1 px rule, then `Updated 12:00 PM · Next 6:00 PM` (D-37; Medium 14) in its own fixed box, and a battery icon (34 × 16) on the right. It changes every wake and is refreshed with a small partial update; if partial updates end up off, it shows `Changed 7:00 AM` instead (D-35). |
| Updating | Only what changed is redrawn (D-36): a black-and-white change gets a ~0.6 s partial update of its area; anything touching red, the 00:05 wake and every so many partial updates get a full ~20 s refresh (D-37). R2 proves this on the panel. |
| Divider | 2 px vertical line at x = 384 |
| Month title | `DECEMBER` ExtraBold 40 + `2026` Medium 40 |
| Weekdays | `MON … SUN` Bold 14 (week starts Monday, D-6), 3 px rule under them |
| Day cells | 7 columns × 5 or 6 rows, up to 96 px high. Day number SemiBold 22, top left. 1 px rule between weeks. |
| Today | The cell filled **red**, number and squares in white |
| Task squares | One 10 px square per open task due that day, up to 4, then `+`. **Red** if the task is overdue or priority 5, black otherwise. |

## Light month: subtasks and Anytime

![Light month](screen-07-calendar-light-month.png)

Open **checklist items** show as smaller, indented rows under their task (D-25: 16 px font, 12 px box, 24 px rows). They take rows but don't count as tasks in `+ N more`, and they never get split from their task at the bottom edge. Tasks with **no due date** go in an `ANYTIME` group after every dated task, only when there's room (D-26), so they don't appear on the busy main screen.

## Offline

![Calendar, offline](screen-02-calendar-offline.png)

When Wi-Fi or TickTick fails, the saved list stays on screen and a red bar under the title says `OFFLINE · list from 7:00 AM`. "Today" and the overdue split are still worked out from the current date, so a task due yesterday moves to Overdue even while offline.

## Wi-Fi setup

![Setup](screen-03-wifi-setup.png)

The SSID and password are the badge's own (`Calendar-` + 3 hex digits of the MAC, 8 random digits). The QR is `WIFI:T:WPA;S:<ssid>;P:<password>;;`. Shown whenever the captive portal runs.

![Setup after failures](screen-04-wifi-setup-fallback.png)

The same screen opened automatically after the saved Wi-Fi failed on 3 wakes in a row, with a red notice naming the network.

## Connect TickTick (draft)

![Connect TickTick](screen-05-connect-ticktick-draft.png)

**Placeholder until spike T0 picks the sign-in route.** This version assumes option B or a badge-hosted page for option A (paste a token). With option C, it shows a pairing code for the web service instead.

## Low battery

![Charge me](screen-06-low-battery.png)

Drawn once when the battery drops under the threshold (10 % proposed, OQ-11); then the badge stops waking until it's charged.

## Case, folding stand and wall dock (concept)

![Case, back](case-back-sketch.png)

![Wall dock](case-dock-sketch.png)

![Case, side views](case-side-sketch.png)

To scale, from the badge's real coordinates, by `tools/make_case_sketch.py`. The case slides down onto a wall dock that stays on the wall on Command strips (dovetails, like Sleeper Agent's dock); the dock has a USB-C channel so it charges docked, and two pads on the case's top edge reach User A and the update-now button (SW6) while docked. RESET and BOOT are paper-clip holes, reached with the case out of the dock. The folding leg with TPU feet is for the desk. Spec: [`../case-plan.md`](../case-plan.md). The setup screen's footer says **User A** (D-19: User B is broken).

## Phone setup page

![Setup page flow](setup-page-flow.png)

Served by the badge from `cal/portal/www/`. Five states: pick a network, password + time zone (filled in from `Intl.DateTimeFormat().resolvedOptions().timeZone`), connecting (the page polls `/status`), connected, and failed (nothing saved). The page must work in iOS's and Android's captive mini-browsers, and without JavaScript (the time zone becomes a text box). The badge itself can't show these colours; the page uses the same black, white and red so it feels like the same product.
