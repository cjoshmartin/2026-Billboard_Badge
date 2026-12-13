"""R2: choosing nothing / a partial update / a full refresh (cal/screens/refresh.py)."""

import sys
import types

import pytest

from cal.screens import refresh as R

PLANE = R.PLANE


def planes(black=(), red=()):
    """(black, red) planes with the given byte offsets set to 0xFF."""
    b, r = bytearray(PLANE), bytearray(PLANE)
    for i in black:
        b[i] = 0xFF
    for i in red:
        r[i] = 0xFF
    return b, r


BASE = planes(black=[120 * 10 + 5, 120 * 600 + 3], red=[120 * 200 + 70])


# ---------------------------------------------------------------- decide()

def test_nothing_changed():
    assert R.decide(True, BASE, BASE, True, 0, 8) == ("none", "same hash")
    # a different hash but the same pixels (e.g. an input that isn't drawn)
    assert R.decide(False, BASE, planes(black=[120 * 10 + 5, 120 * 600 + 3], red=[120 * 200 + 70]),
                    True, 0, 8) == ("none", "same pixels")


def test_text_only_change_is_partial():
    new = (bytearray(BASE[0]), bytearray(BASE[1]))
    new[0][120 * 630 + 4] = 0x3C  # the footer's text
    assert R.decide(False, BASE, new, True, 0, 8) == ("partial", "black and white only")


def test_change_touching_red_is_full():
    new = (bytearray(BASE[0]), bytearray(BASE[1]))
    new[1][120 * 300 + 70] = 0xFF  # today's cell moved
    assert R.decide(False, BASE, new, True, 0, 8)[0] == "full"
    # a red pixel turning black (an overdue task done) also touches red
    new = (bytearray(BASE[0]), bytearray(BASE[1]))
    new[1][120 * 200 + 70] = 0
    new[0][120 * 200 + 70] = 0xFF
    assert R.decide(False, BASE, new, True, 0, 8) == ("full", "red changed")


def test_no_saved_frame_is_full():
    assert R.decide(False, None, BASE, True, 0, 8) == ("full", "no saved frame")


def test_midnight_wake_is_full():
    assert R.decide(True, BASE, BASE, True, 0, 8, full=True) == ("full", "forced")


def test_cap():
    new = (bytearray(BASE[0]), bytearray(BASE[1]))
    new[0][120 * 630 + 4] = 0x3C
    assert R.decide(False, BASE, new, True, 7, 8)[0] == "partial"
    assert R.decide(False, BASE, new, True, 8, 8) == ("full", "cap of 8 partial updates")
    assert R.decide(False, BASE, new, False, 0, 8) == ("full", "partial updates off")


# ---------------------------------------------------------------- boxes

def test_changed_boxes():
    a = bytearray(PLANE)
    b = bytearray(PLANE)
    for y in (630, 631, 632):
        b[y * 120 + 3] = 1
        b[y * 120 + 40] = 1
    b[100 * 120 + 0] = 1
    assert R.changed_boxes(a, b) == [(0, 100, 8, 1), (24, 630, 38 * 8, 3)]
    assert R.changed_boxes(a, a) == []
    assert R.changed_rows(a, b) == [100, 630, 631, 632]


# ---------------------------------------------------------------- files

def test_frame_roundtrip_missing_and_corrupt(tmp_path):
    p = str(tmp_path / "last_frame.bin")
    assert R.load_frame(p) is None  # missing
    R.save_frame(BASE[0], BASE[1], p)
    got = R.load_frame(p)
    assert got == (BASE[0], BASE[1])
    assert not (tmp_path / "last_frame.bin.tmp").exists()
    with open(p, "wb") as f:  # cut short (power lost mid-write, say)
        f.write(bytes(BASE[0]) + bytes(100))
    assert R.load_frame(p) is None
    with open(p, "wb") as f:  # too long
        f.write(bytes(2 * PLANE + 1))
    assert R.load_frame(p) is None


def test_state_roundtrip_and_corrupt(tmp_path):
    p = str(tmp_path / "refresh.json")
    assert R.load_state(p) == {"v": 1, "hash": None, "partials": 0}
    R.save_state({"v": 1, "hash": "abc", "partials": 3}, p)
    assert R.load_state(p)["partials"] == 3
    with open(p, "w") as f:
        f.write("{not json")
    assert R.load_state(p)["hash"] is None


# ---------------------------------------------------------------- update(), with a fake panel

@pytest.fixture
def panel(tmp_path, monkeypatch):
    """A fake lib.epd display and panel drivers; files in tmp_path."""
    disp = types.SimpleNamespace(_framebuffer_black=bytearray(BASE[0]), _framebuffer_red=bytearray(BASE[1]),
                                 update=lambda *a, **k: None)
    fake = types.ModuleType("lib.epd")
    fake.display = disp
    monkeypatch.setitem(sys.modules, "lib.epd", fake)
    import lib

    monkeypatch.setattr(lib, "epd", fake, raising=False)
    calls = []
    monkeypatch.setattr(R, "full_refresh", lambda d: calls.append("full"))

    def partial(film, new):
        calls.append(("partial", bytes(film) == bytes(BASE[0]) if not calls else None))
        return (900, 150, 600, [(24, 630, 8, 1)])

    monkeypatch.setattr(R, "partial_update", partial)
    monkeypatch.setattr(R, "FRAME_PATH", str(tmp_path / "last_frame.bin"))
    monkeypatch.setattr(R, "STATE_PATH", str(tmp_path / "refresh.json"))
    monkeypatch.setattr(R, "_dev", lambda: {"partial_updates": True})  # the partial path (off by default, D-40)
    return disp, calls


def _footer(disp, v):
    disp._framebuffer_black[120 * 630 + 4] = v


def test_update_sequence(panel):
    disp, calls = panel
    r = R.update("h1")
    assert (r["did"], r["why"]) == ("full", "no saved frame") and calls == ["full"]
    assert R.update("h1")["did"] == "none" and calls == ["full"]  # same hash: panel untouched
    _footer(disp, 0x3C)
    r = R.update("h2")
    assert r["did"] == "partial" and r["boxes"] == [(24, 630, 8, 1)] and r["partials"] == 1 and r["pull_ms"] == 600
    for i in range(R.CAP - 1):
        _footer(disp, i + 1)
        assert R.update("h%d" % (i + 3))["did"] == "partial"
    _footer(disp, 0x55)
    r = R.update("cap")
    assert (r["did"], r["why"]) == ("full", "cap of %d partial updates" % R.CAP) and r["partials"] == 0
    # today's cell moves: red changes -> full
    disp._framebuffer_red[120 * 300 + 70] = 0xFF
    assert R.update("tomorrow")["why"] == "red changed"
    # the 00:05 wake
    assert R.update("tomorrow", full=True)["why"] == "forced"
    # a corrupt saved frame -> full
    with open(R.FRAME_PATH, "wb") as f:
        f.write(b"short")
    _footer(disp, 0x11)
    assert R.update("after-corrupt")["why"] == "no saved frame"


def test_slow_pull_and_errors_fall_back_to_full(panel, monkeypatch):
    disp, calls = panel
    R.update("a")
    monkeypatch.setattr(R, "partial_update", lambda f, n: (34000, 100, 33500, []))
    _footer(disp, 1)
    r = R.update("b")
    assert r["did"] == "full" and r["why"].startswith("slow partial pull")

    def boom(f, n):
        raise RuntimeError("panel stuck busy")

    monkeypatch.setattr(R, "partial_update", boom)
    _footer(disp, 2)
    r = R.update("c")
    assert r["did"] == "full" and "panel stuck busy" in r["why"]


def test_switch_overrides(monkeypatch):
    monkeypatch.setattr(R, "_dev", lambda: {"partial_updates": False, "partial_cap": 3})
    assert R.partial_on() is False and R.cap() == 3
    monkeypatch.setattr(R, "_dev", lambda: {})
    assert R.partial_on() == R.PARTIAL and R.cap() == R.CAP


def test_footer_follows_the_switch(monkeypatch):
    from cal import screens

    monkeypatch.setattr(screens, "FOOTER", None)
    monkeypatch.setattr(R, "_dev", lambda: {"partial_updates": False})
    assert screens.footer_mode() == "changed"
    monkeypatch.setattr(R, "_dev", lambda: {"partial_updates": True})
    assert screens.footer_mode() == "updated"


# ---------------------------------------------------------------- the guard: outside panel writes

def _guarded_panel(panel, monkeypatch):
    disp, calls = panel
    disp.update = lambda *a, **k: calls.append("stock update")
    # update()'s own full refresh goes through display.update() too, as on the badge
    monkeypatch.setattr(R, "full_refresh", lambda d: (setattr(R, "_ours", True), d.update(),
                                                      setattr(R, "_ours", False), calls.append("full")))
    return disp, calls


def test_outside_full_draw_forces_a_full_refresh(panel, monkeypatch):
    """The bug found on the badge: W1's setup screen was refreshed on the panel
    (display.update(), not refresh.update()); the next calendar update must not
    be a partial on top of it."""
    disp, calls = _guarded_panel(panel, monkeypatch)
    assert R.update("cal")["did"] == "full"
    _footer(disp, 1)
    assert R.update("cal2")["did"] == "partial"
    assert R.load_frame() is not None
    # someone else draws and refreshes the panel (W1's portal, a script...)
    disp._framebuffer_red[5] = 0xFF
    disp.update()
    assert R.load_frame() is None and R.load_state()["hash"] is None
    # the calendar comes back with exactly the frame saved before: still full
    disp._framebuffer_red[5] = 0
    _footer(disp, 2)
    r = R.update("cal3")
    assert (r["did"], r["why"]) == ("full", "panel drawn outside refresh.update()")
    # and from then on partial updates work again
    _footer(disp, 3)
    assert R.update("cal4")["did"] == "partial"


def test_outside_draw_with_the_same_hash_is_not_skipped(panel, monkeypatch):
    disp, calls = _guarded_panel(panel, monkeypatch)
    R.update("same")
    disp.update()  # the panel now shows something else
    assert R.update("same")["did"] == "full"  # not "same hash"


def test_own_full_refresh_keeps_the_frame(panel, monkeypatch):
    disp, calls = _guarded_panel(panel, monkeypatch)
    R.update("a", full=True)
    assert "stock update" in calls and R.load_frame() is not None
    assert not R.load_state().get("outside")


def test_guard_is_installed_once(monkeypatch):
    calls = []
    d = types.SimpleNamespace(update=lambda *a, **k: calls.append(1))
    monkeypatch.setattr(R, "forget", lambda outside=False: calls.append("forget"))
    R.guard(d)
    R.guard(d)
    d.update()
    assert calls == ["forget", 1]


def test_drawing_a_screen_installs_the_guard():
    """cal/screens/draw.py (every R1 screen, W1's setup screen included) guards the display."""
    import os

    src = open(os.path.join(os.path.dirname(R.__file__), "draw.py")).read()
    assert "_refresh.guard(display)" in src


def test_default_is_full_refreshes_only(panel, monkeypatch):
    """D-40: partial updates are off by default; a text-only change is a full refresh,
    no change is nothing, and the footer uses D-35's "Changed" time."""
    from cal import screens

    disp, calls = panel
    monkeypatch.setattr(R, "_dev", lambda: {})
    assert R.PARTIAL is False and R.partial_on() is False
    R.update("a")
    assert R.update("a")["did"] == "none"
    _footer(disp, 7)
    assert R.update("b")["why"] == "partial updates off"
    monkeypatch.setattr(screens, "FOOTER", None)
    assert screens.footer_mode() == "changed"
