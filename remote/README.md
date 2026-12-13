# Remote control for the calendar badge

The badge reads **[`badge.json`](badge.json)** in this folder, on the `main` branch, every time it wakes: 00:05, 07:00, 12:00 and 18:00, and whenever you press the update button (Menu −). Edit the file in the GitHub app or on github.com, commit to `main`, and the change happens at the next wake. There are no extra wakes, so the battery life doesn't change.

**This file is public.** Never put a password, the Wi-Fi details or the TickTick code in it. Those stay on the badge.

## What you can set

Every key except `"v"` is optional. **A key in the file wins over the badge's own setting. Take the key out, and the badge's own setting is back.**

| Key | What it does | Allowed values | Example |
|---|---|---|---|
| `"v"` | The file's version. Always there. | `1` | `"v": 1` |
| `"city"` | The city for the weather. Leave it out to keep the badge's own city (its automatic guess, or what you typed on the setup page). Remember the file is public, so anyone can see this city. | A city name, 2 to 64 letters. Add the state or country if there are several: `"Paris, Texas"` | `"city": "Chicago"` |
| `"units"` | Temperature units | `"F"` or `"C"` | `"units": "C"` |
| `"wake_times"` | When it wakes and updates (local time) | 1 to 6 times as `"HH:MM"` (24-hour). If none is between 00:00 and 00:59, **00:05 is added**, so the date still changes at midnight. Each extra wake costs a little battery (about 2 weeks of a charge for each one added). | `"wake_times": ["07:00", "12:00", "18:00", "21:30"]` |
| `"low_battery"` | The battery % where it shows "Charge me" | A whole number, 5 to 50 | `"low_battery": 15` |
| `"refresh"` | **Redraw now.** Change the value (any number or a word) and the next wake does one full refresh of the panel, even if nothing changed. Good against ghosting. It runs once per new value. | A number or short text | `"refresh": 2` |
| `"firmware"` | **Which software version the badge runs.** When this differs from what it runs, the badge downloads that version at the next wake and installs it, and goes back to the old one by itself if the new one fails. See [RELEASING.md](RELEASING.md). | A release tag, like `"badge-2"` | `"firmware": "badge-2"` |

### Examples

Normal (nothing overridden; the badge uses its own settings):

```json
{
  "v": 1,
  "firmware": "badge-1"
}
```

Celsius, a different city, and an extra evening update:

```json
{
  "v": 1,
  "city": "Chicago",
  "units": "C",
  "wake_times": ["00:05", "07:00", "12:00", "18:00", "21:00"],
  "firmware": "badge-1"
}
```

Redraw the panel at the next wake (change `1` to `2`, `3` … each time):

```json
{
  "v": 1,
  "refresh": 1,
  "firmware": "badge-1"
}
```

## When a change shows up

* At the **next wake** (00:05, 07:00, 12:00, 18:00, or your own `wake_times`). Press **Menu −** to make it happen now.
* GitHub can take up to **5 minutes** to serve a new version of the file. A press right after you commit may still see the old one.
* `low_battery` is checked before the badge goes online, so it takes effect from the wake **after** the one that read it.
* A new `firmware` takes a minute longer on that wake (download, check, restart).

## If something is wrong in the file

Nothing breaks. A key with a value the badge doesn't accept is ignored, as if it weren't there, and the badge writes a line about it in its log. A key it doesn't know is ignored. If the whole file is broken (not valid JSON, or `"v"` isn't `1`), or GitHub can't be reached, the badge keeps the **last good file** it read. So to go back to the badge's own settings, delete the keys, not the file.

Common mistakes: a missing comma between lines, a comma after the last line, curly quotes (“ ”) from the phone's keyboard instead of straight ones (`"`). The GitHub editor shows JSON errors in red.

## Who can control the badge

Anyone who can commit to this repository can change these settings **and install software on the badge**. Today that's only Josh. Before you add a collaborator, know that they can do the same. The badge checks GitHub's certificate (so nobody on the network can fake the file) and the checksum of every downloaded file, but it trusts whatever is in this repository.

The badge doesn't report anything back to GitHub. Its own log (`/data/log.txt`, `tools/readlog.py` over USB) records every change it saw and what happened.
