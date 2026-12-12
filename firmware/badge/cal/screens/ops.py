"""Draw operations and the render hash (R1). Pure: no lvgl, host-tested.

Every screen is first built as a list of plain tuples ("ops"); `draw.py` turns
them into LVGL objects. The ops are exactly what lands on the panel, so their
hash is the render hash (C-4): the same inputs give the same ops and the same
hash, and any input that changes a pixel (date, visible rows, banner, battery
level, the footer's text) changes an op.

    ("box",    x, y, w, h, color, why)          filled rectangle
    ("frame",  x, y, w, h, t, color, why)       rectangle outline, t px thick
    ("circle", x, y, d, color, why)             filled circle, d px across
    ("text",   x, y, s, style, color, why)      s's left edge at x; y as in the mockups
    ("qr",     x, y, size, data, why)           QR code of `data` in a size x size square

Coordinates follow docs/design/tools/make_mockups.py (Pillow, inclusive
rectangles turned into x, y, w, h). `why` says why something is red (D-7:
today, overdue, priority; plus offline, notice, draft, battery_low): the
tests check red never appears for any other reason.
"""

from cal.screens import fonts as F

WHITE, BLACK, RED = 0, 1, 2
VERSION = "r1.1"  # bump when draw.py changes how the same ops look


def box(x, y, w, h, color=BLACK, why=""):
    return ("box", x, y, w, h, color, why)


def frame(x, y, w, h, t, color=BLACK, why=""):
    return ("frame", x, y, w, h, t, color, why)


def circle(x, y, d, color=BLACK, why=""):
    return ("circle", x, y, d, color, why)


def text(x, y, s, style, color=BLACK, why="", align="l"):
    """Text with its left edge at x ("l"), its right edge at x ("r") or centred on x ("c")."""
    if align != "l":
        w = F.text_width(s, style)
        x = x - w if align == "r" else x - w // 2
    return ("text", x, y, s, style, color, why)


def qr(x, y, size, data, why=""):
    return ("qr", x, y, size, data, why)


def _ser(o, out):
    if isinstance(o, (tuple, list)):
        out.append("(")
        for i in o:
            _ser(i, out)
            out.append(",")
        out.append(")")
    elif isinstance(o, str):
        out.append("%d'%s" % (len(o), o))  # not repr(): it differs between the two Pythons
    elif o is None or isinstance(o, (bool, int)):
        out.append(str(o))
    else:
        raise TypeError("can't hash %r" % (o,))


def serialize(ops):
    """A stable text form of the ops: identical on CPython and MicroPython."""
    out = [VERSION, ":("]
    for op in ops:
        _ser(op, out)
        out.append(",")
    out.append(")")
    return "".join(out)


def render_hash(ops):
    """16 hex digits of SHA-256 over serialize(ops) (fits RTC memory, C-6).
    Hashed op by op, so no one big string is built on the badge."""
    import hashlib
    import binascii

    h = hashlib.sha256((VERSION + ":(").encode())
    for op in ops:
        out = []
        _ser(op, out)
        out.append(",")
        h.update("".join(out).encode())
    h.update(b")")
    return binascii.hexlify(h.digest()[:8]).decode()


def bbox(op):
    """(x, y, w, h) an op may paint, for the red-region checks. Text gets its
    line box (LVGL's line height, moved like draw.py moves it)."""
    k = op[0]
    if k == "box":
        return op[1:5]
    if k == "frame":
        return op[1:5]
    if k == "circle":
        return (op[1], op[2], op[3], op[3])
    if k == "text":
        s, style = op[3], op[4]
        dy = F.y_offset(style[0])
        return (op[1], op[2] + dy, F.text_width(s, style) + 2, F.line_height(style))
    if k == "qr":
        return (op[1], op[2], op[3], op[3])
    raise ValueError(k)


def color_of(op):
    k = op[0]
    if k == "box":
        return op[5]
    if k == "frame":
        return op[6]
    if k == "circle":
        return op[4]
    if k == "text":
        return op[5]
    return BLACK
