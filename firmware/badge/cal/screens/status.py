"""The full-screen status screens: Wi-Fi setup, connect TickTick, charge me (R1). Pure.

Layouts from docs/design/tools/make_mockups.py (screen_setup, screen_ticktick,
screen_low_battery). Red only for the automatic-setup notice (screen-04), the
draft bar (screen-05) and the battery level (screen-06), plan section 5.
"""

from cal.screens import fonts as F
from cal.screens import layout as L
from cal.screens import month as M
from cal.screens import ops as O
from cal.screens import qr as Q

W, H = 960, 672

# screen-05 is a draft until spike T0 picks the sign-in route; T1 replaces
# this bar (and the steps' text) once the route is known.
DRAFT_NOTE = "DRAFT: the sign-in route depends on the TickTick spike (docs/spikes)"


def _step(out, n, y, a, b):
    out.append(O.circle(48, y, 41))
    out.append(O.text(68, y + 4, str(n), F.STEP_N, O.WHITE, align="c"))
    out.append(O.text(108, y + 2, a, F.STEP))
    if b:
        out.append(O.text(108, y + 32, b, F.STEP_SUB))


QR_X = 624  # the mockups' 600, moved right for the 24 px step text
QR_BOX = 289


def _qr_box(out, y, data):
    """A framed square with the QR code inside, right-aligned at x = 912."""
    out.append(O.frame(QR_X, y, QR_BOX, QR_BOX, 2))
    out.append(O.qr(QR_X + 4, y + 4, QR_BOX - 8, data))


def wifi_setup_ops(ssid, password, notice=None):
    qr_ssid, qr_password = ssid, password
    ssid, password = F.clean(ssid), F.clean(password)
    out = [O.text(48, 44, "Set up Wi-Fi", F.H1)]
    y = 120
    if notice:
        out.append(O.box(48, y, 473, 35, O.RED, "notice"))
        out.append(O.text(60, y + 6, F.cut(F.clean(notice), F.NOTE, 450), F.NOTE, O.WHITE, "notice"))
        y += 52
    steps = (
        ("Scan the code with your phone's camera.", "Or join this network by hand:"),
        ("The setup page opens by itself.", "Pick your Wi-Fi and type its password."),
        ("The calendar loads.", "This takes about 30 seconds."),
    )
    for i, (a, b) in enumerate(steps, 1):
        _step(out, i, y, a, b)
        y += 78
        if i == 1:
            out.append(O.text(108, y - 14, "Network", F.LABEL))
            out.append(O.text(220, y - 18, F.cut(ssid, F.VALUE, 360), F.VALUE))
            out.append(O.text(108, y + 18, "Password", F.LABEL))
            out.append(O.text(220, y + 14, F.cut(password, F.VALUE, 360), F.VALUE))
            y += 68
    out.append(O.box(48, H - 80, W - 96 + 1, 1))
    out.append(O.text(48, H - 68, "Setup closes in 10 min if nobody joins, then the calendar sleeps.", F.SMALL))
    out.append(O.text(48, H - 40, "To open it again: hold User A and press RESET.", F.SMALL))
    # the QR holds the real strings (they're data, not drawn text)
    _qr_box(out, 120, Q.wifi_string(qr_ssid, qr_password))
    out.append(O.text(QR_X + 12, 120 + QR_BOX + 14, "Scan to join", (24, 0)))
    return out


def connect_ticktick_ops(url, alt_url=None):
    out = [O.text(48, 44, "Connect TickTick", F.H1),
           O.text(48, 120, "Wi-Fi is set up. Now let the calendar read your tasks.", F.BODY)]
    y = 190
    for i, (a, b) in enumerate((
            ("Scan the code, or open the address below.", "Your phone must be on the same Wi-Fi."),
            ("Sign in to TickTick and tap Allow.", "The calendar only asks to read tasks."),
            ("Your month appears here.", "")), 1):
        _step(out, i, y, a, b)
        y += 84
    out.append(O.text(48, y + 10, F.cut(F.clean(url), F.URL, 540), F.URL))
    if alt_url:
        out.append(O.text(48, y + 46, F.cut("or " + F.clean(alt_url), F.STEP_SUB, 540), F.STEP_SUB))
    # The QR uses the IP address when there is one: phones don't all resolve .local
    _qr_box(out, 180, alt_url or url)
    if DRAFT_NOTE:
        out.append(O.box(48, H - 82, W - 96 + 1, 37, O.RED, "draft"))
        out.append(O.text(60, H - 75, F.cut(DRAFT_NOTE, F.NOTE, W - 120), F.NOTE, O.WHITE, "draft"))
    return out


def low_battery_ops(last, pct=None, clock_24h=False):
    """`last`: the local time of the last list, (y, m, d, hh, mm[, ...]) as
    clock.local_now() gives it, or None."""
    bx, by = 330, 170
    out = [O.frame(bx, by, 261, 131, 10),
           O.box(bx + 265, by + 40, 26, 51),
           O.box(bx + 18, by + 18, 33, 95, O.RED, "battery_low"),
           O.text(W // 2, 350, "Charge me", F.H1, align="c")]
    first = ("Battery is at %d %%." % pct) if pct is not None else "The battery is low."
    # I1: it checks for USB once an hour (main.LOW_BATT_RETRY_S); SW6 wakes it at once.
    # The 24 px body font has no arrow glyph, so the button is named by its silkscreen.
    for i, s in enumerate((first + " The calendar has stopped updating.",
                           "Plug in USB-C. It updates within an hour,",
                           "or press the update button (Menu -) to update now.")):
        out.append(O.text(W // 2, 440 + i * 34, s, F.BODY, align="c"))
    if last is not None:
        y, m, d, hh, mm = last[:5]
        s = "Last list: %s %s %s %d" % (L.hhmm_12(hh * 60 + mm, clock_24h), M.WD_ABBR[M.weekday(y, m, d)],
                                         M.MON_ABBR[m - 1], d)
        out.append(O.text(W // 2, H - 60, s, (16, 1), align="c"))
    return out
