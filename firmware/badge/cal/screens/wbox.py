"""The weather box under the month grid (X1, D-43). Pure: no lvgl, host-tested.

It fills R3's reserved space, month.WEATHER_BOX (x 416..934, y 584..647):

    [icon]  86°   Manila            H 93°
                  at 6:00 PM        L 79°

Black only (no grey on this panel). A value we don't have (data older than a
day, or not today's) is a drawn dash, so the built-in fonts don't need "—".
`b` is cal.weather.box()'s dict; None draws nothing.
"""

from cal.screens import fonts as F
from cal.screens import month as M
from cal.screens import ops as O

X0, Y0, W, H = M.WEATHER_BOX
X1 = X0 + W - 1  # 934
ICON = 44
ICON_Y = Y0 + (H - ICON) // 2  # 594
TEMP = (48, 2)
TEMP_X = X0 + ICON + 14  # 474
MID_X = TEMP_X + 112  # 586: room for "-12°" and "102°"
CITY = (18, 0, "b")
AT = (18, 0, "m")
HL = (24, 1)
GAP = 16
DASH_W = 22


def _y(style, top):
    """The op y that puts a text's line box at `top`."""
    return top - F.y_offset(style)


def icon_ops(kind, x, y):
    """A 44 x 44 black icon: sun, cloud, rain, storm, fog, snow."""
    b = lambda dx, dy, w, h: O.box(x + dx, y + dy, w, h)
    c = lambda dx, dy, d: O.circle(x + dx, y + dy, d)

    def cloud(dy):
        return [c(2, 16 + dy, 16), c(11, 5 + dy, 24), c(25, 10 + dy, 18), c(28, 16 + dy, 16),
                b(10, 22 + dy, 26, 10)]

    if kind == "sun":
        return [c(12, 12, 20), b(20, 0, 4, 8), b(20, 36, 4, 8), b(0, 20, 8, 4), b(36, 20, 8, 4),
                b(6, 6, 5, 5), b(33, 6, 5, 5), b(6, 33, 5, 5), b(33, 33, 5, 5)]
    if kind == "fog":
        return [b(2, 8, 40, 4), b(6, 17, 36, 4), b(2, 26, 40, 4), b(8, 35, 30, 4)]
    if kind == "rain":
        return cloud(-6) + [b(10, 31, 4, 10), b(20, 34, 4, 10), b(30, 31, 4, 10)]
    if kind == "snow":
        out = cloud(-6)
        for dx, dy in ((7, 31), (18, 35), (29, 31)):
            out += [b(dx, dy + 3, 9, 3), b(dx + 3, dy, 3, 9)]
        return out
    if kind == "storm":
        return cloud(-6) + [b(23, 26, 6, 8), b(16, 33, 13, 4), b(16, 37, 6, 7)]
    return cloud(2)  # "cloud"


def ops(b):
    """The box's ops for weather.box()'s dict (None: nothing)."""
    if not b:
        return []
    out = []
    if b.get("note") == "not_found":
        out.append(O.text(X0, _y(CITY, Y0 + 10), F.cut("Can't find " + F.clean(b["city"]), CITY, W), CITY))
        out.append(O.text(X0, _y(AT, Y0 + 34), "Check the city on the setup page.", AT))
        return out
    if b.get("icon"):
        out += icon_ops(b["icon"], X0, ICON_Y)
    # the "now" temperature, big; a dash when we don't have it
    top = Y0 + (H - F.line_height(TEMP)) // 2
    if b.get("now"):
        out.append(O.text(TEMP_X, _y(TEMP, top), b["now"], TEMP))
        mid = max(MID_X, TEMP_X + F.text_width(b["now"], TEMP) + GAP)
    else:
        out.append(O.box(TEMP_X + 4, Y0 + H // 2 - 3, 40, 6))
        mid = MID_X
    # high and low, right-aligned in two rows
    rows = (Y0 + 4, Y0 + H - 4 - F.line_height(HL))
    right_w = 0
    for (lbl, v), top in zip((("H", b.get("high")), ("L", b.get("low"))), rows):
        if v:
            s = lbl + " " + v
            right_w = max(right_w, F.text_width(s, HL))
            out.append(O.text(X1, _y(HL, top), s, HL, align="r"))
        else:
            w = F.text_width(lbl + " ", HL) + DASH_W
            right_w = max(right_w, w)
            out.append(O.text(X1 - w, _y(HL, top), lbl, HL))
            out.append(O.box(X1 - DASH_W, top + F.line_height(HL) // 2 - 1, DASH_W, 4))
    # the city and when "now" was measured
    room = X1 - right_w - GAP - mid
    out.append(O.text(mid, _y(CITY, Y0 + 8), F.cut(F.clean(b["city"]), CITY, room), CITY))
    if b.get("at"):
        out.append(O.text(mid, _y(AT, Y0 + 36), F.cut("at " + b["at"], AT, room), AT))
    return out
