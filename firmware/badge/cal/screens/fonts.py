"""Fonts for the calendar screens (R1, R3). Pure at import: no lvgl, host-tested.

Two kinds of font:

* LVGL's built-in Montserrat Medium in the nine sizes the flashed firmware has
  (BOARD_SIZES: 14, 16, 24, 28, 32, 36, 40, 44, 48), ASCII plus ° and •.
  A style is `(size, bold)`: heavier weights are drawn "faux bold", the same
  text again 1 px further right, `bold` times.
* Runtime fonts (R3, D-42): `.bin` files in /data/fonts/ made by
  firmware/tools/build_calendar_fonts.js (real Medium, SemiBold and Bold at 18
  and 20 px; ASCII plus ° · – — • … ↻), loaded once per boot with the
  firmware's own lvgl.binfont_create_from_buffer (lib/smooth_text.py). A
  style is `(size, bold, face)`, face "m", "sb" or "b". If a file is missing
  or doesn't load, the text is drawn in the built-in FALLBACK size (smaller,
  so it never overflows what was measured), faux bold for SemiBold and Bold.

| Mockup (docs/design)            | Here                       |
|---------------------------------|----------------------------|
| ExtraBold 30 (TO DO)            | 32, bold 2                 |
| ExtraBold 40 (DECEMBER)         | 40, bold 2                 |
| Medium 40 (2026)                | 40                         |
| ExtraBold 48/56 (titles)        | 48, bold 2                 |
| ExtraBold 20 (!)                | 24, bold 1                 |
| ExtraBold 28 (1 2 3)            | 28, bold 1                 |
| Medium 18 (task)                | 16 (Josh: fine; 18 cuts more titles) |
| Medium 16 (checklist item)      | 16                         |
| Bold 18 (groups, weekdays, bar) | Bold 18 (runtime)          |
| SemiBold 18 (times, count, more)| SemiBold 18 (runtime)      |
| Medium 18 (footer)              | Medium 18 (runtime)        |
| SemiBold 22 (day number)        | 24                         |
| SemiBold 22 + Medium 20 (setup steps) | 24, bold 1 + 24      |
| Medium 20 (Network, setup footer) | Medium 20 (runtime)      |
| Bold 24 (SSID, password)        | 24, bold 1                 |
| Bold 18 (red notice bar)        | Bold 18 (runtime)          |
| Bold 26 (address)               | 28, bold 1                 |
| Medium 22 (body text)           | 24                         |

Text the fonts can't draw is replaced before it's measured or drawn
(`clean()`): accented letters lose their accents, typographic punctuation
becomes ASCII, and anything else (emoji, CJK) is dropped.
"""

from cal.screens import metrics as _m

# The sizes the badge's firmware really has (`dir(lvgl)` on the board,
# 2026-12-12). firmware/lvgl_billboard_badge/lv_conf.h turns on every even size
# from 8 to 48, but the flashed build only has these; the simulator has more,
# so a style outside this set would draw in the sim and crash on the badge.
BOARD_SIZES = (14, 16, 24, 28, 32, 36, 40, 44, 48)

# Runtime fonts (R3): (size, face) -> file in FONT_DIR. FALLBACK: the built-in
# size drawn instead when a file is missing (faux bold 1 for "sb" and "b").
FONT_DIR = "/data/fonts/"
FILES = {
    (18, "m"): "montserrat-18-medium.bin",
    (18, "sb"): "montserrat-18-semibold.bin",
    (18, "b"): "montserrat-18-bold.bin",
    (20, "m"): "montserrat-20-medium.bin",
}
FALLBACK = {18: 16, 20: 16}

# Styles: (size, faux-bold px) built in, or (size, 0, face) runtime (R3).
# Names follow the mockups' roles.
TITLE = (32, 2)  # TO DO
COUNT = (18, 0, "sb")  # 15 open
GROUP = (18, 0, "b")  # OVERDUE, TODAY · SAT DEC 12
TASK = (16, 0)  # Josh: fine at 16; at 18 a title on the busy screen gets cut
ITEM = (16, 0)  # checklist items (D-25: 16 px)
META = (18, 0, "sb")  # 3:30 PM, Nov 28
BANG = (24, 1)  # the priority-5 "!"
MORE = (18, 0, "sb")  # + 6 more in TickTick
FOOT = (18, 0, "m")  # Changed 7:00 AM
FOOT_LONG = (16, 0)  # Updated 12:00 PM · Next 6:00 PM (D-37) when FOOT doesn't fit
BANNER = (18, 0, "b")  # OFFLINE · list from 7:00 AM
MONTH = (40, 2)  # DECEMBER
YEAR = (40, 0)  # 2026
WEEKDAY = (18, 0, "b")  # MON
DAY = (24, 0)  # day numbers
H1 = (48, 2)  # Set up Wi-Fi, Charge me, Connect TickTick
STEP_N = (28, 1)  # the numbers in the black circles
STEP = (24, 1)  # SemiBold 22
STEP_SUB = (24, 0)
VALUE = (24, 1)  # Calendar-3F2, 48213907
LABEL = (20, 0, "m")  # Network, Password
NOTE = (18, 0, "b")  # the red notice bar
SMALL = (20, 0, "m")  # setup footer
URL = (28, 1)
BODY = (24, 0)

# Characters the built-in font has, besides ASCII: degree and bullet. "·"
# (U+00B7) isn't in the font: it's drawn as the bullet "•" (U+2022).
_EXTRA = "°•"
DOT = "•"
ELLIPSIS = "..."  # "…" (U+2026) isn't in the built-in font

_MAP = {
    "·": DOT, "…": "...", "–": "-", "—": "-", "‒": "-", "−": "-",
    "‐": "-", "‑": "-", "‘": "'", "’": "'", "‚": "'", "‛": "'",
    "“": '"', "”": '"', "„": '"', "′": "'", "″": '"', "«": '"',
    "»": '"', "‹": "'", "›": "'", "×": "x", "÷": "/", "µ": "u",
    "μ": "u", "Ω": "Ohm", "Ω": "Ohm", "±": "+/-", " ": " ", " ": " ",
    " ": " ", " ": " ", " ": " ", "ß": "ss", "æ": "ae", "Æ": "AE",
    "œ": "oe", "Œ": "OE", "ø": "o", "Ø": "O", "ł": "l", "Ł": "L",
    "ð": "d", "Ð": "D", "þ": "th", "Þ": "Th", "ı": "i", "€": "EUR",
    "£": "GBP", "¥": "JPY", "©": "(c)", "®": "(R)", "™": "TM",
    "½": "1/2", "¼": "1/4", "¾": "3/4", "•": DOT, "°": "°",
    "\t": " ", "\n": " ", "\r": " ",
}
# Latin-1 and Latin Extended-A letters with accents -> the plain letter
_ACCENTS = (
    ("ÀÁÂÃÄÅĀĂĄ", "A"),
    ("àáâãäåāăąª", "a"),
    ("ÇĆĈĊČ", "C"), ("çćĉċč", "c"),
    ("ĎĐ", "D"), ("ďđ", "d"),
    ("ÈÉÊËĒĔĖĘĚ", "E"),
    ("èéêëēĕėęě", "e"),
    ("ĜĞĠĢ", "G"), ("ĝğġģ", "g"),
    ("ĤĦ", "H"), ("ĥħ", "h"),
    ("ÌÍÎÏĨĪĬĮİ", "I"),
    ("ìíîïĩīĭį", "i"),
    ("Ĵ", "J"), ("ĵ", "j"), ("Ķ", "K"), ("ķ", "k"),
    ("ĹĻĽĿ", "L"), ("ĺļľŀ", "l"),
    ("ÑŃŅŇ", "N"), ("ñńņň", "n"),
    ("ÒÓÔÕÖŌŎŐ", "O"),
    ("òóôõöōŏőº", "o"),
    ("ŔŖŘ", "R"), ("ŕŗř", "r"),
    ("ŚŜŞŠ", "S"), ("śŝşš", "s"),
    ("ŢŤŦ", "T"), ("ţťŧ", "t"),
    ("ÙÚÛÜŨŪŬŮŰŲ", "U"),
    ("ùúûüũūŭůűų", "u"),
    ("Ŵ", "W"), ("ŵ", "w"), ("ÝŶŸ", "Y"), ("ýÿŷ", "y"),
    ("ŹŻŽ", "Z"), ("źżž", "z"),
)
for _chars, _plain in _ACCENTS:
    for _c in _chars:
        _MAP[_c] = _plain
del _chars, _plain, _c


def clean(s):
    """`s` with only characters the built-in font can draw (see the module doc).

    Never empty for a non-empty title that had nothing drawable: returns "?"."""
    out = []
    for ch in s:
        o = ord(ch)
        if 32 <= o < 127:
            out.append(ch)
        elif ch in _MAP:
            out.append(_MAP[ch])
        # anything else (emoji, variation selectors, CJK...) is dropped
    t = " ".join("".join(out).split())  # collapse the spaces a dropped emoji leaves
    if not t and s.strip():
        return "?"
    return t


def key(style):
    """The metrics key of a style: the size for a built-in font, "18b" for a runtime one."""
    if len(style) > 2:
        return "%d%s" % (style[0], style[2])
    return style[0]


_cache = {}


def _tables(k):
    """{char: advance} and {char: glyph index + 32} for one font, and its
    metrics.KERN bytes, built once. Kerning pairs are looked up in the bytes
    (bytes.find runs in C) and remembered: building a dict of every pair took
    ~0.1 ms a pair on the badge, ~0.5 s a screen."""
    t = _cache.get(k)
    if t is None:
        chars = _m.RCHARS if isinstance(k, str) else _m.CHARS
        adv = {}
        idx = {}
        a = _m.ADV[k]
        for i, ch in enumerate(chars):
            adv[ch] = a[i]
            idx[ch] = i + 32
        t = _cache[k] = (adv, idx, _m.KERN[k], {}, a[0])
    return t


def _kern(ks, memo, a, b):
    """The kerning of the pair (glyph indexes + 32) from KERN's 3-byte records."""
    key = a << 8 | b
    v = memo.get(key)
    if v is None:
        pat = bytes((a, b))
        pos = ks.find(pat)
        while pos >= 0 and pos % 3:  # only whole records
            pos = ks.find(pat, pos + 1)
        v = memo[key] = ks[pos + 2] - 80 if pos >= 0 else 0
    return v


def text_width(s, style):
    """Width in px of `s` (already clean()ed) drawn in `style`, as LVGL measures
    it (lv.text_get_width: advances plus kerning), plus the faux-bold offset."""
    adv, idx, ks, memo, space = _tables(key(style))
    w = 0
    prev = 0
    for ch in s:
        w += adv.get(ch, space)
        i = idx.get(ch, 0)
        if prev and i:
            w += _kern(ks, memo, prev, i)
        prev = i
    return w + (style[1] if s else 0)


def cut(s, style, max_w):
    """`s` cut to fit `max_w` px, ending in "..." when cut (plan 2.3: LVGL's DOTS
    mode draws the same three dots; the built-in font has no "…")."""
    if text_width(s, style) <= max_w:
        return s
    lo, hi = 0, len(s) - 1  # the longest prefix (lo chars) that fits with "..."
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if text_width(s[:mid].rstrip() + ELLIPSIS, style) <= max_w:
            lo = mid
        else:
            hi = mid - 1
    if lo == 0:
        return ELLIPSIS if text_width(ELLIPSIS, style) <= max_w else ""
    return s[:lo].rstrip() + ELLIPSIS


def line_height(style):
    return _m.LINE[key(style)][0]


def y_offset(style):
    """How far to move an LVGL label down so its capitals land where the
    mockups' (Pillow, ascender-anchored) text does: Montserrat's ascender is
    0.968 em and its cap height 0.700 em. `style` or a built-in size."""
    if isinstance(style, int):
        style = (style, 0)
    return int(0.268 * style[0] + 0.5) - _m.LINE[key(style)][1]


# ------------------------------------------------------------------ loading (badge, simulator)

_loaded = {}  # (size, face) -> the LVGL font, or None when it didn't load (once per boot)


def loaded(size, face):
    """The runtime font for (size, face), loaded on first use; None if its file is
    missing or doesn't load (then the caller falls back). Imports lvgl."""
    k = (size, face)
    if k not in _loaded:
        from lib import smooth_text

        _loaded[k] = smooth_text.load_font(FONT_DIR + FILES[k], None)
    return _loaded[k]


def lv_font(style):
    """(LVGL font, faux-bold px) to draw `style` with. Imports lvgl."""
    import lvgl as lv

    if len(style) > 2:
        f = loaded(style[0], style[2])
        if f is not None:
            return f, style[1]
        return (getattr(lv, "font_montserrat_%d" % FALLBACK[style[0]]),
                style[1] + (style[2] != "m"))
    return getattr(lv, "font_montserrat_%d" % style[0]), style[1]


def preload():
    """Load every runtime font now (main.py may call it once per boot)."""
    for size, face in FILES:
        loaded(size, face)
