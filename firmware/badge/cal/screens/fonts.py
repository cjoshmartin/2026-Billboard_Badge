"""Fonts for the calendar screens (R1). Pure: no lvgl import, host-tested.

The firmware has LVGL's built-in Montserrat (one weight, Medium) in every even
size from 8 to 48 (firmware/lvgl_billboard_badge/lv_conf.h), ASCII only plus
LVGL's symbols. The mockups (docs/design/) use five weights and a few odd
sizes, so each style maps to the closest built-in size, and the heavier weights
are drawn "faux bold": the same text twice, the second copy `bold` px to the
right. No fonts were added (the brief: ask Josh first).

| Mockup                  | Here                         |
|-------------------------|------------------------------|
| ExtraBold 30 (TO DO)    | 30, bold 2                   |
| ExtraBold 40 (DECEMBER) | 40, bold 2                   |
| ExtraBold 48 (Set up)   | 48, bold 2                   |
| ExtraBold 56 (Charge me)| 48, bold 2                   |
| ExtraBold 20 (!)        | 20, bold 2                   |
| ExtraBold 28 (1 2 3)    | 28, bold 1                   |
| Bold 14 (group, MON)    | 14, bold 1                   |
| Bold 16/20/24/26        | 16/20/24/26, bold 1          |
| SemiBold 22 (day number)| 22, bold 1                   |
| SemiBold 14/16/22       | 14/16/22, regular            |
| Medium 14/18/20/22/40   | same size, regular           |
| Medium 15 (checklist)   | 16, regular                  |

Text the font can't draw is replaced before it's measured or drawn
(`clean()`): accented letters lose their accents, typographic punctuation
becomes ASCII, and anything else (emoji, CJK) is dropped.
"""

from cal.screens import metrics as _m

# Styles: (size, faux-bold px). Names follow the mockups' roles.
TITLE = (30, 2)  # TO DO
COUNT = (14, 0)  # 15 open
GROUP = (14, 1)  # OVERDUE, TODAY · SAT DEC 12
TASK = (18, 0)
ITEM = (16, 0)  # checklist items (D-25)
META = (14, 0)  # 3:30 PM, Nov 28
BANG = (20, 2)  # the priority-5 "!"
MORE = (14, 1)  # + 6 more in TickTick
FOOT = (14, 0)  # Updated 12:00 PM · Next 6:00 PM
BANNER = (14, 1)  # OFFLINE · list from 7:00 AM
MONTH = (40, 2)  # DECEMBER
YEAR = (40, 0)  # 2026
WEEKDAY = (14, 1)  # MON
DAY = (22, 1)  # day numbers
H1 = (48, 2)  # Set up Wi-Fi, Charge me, Connect TickTick
STEP_N = (28, 1)  # the numbers in the black circles
STEP = (22, 0)  # SemiBold 22
STEP_SUB = (20, 0)
VALUE = (24, 1)  # Calendar-3F2, 48213907
LABEL = (20, 0)  # Network, Password
NOTE = (16, 1)  # the red notice bar
SMALL = (16, 0)  # setup footer
URL = (26, 1)
BODY = (22, 0)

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


_kern_cache = {}


def _kern(size):
    k = _kern_cache.get(size)
    if k is None:
        s = _m.KERN[size]
        k = {}
        for i in range(0, len(s), 3):
            k[s[i:i + 2]] = ord(s[i + 2]) - 80
        _kern_cache[size] = k
    return k


def text_width(s, style):
    """Width in px of `s` (already clean()ed) drawn in `style`, as LVGL measures
    it (lv.text_get_width: advances plus kerning), plus the faux-bold offset."""
    size, bold = style
    adv = _m.ADV[size]
    chars = _m.CHARS
    kern = _kern(size)
    w = 0
    prev = None
    for ch in s:
        i = chars.find(ch)
        w += adv[i] if i >= 0 else adv[0]
        if prev is not None:
            w += kern.get(prev + ch, 0)
        prev = ch
    return w + (bold if s else 0)


def cut(s, style, max_w):
    """`s` cut to fit `max_w` px, ending in "..." when cut (D-2.3: LVGL's DOTS mode
    draws the same three dots; the font has no "…")."""
    if text_width(s, style) <= max_w:
        return s
    n = len(s)
    while n > 0:
        t = s[:n].rstrip() + ELLIPSIS
        if text_width(t, style) <= max_w:
            return t
        n -= 1
    return ELLIPSIS if text_width(ELLIPSIS, style) <= max_w else ""


def line_height(style):
    return _m.LINE[style[0]][0]


def y_offset(size):
    """How far to move an LVGL label down so its capitals land where the
    mockups' (Pillow, ascender-anchored) text does: Montserrat's ascender is
    0.968 em and its cap height 0.700 em."""
    return int(0.268 * size + 0.5) - _m.LINE[size][1]
