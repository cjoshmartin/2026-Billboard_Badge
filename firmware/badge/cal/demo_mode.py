"""Demo mode (D1, plan D-54): a privacy mode for showing the badge to friends.

Turned on and off with **User A + Menu -**: hold User A (SW4, GPIO39), tap
Menu - (SW6, GPIO15, the update button, which wakes the chip), and keep holding
User A until the blue LEDs start. Each time, demo mode flips.

While it's on:
  * the list is the built-in sample tasks (cal/source_demo.py, dates moved
    around today) instead of TickTick, and TickTick isn't fetched at all;
  * the weather box shows CITY_LABEL instead of the city name (temperature,
    icon, time and high/low stay);
  * the footer has a small DEMO tag.
Nothing else changes: the footer's "Changed" time and the battery stay.

It stays on across scheduled wakes, button presses and power loss until the
combo is pressed again: the flag lives in /data/demo.json (flash), not in RTC
memory. It's deliberately not a config.json key, so remote settings (C1) can't
switch it.

Pure apart from load()/save() (which go through cal.config's JSON helpers).
"""

PATH = "/data/demo.json"
VERSION = 1

# The weather box's label in place of the city (D-54). A neutral word, so the
# box still reads naturally: "86°  Outside / at 6:00 PM  H 93° L 79°".
CITY_LABEL = "Outside"

# The footer tag
TAG = "DEMO"

# LEDs at the end of a toggle wake (D-41's flash, D-54): ON blinks green
# twice, OFF once (the usual flash). A failed Wi-Fi or fetch is still red.
BLINK_MS = 350
BLINK_GAP_MS = 250


def wake_action(wake, user_a_at_boot, user_a_now=None):
    """What User A means on this wake: "toggle", "setup" or None.

    wake            power.wake_reason(): "button" (SW6, GPIO15 from deep sleep),
                    "reset", "power_on" or "timer"
    user_a_at_boot  boot.py's read of User A (~1 to 2 s after the wake)
    user_a_now      a callable reading User A again (~3 to 4 s), or None

    User A + Menu - wakes on GPIO15 ("button"): demo mode flips, no setup.
    User A + RESET ("reset"/"power_on"): Wi-Fi setup (D-19), as before.
    A timer wake with User A down keeps I1's behaviour (setup); the second
    read is only for wakes a person started."""
    held = bool(user_a_at_boot)
    if not held and user_a_now is not None and wake in ("button", "reset", "power_on"):
        held = bool(user_a_now())
    if not held:
        return None
    return "toggle" if wake == "button" else "setup"


def is_on(doc):
    return isinstance(doc, dict) and doc.get("on") is True


def flipped(doc, now=None):
    """The new /data/demo.json after a toggle."""
    return {"v": VERSION, "on": not is_on(doc), "at": now}


def load(path=PATH):
    from cal import config

    doc = config._read_json(path)
    return doc if isinstance(doc, dict) else {"v": VERSION, "on": False, "at": None}


def save(doc, path=PATH):
    from cal import config

    config._write_json(path, doc)


def toggle(now=None, path=PATH):
    """Flip it and save; returns True if demo mode is now on."""
    doc = flipped(load(path), now)
    save(doc, path)
    return doc["on"]


def mask_weather(box):
    """weather.box()'s dict with the city replaced by CITY_LABEL (a copy).
    "Can't find <city>" becomes "Can't find the city". None stays None."""
    if not box:
        return box
    out = dict(box)
    if out.get("note") == "not_found":
        out["city"] = "the city"
    else:
        out["city"] = CITY_LABEL
    return out


def flash_pattern(on, ok):
    """The end-of-wake flashes for a toggle wake: a list of (ok, ms).
    ON and it worked: two short green blinks. Otherwise one flash, green or red."""
    if on and ok:
        return [(True, BLINK_MS), (True, BLINK_MS)]
    return [(bool(ok), None)]
