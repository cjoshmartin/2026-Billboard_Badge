"""Put the frame R1 drew on the panel the cheapest safe way (R2): contract C-4.

    h = screens.calendar(today, now_min, tasks, status)   # R1 draws into the framebuffers
    r = screens.refresh.update(h)                         # nothing, a partial update or a full refresh
    r = screens.refresh.update(h, full=True)              # the 00:05 wake: always full (D-37)
    log.info("refresh", r["did"], why=r["why"], ms=r["ms"])

The choice (`decide()`, plan section 5, D-36, D-37):

* `full=True` (the 00:05 wake)                       -> full refresh
* the same hash as the frame on the panel             -> nothing: the panel isn't touched
* no saved frame (/data/last_frame.bin missing, short) -> full refresh
* the same pixels after all                           -> nothing
* the red plane changed (a change touches red)        -> full refresh
* partial updates off (PARTIAL, or dev.json)          -> full refresh
* CAP partial updates since the last full refresh     -> full refresh
* otherwise (only black and white pixels changed)     -> partial update of the changed area

A partial update uses lib/epd_partial.py's session without its start(): that
one wipes the panel (or does a full refresh when there's red). Here the session
opens on the frame already on the panel, so pixels that don't change are only
ever driven to ground. If a pull takes the panel's own slow waveform (the
session didn't take the table), a full refresh repairs the frame.

The saved frame is only trusted if update() made the last write to the
panel: guard() (below) makes every other refresh drop it, so the next update
is a full refresh. Without that, a partial update would draw only the deltas
on top of whatever else is on the glass (found on the badge: 49 partial
updates landed on W1's setup screen).

State kept on flash (survives deep sleep and power loss):
  /data/last_frame.bin  the frame on the panel: black plane, then red (161 280 bytes),
                        written to a temp file, then renamed
  /data/refresh.json    {"v": 1, "hash": ..., "partials": n}  (n since the last full refresh)
"""

import os

from cal import contracts as C

# Partial updates on or off (D-36), and how many in a row before a full
# refresh (D-37). On by default: R2's spike (docs/handoffs/R2.md) ran 46
# partial updates with red on the panel, every pull on the fast table
# (565-575 ms) and the path choice right each time. Whether the red stays
# clean and the ghosting is acceptable is Josh's call at the end of wave 1;
# if he says off, set PARTIAL = False (the footer then switches to D-35's
# "Changed" time by itself, screens.footer_mode()). A day has 4 to 6 wakes and
# the 00:05 wake is always full, so the cap only matters with button presses.
# /data/dev.json overrides both for tests: {"partial_updates": false, "partial_cap": 4}.
PARTIAL = False  # D-40 (Josh, 2026-12-13): full refreshes only
CAP = 8

PLANE = 80640  # bytes per plane: 960 x 672 / 8
ROW = 120  # bytes per row
FRAME_PATH = C.LAST_FRAME_PATH
STATE_PATH = C.DATA_DIR + "/refresh.json"
SLOW_PULL_MS = 2500  # a partial pull longer than this played the panel's own waveform


def _dev():
    try:
        from cal import config

        return config.load_dev()
    except Exception:
        return {}


def partial_on():
    return bool(_dev().get("partial_updates", PARTIAL))


def cap():
    c = _dev().get("partial_cap", CAP)
    return c if isinstance(c, int) and c >= 0 else CAP


# ---------------------------------------------------------------- pure parts


def changed_rows(a, b):
    """Rows (0..671) where planes a and b differ."""
    out = []
    for y in range(len(a) // ROW):
        i = y * ROW
        if a[i:i + ROW] != b[i:i + ROW]:
            out.append(y)
    return out


def changed_boxes(a, b):
    """Boxes (x, y, w, h) in pixels covering every difference between planes a
    and b: one per run of changed rows, x to whole bytes. For logs and tests;
    update() takes its boxes from the partial session (cheaper)."""
    rows = changed_rows(a, b)
    boxes = []
    i = 0
    while i < len(rows):
        j = i
        while j + 1 < len(rows) and rows[j + 1] == rows[j] + 1:
            j += 1
        x0, x1 = ROW, -1
        for y in range(rows[i], rows[j] + 1):
            o = y * ROW
            for x in range(ROW):
                if a[o + x] != b[o + x]:
                    if x < x0:
                        x0 = x
                    if x > x1:
                        x1 = x
        boxes.append((x0 * 8, rows[i], (x1 - x0 + 1) * 8, rows[j] - rows[i] + 1))
        i = j + 1
    return boxes


def decide(same_hash, old, new, partial, partials, cap_, full=False):
    """(action, why): action is "none", "partial" or "full". old/new are
    (black, red) plane pairs; old is None when no frame is saved."""
    if full:
        return "full", "forced"
    if same_hash:
        return "none", "same hash"
    if old is None:
        return "full", "no saved frame"
    red_same = old[1] == new[1]
    if red_same and old[0] == new[0]:
        return "none", "same pixels"
    if not red_same:
        return "full", "red changed"
    if not partial:
        return "full", "partial updates off"
    if partials >= cap_:
        return "full", "cap of %d partial updates" % cap_
    return "partial", "black and white only"


# ---------------------------------------------------------------- files


def load_frame(path=None):
    """(black, red) as bytearrays, or None if missing or the wrong size."""
    path = path or FRAME_PATH
    try:
        with open(path, "rb") as f:
            raw = f.read(2 * PLANE + 1)
    except OSError:
        return None
    if len(raw) != 2 * PLANE:
        return None
    return bytearray(raw[:PLANE]), bytearray(raw[PLANE:])


def save_frame(black, red, path=None):
    path = path or FRAME_PATH
    tmp = path + ".tmp"
    with open(tmp, "wb") as f:
        f.write(black)
        f.write(red)
    os.rename(tmp, path)  # LittleFS replaces the old file atomically


def load_state(path=None):
    import json

    path = path or STATE_PATH
    try:
        with open(path) as f:
            st = json.load(f)
        if isinstance(st, dict) and isinstance(st.get("partials"), int):
            return st
    except (OSError, ValueError):
        pass
    return {"v": 1, "hash": None, "partials": 0}


def save_state(st, path=None):
    import json

    path = path or STATE_PATH
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(st, f)
    os.rename(tmp, path)  # LittleFS replaces the old file atomically


def forget(outside=False):
    """Drop the saved frame and hash: the next update() is a full refresh.
    `outside`: the panel was written by something other than update()."""
    try:
        os.remove(FRAME_PATH)
    except OSError:
        pass
    if outside:
        save_state({"v": 1, "hash": None, "partials": 0, "outside": True})
    else:
        try:
            os.remove(STATE_PATH)
        except OSError:
            pass


# ---------------------------------------------------------------- the guard
#
# last_frame.bin is only true if update() made the last write to the panel.
# Anything else that refreshes the panel (W1's setup screen, a test script,
# lib/epd_partial.py's own start()) goes through lib/epd.py's display.update().
# guard() wraps that method on the display object so every such call drops
# the saved frame first; the next update() is then a full refresh. update()'s
# own full refresh passes through without dropping it. guard() is installed
# by cal/screens/draw.py (every screen drawn by R1, including W1's setup
# screen and the charge-me screen) and by update(), so any process that draws
# a screen has it before it can refresh.

_ours = False


def guard(display):
    """Make every panel refresh not started by update() invalidate the saved frame."""
    if getattr(display, "_r2_guarded", False):
        return
    stock = display.update

    def update(*args, **kwargs):
        if not _ours:
            forget(outside=True)
            _log("outside", why="the panel was refreshed outside refresh.update(): next update is full")
        return stock(*args, **kwargs)

    display.update = update
    display._r2_guarded = True


# ---------------------------------------------------------------- the panel


def _wait_done(display):
    import asyncio

    async def go():
        task = asyncio.create_task(display.run())
        try:
            display.update()
            await asyncio.sleep_ms(100)
            while not display.is_done_updating():
                await asyncio.sleep_ms(100)
        finally:
            task.cancel()
            try:
                await task
            except BaseException:  # CancelledError
                pass

    asyncio.run(go())


def full_refresh(display):
    """lib/epd.py's normal three-colour refresh of the framebuffers (~34 s with red)."""
    global _ours
    _ours = True
    try:
        _wait_done(display)
    finally:
        _ours = False


def _keep_red_session():
    """lib/epd_partial.PartialEPD, opened on the frame already on the panel.

    The stock start() cleans the panel first (a black/white wipe, or with red
    a full refresh: "nothing fast removes red"). Here the session's idea of
    what the film shows is the old black plane (red pixels count as white:
    their black bit is 0), so only pixels whose black bit changes are driven;
    every other pixel, red ones included, gets the table's ground-only
    transition. lib/epd_partial.py itself is unchanged."""
    from lib import epd_partial as P

    class KeepRed(P.PartialEPD):
        async def open_on(self, film):
            import asyncio
            from lib import epd as E

            d = E.display
            while d._framebuffer_ready.is_set() or not d.is_done_updating():
                await asyncio.sleep_ms(50)
            await d.lock.acquire()
            self._locked = True
            try:
                if self._rst():  # chips awake, maybe mid-refresh: wait, never reset them then
                    await self._ready("idle", 60000)
                self._spi = d.spi
                if self.buf is None:
                    import framebuf

                    self.buf = bytearray(PLANE)
                    self.fb = framebuf.FrameBuffer(self.buf, 960, 672, framebuf.MONO_HLSB)
                    self._shown = bytearray(PLANE)
                    self._stage = bytearray(PLANE // 2)
                self._shown[:] = film
                await self._open()
            except BaseException:
                await self.stop()
                raise

    return KeepRed()


def partial_update(film_black, new_black):
    """One partial pull from film_black to new_black. Returns (total_ms,
    send_ms, pull_ms, boxes); boxes are the changed areas per driver chip as
    (x, y, w, h) in pixels. Raises on a panel error."""
    import asyncio
    import time

    out = []

    async def go():
        p = _keep_red_session()
        t0 = time.ticks_ms()
        try:
            await p.open_on(film_black)
            p.buf[:] = new_black
            await p.show()
        finally:
            await p.stop()
        boxes = []
        for c in (0, 1):
            b = p._now[c]
            if p._prev_hit[c]:
                boxes.append(((c * 60 + b[0]) * 8, b[2], (b[1] - b[0] + 1) * 8, b[3] - b[2] + 1))
        out.append((time.ticks_diff(time.ticks_ms(), t0), p.last_send_ms, p.last_pull_ms, boxes))

    asyncio.run(go())
    return out[0]


def _ms():
    import time

    try:
        return time.ticks_ms()
    except AttributeError:  # CPython (host tests)
        return int(time.monotonic() * 1000)


def _since(t0):
    import time

    try:
        return time.ticks_diff(time.ticks_ms(), t0)
    except AttributeError:
        return _ms() - t0


def _log(msg, **kw):
    try:
        from cal import log

        log.info("refresh", msg, **kw)
    except Exception:
        pass


def update(h, full=False):
    """Put the framebuffers on the panel: nothing, a partial update or a full
    refresh (see the module doc). `h` is the render hash R1's screen returned.
    Returns {"did", "why", "ms", "boxes", "partials"} for the log."""
    from lib.epd import display

    guard(display)
    t0 = _ms()
    st = load_state()
    new = (display._framebuffer_black, display._framebuffer_red)
    old = None if full or h == st.get("hash") else load_frame()
    did, why = decide(h == st.get("hash"), old, new, partial_on(), st.get("partials", 0), cap(), full)
    if st.get("outside") and did == "full" and why == "no saved frame":
        why = "panel drawn outside refresh.update()"
    st.pop("outside", None)
    boxes = []
    pull = panel = None
    if did == "partial":
        try:
            panel, send, pull, boxes = partial_update(old[0], new[0])
            if pull > SLOW_PULL_MS:
                # the session didn't take the table and the panel played its own
                # waveform, with the old frame in the red RAM: repair with a full refresh
                did, why = "full", "slow partial pull (%d ms): repaired" % pull
        except Exception as e:
            did, why = "full", "partial failed: %r" % (e,)
    if did == "full":
        full_refresh(display)
    if did != "none":
        save_frame(new[0], new[1])
        st["partials"] = st.get("partials", 0) + 1 if did == "partial" else 0
    st["hash"] = h
    save_state(st)
    ms = _since(t0)
    r = {"did": did, "why": why, "ms": ms, "boxes": boxes, "partials": st["partials"]}
    if pull is not None:
        r["pull_ms"] = pull  # the partial pull itself
        r["panel_ms"] = panel  # session open + send + pull + power down
    _log(did, why=why, ms=ms, pull_ms=pull, partials=st["partials"])
    return r
