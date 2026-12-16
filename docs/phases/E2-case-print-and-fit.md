# E2: Print, fit and README

**Wave:** 4, after E1. **The last phase of the plan.**
**Read first:** [`README.md`](README.md), `handoffs/E0.md`, `handoffs/E1.md`, [`../case-plan.md`](../case-plan.md) §2, §5.

## Goal
A printed case and wall dock that fit the real badge: it stands at 20° on a desk, the dock stays on the wall, the case slides on and off it, it charges docked, and the README lets someone else print and mount it.

## In scope
1. Josh prints the case, the dock and the feet. The agent turns his answers to the checklist below into parameter changes and re-exports. Repeat until it passes (most likely 1 or 2 prints).
2. `hardware/calendar_case/README.md` in the style of `hardware/back_cover/README.md`: files; **tested on** (Josh's Bambu, material, layer height); printing; freeing the hinge; assembly (battery in, badge in, feet in); **putting the dock on the wall** (clean the wall, line up the level line, press 30 s, wait an hour before docking); **docking and undocking** (slide down; lift straight up, never pull outward); charging docked; removing the dock (stretch the strips' tabs); parameters; rebuild commands; licence note.
3. Photos from Josh (if he sends them) into `previews/` and the README.
4. Update the case plan's §2 with the final numbers.

## Acceptance checks
**Owner checks (Josh), recorded by the agent:**
- [ ] The badge snaps into the case and out 10 times without the lips cracking
- [ ] RESET and BOOT work through their holes with a paper clip (out of the dock)
- [ ] Both side pads (E-D28; E1's top-edge pads couldn't be pressed, E2b) work, docked and undocked, 20 presses each: User A, and update now (the badge wakes, the LEDs blink). First the E2b test piece on the badge
- [ ] Holding User A + RESET opens Wi-Fi setup (needs the firmware from P0 or later)
- [ ] The hinge freed by hand; the stand holds the badge at about 20° for a day without creeping; the TPU feet stay in and stop it sliding
- [ ] It doesn't tip when the USB-C cable is plugged in on the stand
- [ ] On the wall: the dock is level and holds; the case slides down onto it and lifts off 20 times without binding, rattling or the dock moving
- [ ] Docked: a USB-C cable plugs in through the dock's channel and it charges (the Charge LED lights)
- [ ] The back doesn't flex enough to move the grooves, the buttons or the RESET/BOOT tubes (stiff enough, E-D15)

**Agent verifies:**
- [ ] `make check` still passes after every change
- [ ] README complete; previews and photos current

## Handoff must include
What changed between prints and why, the final weights and print times, and anything left to improve.
