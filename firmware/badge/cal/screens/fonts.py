"""Fonts for the calendar screens (R1). Pure: no lvgl import, host-tested.

The badge's firmware has LVGL's built-in Montserrat (one weight, Medium) in
only nine sizes: 14, 16, 24, 28, 32, 36, 40, 44, 48 (BOARD_SIZES; the plan's
"8 to 48" is the lv_conf.h in the repo, not the flashed build), ASCII only
plus LVGL's symbols. The mockups (docs/design/) use five weights and sizes in
between, so each style maps to the closest size the badge has, and the heavier
weights are drawn "faux bold": the same text again, 1 px further right, `bold`
times. No fonts were added (the brief: ask Josh first).

| Mockup                       | Here               |
|------------------------------|--------------------|
| ExtraBold 30 (TO DO)         | 32, bold 2         |
| ExtraBold 40 (DECEMBER)      | 40, bold 2         |
| Medium 40 (2026)             | 40                 |
| ExtraBold 48/56 (titles)     | 48, bold 2         |
| ExtraBold 20 (!)             | 24, bold 1         |
| ExtraBold 28 (1 2 3)         | 28, bold 1         |
| Medium 18 (task)             | 16                 |
| Medium 15 (checklist item)   | 14                 |
| Bold/SemiBold 14 (groups...) | 14, bold 1 / 14    |
| SemiBold 22 (day number)     | 24                 |
| SemiBold 22 + Medium 20 (setup steps) | 24, bold 1 + 24 |
| Medium 20 (Network)          | 16                 |
| Bold 24 (SSID, password)     | 24, bold 1         |
| Bold 26 (address)            | 28, bold 1         |
| Medium 22 (body text)        | 24                 |
| Bold/SemiBold/Medium 16      | 16, bold 1 / 16    |

Text the font can't draw is replaced before it's measured or drawn
(`clean()`): accented letters lose their accents, typographic punctuation
becomes ASCII, and anything else (emoji, CJK) is dropped.
"""

from cal.screens import metrics as _m

# The sizes the badge's firmware really has (`dir(lvgl)` on the board,
# 2026-12-12). firmware/lvgl_billboard_badge/lv_conf.h turns on every even size
# from 8 to 48, but the flashed build only has these; the simulator has more,
# so a style outside this set would draw in the sim and crash on the badge.
BOARD_SIZES = (14, 16, 24, 28, 32, 36, 40, 44, 48)

# Styles: (size, faux-bold px). Names follow the mockups' roles.
TITLE = (32, 2)  # TO DO
COUNT = (14, 0)  # 15 open
GROUP = (14, 1)  # OVERDUE, TODAY · SAT DEC 12
TASK = (16, 0)
ITEM = (14, 0)  # checklist items (D-25)
META = (14, 0)  # 3:30 PM, Nov 28
BANG = (24, 1)  # the priority-5 "!"
MORE = (14, 1)  # + 6 more in TickTick
FOOT = (14, 0)  # Updated 12:00 PM · Next 6:00 PM
BANNER = (14, 1)  # OFFLINE · list from 7:00 AM
MONTH = (40, 2)  # DECEMBER
YEAR = (40, 0)  # 2026
WEEKDAY = (14, 1)  # MON
DAY = (24, 0)  # day numbers
H1 = (48, 2)  # Set up Wi-Fi, Charge me, Connect TickTick
STEP_N = (28, 1)  # the numbers in the black circles
STEP = (24, 1)  # SemiBold 22
STEP_SUB = (24, 0)
VALUE = (24, 1)  # Calendar-3F2, 48213907
LABEL = (16, 0)  # Network, Password
NOTE = (16, 1)  # the red notice bar
SMALL = (16, 0)  # setup footer
URL = (28, 1)
BODY = (24, 0)

# Characters the built-in font has, besides ASCII: degree and bullet. "·"
# (U+00B7) isn't in the font: it's drawn as the bullet "•" (U+2022).
_EXTRA = "°•"
DOT = "•"
ELLIPSIS = "..."  # "…" (U+2026) isn't in the font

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


_cache = {}


def _tables(size):
    """{char: advance} and {pair: kerning} for one size, built once (dict lookups
    are much faster on the badge than str.find over a non-ASCII string)."""
    t = _cache.get(size)
    if t is None:
        adv = {}
        a = _m.ADV[size]
        for i, ch in enumerate(_m.CHARS):
            adv[ch] = a[i]
        ks = _m.KERN[size]
        kern = {}
        for i in range(0, len(ks), 3):
            kern[ks[i] << 16 | ks[i + 1]] = ks[i + 2] - 80
        t = _cache[size] = (adv, kern, a[0])
    return t


def text_width(s, style):
    """Width in px of `s` (already clean()ed) drawn in `style`, as LVGL measures
    it (lv.text_get_width: advances plus kerning), plus the faux-bold offset."""
    size, bold = style
    adv, kern, space = _tables(size)
    w = 0
    prev = -1
    for ch in s:
        w += adv.get(ch, space)
        o = ord(ch)
        if prev >= 0:
            w += kern.get(prev << 16 | o, 0)
        prev = o
    return w + (bold if s else 0)


def cut(s, style, max_w):
    """`s` cut to fit `max_w` px, ending in "..." when cut (plan 2.3: LVGL's DOTS
    mode draws the same three dots; the font has no "…")."""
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
    return _m.LINE[style[0]][0]


def y_offset(size):
    """How far to move an LVGL label down so its capitals land where the
    mockups' (Pillow, ascender-anchored) text does: Montserrat's ascender is
    0.968 em and its cap height 0.700 em."""
    return int(0.268 * size + 0.5) - _m.LINE[size][1]
