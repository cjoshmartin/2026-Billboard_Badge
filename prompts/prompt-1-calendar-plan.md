# Prompt 1: the calendar plan (2026-12-12)

## Josh's request

> Hello Claude, can you read up on this firmware. Then create me a plan on how to make a captive portal using the epaper display to configure this device on wifi. a spike plan how to would pull my to dos from tick tick. Lastly display a calendar for the current month and along side it the to do I need to get done. please include graphics of the design in your plan. don't assume anything and ask me questions. Please look at this codebase on how you should structure your project: https://github.com/cjoshmartin/sleeper-agent
>
> one more thing the e-paper display is already plugged into this computer. so you should be able to find it

Follow-up:

> Also break the plan up so multiple agents can work on it in parallel

Second follow-up:

> Skip the 7 day soak and is there no details about the battery in the repo?

(The soak phase I2 was removed and its hardening work moved into I1. The battery details the repo does have went into the plan's §1 and §7.)

## Questions Claude asked, and Josh's answers

| Question | Answer |
|---|---|
| Where should the TickTick sign-in and token live? | Decide after the spike |
| Which to-dos show? | Everything open this month |
| How does the captive portal fit in? | "Just rewrite the badge to just be the calendar app for now that will include the wifi captive portal as well" |
| Layout | Calendar right, list left |
| Power and refresh | Battery, deep sleep |
| What red means | Today's date, overdue tasks, high priority |
| Buttons | Nothing for now |
| Where it lives in the repo | Replace `firmware/badge` in place |
| Wake times | Midnight + 3 fixed times (00:05, 07:00, 12:00, 18:00) |
| Getting back into setup | Both: hold User B at reset, and automatic after 3 failed wakes (later: "Actually User B button is broken"; changed to User A) |
| Setup AP security | WPA2 password + QR |
| Time zone | From the phone's browser |
| Overdue from earlier months | Yes, at the top in red |
| Week and clock | Monday, 12-hour |
| Using the board | Free to use it (copy files, reflash) |
| Linear | Plan only for now |
| Which battery? | "its a 505060 1800mah battery" |

Third follow-up:

> Can we also add to the plan that we need a 3d model made in openSCAD that is a foldable stand (like a picture frame for this) with spots to fit adhesive strips to mount to the wall

| Question | Answer |
|---|---|
| Relationship to the existing back cover | "Use it as a reference but that one uses too much material" |
| Lighter how | Thin back with cut-outs |
| Fold | Print-in-place hinge |
| Strips | Command Picture Hanging Strips (don't have them yet: size from the weight) |
| Printer | Bambu (X1/P1/A1) |
| Reachable | RESET + setup button, USB-C for charging. "Actually User B button is broken can we use User A or the menu buttons it has" |
| Stand angle | 20° back from vertical |
| Setup button | User A |

Result: [`docs/case-plan.md`](../docs/case-plan.md) and phases E0 to E2.

## What came out of it
[`docs/calendar-plan.md`](../docs/calendar-plan.md), [`docs/spikes/ticktick-spike-plan.md`](../docs/spikes/ticktick-spike-plan.md), [`docs/design/`](../docs/design/README.md), [`docs/phases/`](../docs/phases/README.md), [`docs/handoffs/TEMPLATE.md`](../docs/handoffs/TEMPLATE.md).

Fourth follow-up:

> Prompt me with all of your open questions

| Question | Answer |
|---|---|
| Battery connected, polarity checked? | "Can i show you a photo of it" (pending) |
| Current meter | Neither |
| Fork or upstream | Hard fork |
| If the LEDs drain the battery | Accept it |
| TickTick service | TickTick, no app yet |
| Recurring tasks and subtasks | Next occurrence, with subtasks |
| Undated tasks | Show them at the bottom |
| Plain-text secrets | Yes, plain text is fine |
| Portal times out, no Wi-Fi ever saved | Retry at the next wake |
| LEDs | Brief blink while updating |
| Wake drift | Up to 5 min late is fine |
| Low battery | 10 % |
| BOOT hole | Add a BOOT hole |
| Power switch | Covered is fine |
| Material | PLA |
| Feet | Printed TPU pads |
| Charging | Lift it off to charge |
| Material target | As light as stays stiff |
| Orientation | Landscape only |
| Claude's proposals | Approved: LVGL + built-in fonts, redraw only on change, bundled time-zone table, dev stay-awake flag |

Fifth follow-up:

> Actually can you make easy to remove and out back on the wall with removing the command strips. Maybe break the case into an an additional part that sits on the wall then you can slide the epaper display out of that and charge it or press one of the buttons. Like an ipad wall mount

| Question | Answer |
|---|---|
| Joint | Sliding dovetails (Sleeper Agent) |
| Dock to wall | Command adhesive strips |
| Reachable while docked | User A (setup), USB-C charging |
| Desk stand | Keep the folding leg |
| Setup while docked (setup is User A + RESET) | Slide it out for setup |

Sixth follow-up:

> Prompt me with your open questions

| Question | Answer |
|---|---|
| User A while docked | Top-edge button |
| Dock level line | Yes |
| Setup AP: one phone; no internet calls during setup | Approved |
| RESET = update now? | "Use maybe one of the menu buttons for update now" → the GPIO15 button (SW6), which can wake the chip, with its own top-edge pad |
| Footer times force a refresh every wake | Show when the list last changed |
| Update with nothing changed | "Do a partial update only update the information has changed" |

Seventh follow-up:

> Okay, yes, that sounds good. Yes, let's do most of the time the footer with a partial update. Um but it might need addition a full screen update occasionally. Um What's what's let's save the The tick-tick spike and work as the second the last thing to do and the case design as the last thing to do because these are the tasks that will take the most time and intervention. Um I want this plan to be mostly hands-off for me.

Result: the footer is `Updated · Next` again, partial-updated each wake with a full refresh now and then (D-37); TickTick (T0, T1) moved to wave 3 and the case (E0 to E2) to wave 4, with the calendar running on demo tasks until TickTick lands (D-38); Josh's asks batched into a few sessions.

| Pre-approved so agents don't stop to ask (D-39) | Answer |
|---|---|
| Drop the Mac's Wi-Fi briefly | Yes |
| Install dev tools | Yes |
| TickTick test list via API | Yes |
| Merge their own phase PRs | Yes |

Questions after the I1 session (2026-12-13):

| Question | Answer |
|---|---|
| Did the setup page open by itself? | "Yes and it my [phone model]. also could you make the done button apart on the iphone when I am done with the captive portal as a note" |
| What did the Time zone field show? | [his time zone] |
| Which city for the weather? | "Can't use use the location api browsers have and let me change if it isn't correct?" |

Result (D-44): the browser's location API only runs on HTTPS pages, so it can't run on the setup page. The badge instead guesses its location once from its public IP, shows the city in the weather box, and the setup page's City field overrides it. After Connect, the portal answers Apple's probe with "Success" so the iPhone sheet shows **Done**. Both are in X1.
