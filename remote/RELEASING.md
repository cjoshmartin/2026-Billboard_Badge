# Releasing a firmware update to the badge

Two steps, both doable from the phone: **tag** the version, then **point the badge at the tag**. A merge to `main` on its own never changes the badge.

## 1. Tag it

On github.com (or the GitHub app's browser view): the repository → **Releases** → **Draft a new release** → **Choose a tag** → type a new tag name such as **`badge-2`** (one more than the last) → target **`main`** → **Publish release**.

Pushing a tag starts the **badge-build** workflow (the **Actions** tab). It takes about a minute. When it's green, the build is on the `badge-builds` branch under `builds/badge-2/`. If it's red, don't do step 2; the badge would just log "no build" and keep running the old version.

## 2. Point the badge at it

Open [`badge.json`](badge.json) → the pencil (edit) → change the `firmware` line:

```json
  "firmware": "badge-2"
```

→ **Commit changes** to `main`.

At its next wake (or press **Menu −** to do it now) the badge downloads the build (about 0.4 MB), checks every file's checksum, installs it and restarts into it. Allow about a minute more than a normal wake.

## If the new version is broken

The badge goes back by itself. If the new version doesn't finish **two wakes in a row** (it crashes, hangs or can't start), the next start puts the previous version back and writes it in the log. It won't try that tag again until you change the `firmware` line. Fix the problem, tag **`badge-3`**, and put that in the line.

To go back on purpose, put the older tag in the line (for example `"firmware": "badge-1"`). The old builds stay on the `badge-builds` branch.

## Good to know

* Only the calendar's own files are updated (`/cal`, `/lib`, `main.py`, `boot.py`, the fonts and panel data). The MicroPython firmware itself, the fonts' format, Wi-Fi, the TickTick sign-in and your settings are never touched. `fwguard.py`, the part that does the rollback, is only ever changed over USB.
* A power cut at any point during an install is safe: the next start finishes the job or undoes it.
* On battery, an install waits until the battery is above 20 %. A download that fails is retried after a day, or at once with a press of Menu −.
* A plain commit sha works in the `firmware` line too, but there's only a build for it if someone runs the **badge-build** workflow by hand (Actions → badge-build → **Run workflow**, with the sha). Tags are simpler.
* Over USB, `tools/deploy.py` installs whatever the Mac has checked out and records it on the badge (`/cal/version.json`). Deploy from a tagged, clean checkout so the badge knows it's that tag; otherwise the next wake installs the tag the file names.
