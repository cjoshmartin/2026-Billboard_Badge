"""Draw ops (cal/screens/ops.py) into the display's framebuffers with LVGL (R1).

The only screens module that imports lvgl and lib.epd. It never starts a
panel refresh: it fills `display._framebuffer_black/_red` through LVGL's flush
(lib/epd.py: red if R >= 128 and G, B < 128, black if all < 128, else white),
then draws QR codes straight into the planes. R2's refresh.update() sends them.
"""

import lvgl as lv

from lib.epd import display
from cal.screens import fonts as F
from cal.screens import qr as Q
from cal.screens import refresh as _refresh

# Any process that draws a screen also gets R2's guard: a panel refresh that
# doesn't go through refresh.update() drops the saved frame (refresh.guard()).
_refresh.guard(display)

_RGB = (0xFFFFFF, 0x000000, 0xFF0000)


def _color(c):
    return lv.color_hex(_RGB[c])


def _obj(parent, x, y, w, h):
    o = lv.obj(parent)
    o.remove_style_all()
    o.set_pos(x, y)
    o.set_size(w, h)
    return o


def _text(scr, x, y, s, style, color):
    font, bold = F.lv_font(style)  # a runtime .bin font, or the built-in fallback (R3)
    y += F.y_offset(style)
    for dx in range(bold + 1):  # faux bold: the same text again, 1 px further right
        lbl = lv.label(scr)
        lbl.set_text(s)
        lbl.set_style_text_font(font, 0)
        lbl.set_style_text_color(_color(color), 0)
        lbl.set_pos(x + dx, y)


def _qr(x, y, size, data):
    m = Q.encode(data)
    n = len(m)
    box = size // (n + 8)  # 4 modules of quiet zone each side
    off = (size - box * (n + 8)) // 2 + 4 * box
    black, red = display.black, display.red
    black.fill_rect(x, y, size, size, 0)
    red.fill_rect(x, y, size, size, 0)
    for r in range(n):
        row = m[r]
        for c in range(n):
            if row[c]:
                black.fill_rect(x + off + c * box, y + off + r * box, box, box, 1)


def render(ops):
    """Replace the LVGL screen with `ops` and render it into the framebuffers."""
    scr = lv.screen_active()
    scr.clean()
    scr.remove_flag(lv.obj.FLAG.SCROLLABLE)
    scr.set_style_bg_color(_color(0), 0)
    scr.set_style_bg_opa(lv.OPA.COVER, 0)
    late = []
    for op in ops:
        k = op[0]
        if k == "box":
            o = _obj(scr, op[1], op[2], op[3], op[4])
            o.set_style_bg_color(_color(op[5]), 0)
            o.set_style_bg_opa(lv.OPA.COVER, 0)
        elif k == "frame":
            o = _obj(scr, op[1], op[2], op[3], op[4])
            o.set_style_border_width(op[5], 0)
            o.set_style_border_color(_color(op[6]), 0)
            o.set_style_border_opa(lv.OPA.COVER, 0)
        elif k == "circle":
            o = _obj(scr, op[1], op[2], op[3], op[3])
            o.set_style_radius(lv.RADIUS_CIRCLE, 0)
            o.set_style_bg_color(_color(op[4]), 0)
            o.set_style_bg_opa(lv.OPA.COVER, 0)
        elif k == "text":
            _text(scr, op[1], op[2], op[3], op[4], op[5])
        elif k == "qr":
            late.append(op)
    scr.invalidate()
    display.refresh_lvgl()
    for op in late:
        _qr(op[1], op[2], op[3], op[4])
