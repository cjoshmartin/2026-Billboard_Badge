"""The setup screen on the panel (docs/design/screen-03 and -04).

Uses R1's screens.wifi_setup(ssid, password, notice) when it exists (C-4).
Until then, a plain-text placeholder drawn with the framebuf 8x8 font
(display.black.text, blown up) and the QR from qr.py.
"""

import asyncio

from cal.portal import qr

W, H = 960, 672


def ascii_text(s):
    """The 8x8 font is ASCII only."""
    return "".join(c if 32 <= ord(c) < 127 else ("'" if c in "‘’" else "?") for c in s)


def wrap(text, width):
    lines, line = [], ""
    for word in text.split(" "):
        trial = (line + " " + word).strip()
        if len(trial) > width and line:
            lines.append(line)
            line = word
        else:
            line = trial
    if line:
        lines.append(line)
    return lines


def big_text(fb, text, x, y, scale, color=1):
    """framebuf's 8x8 font, `scale` times larger."""
    import framebuf

    text = ascii_text(text)
    w = 8 * len(text)
    if not w:
        return
    buf = bytearray(w)  # MONO_VLSB: one byte per column of 8 rows
    small = framebuf.FrameBuffer(buf, w, 8, framebuf.MONO_VLSB)
    small.text(text, 0, 0, 1)
    if scale == 1:
        fb.text(text, x, y, color)
        return
    for col in range(w):
        bits = buf[col]
        if not bits:
            continue
        row = 0
        while row < 8:  # one fill_rect per vertical run
            if bits & (1 << row):
                start = row
                while row < 8 and bits & (1 << row):
                    row += 1
                fb.fill_rect(x + col * scale, y + start * scale, scale, (row - start) * scale, color)
            else:
                row += 1


def placeholder(display, ssid, password, notice=None):
    black, red = display.black, display.red
    display.clear()
    big_text(black, "Set up Wi-Fi", 48, 44, 6)
    x, y = 48, 140  # the text column ends before the QR at x = 600 (34 chars at scale 2)
    for line in ("1. Scan the code with your", "   phone's camera, or join:"):
        big_text(black, line, x, y, 2)
        y += 24
    y += 12
    big_text(black, "Network", x + 48, y + 4, 2)
    big_text(black, ssid, x + 192, y, 3)
    y += 38
    big_text(black, "Password", x + 48, y + 4, 2)
    big_text(black, password, x + 192, y, 3)
    y += 52
    for line in ("2. The setup page opens by", "   itself. Pick your Wi-Fi", "   and type its password.", "",
                 "3. The calendar loads."):
        big_text(black, line, x, y, 2)
        y += 24
    if notice:
        y += 22
        lines = wrap(ascii_text(notice), 32)[:3]
        red.fill_rect(x - 12, y - 12, 540, 24 * len(lines) + 20, 1)
        for line in lines:
            big_text(red, line, x, y, 2, 0)
            big_text(black, line, x, y, 2, 0)
            y += 24
    # QR, framed, on the right
    black.rect(600, 120, 312, 312, 1)
    black.rect(601, 121, 310, 310, 1)
    qr.draw(black, qr.wifi_string(ssid, password), 604, 124, 304)
    big_text(black, "Scan to join", 612, 452, 2)
    black.fill_rect(48, 594, 864, 1, 1)
    big_text(black, "Setup closes in 10 min if nobody joins.", 48, 610, 2)
    big_text(black, "To open it again: hold User A and press RESET.", 48, 638, 2)


def draw(ssid, password, notice=None):
    """Draw into the framebuffers. Returns which drawer was used."""
    try:
        from cal import screens

        fn = screens.wifi_setup
    except (ImportError, AttributeError):
        fn = None
    if fn:
        fn(ssid, password, notice)
        return "screens.wifi_setup"
    from lib.epd import display

    placeholder(display, ssid, password, notice)
    return "placeholder"


async def refresh():
    """Push the framebuffers to the panel (a full refresh, ~34 s with red) and
    wait for it to finish, without blocking the other portal tasks."""
    from lib.epd import display

    task = asyncio.create_task(display.run())
    try:
        display.update()
        await asyncio.sleep(0.2)
        while not display.is_done_updating():
            await asyncio.sleep(0.25)
    finally:
        task.cancel()
