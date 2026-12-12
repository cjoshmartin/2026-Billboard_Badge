#!/usr/bin/env python3
"""Concept sketches for the calendar case, its folding stand and the wall dock (docs/case-plan.md).

Three PNGs, to scale, using the badge's real coordinates from
hardware/back_cover/billboard_back_cover.py and keepouts.json (mm, origin =
bezel centre, X as seen from the FRONT, +Y up):

    case-back-sketch.png   the case seen from the BACK (so X is mirrored)
    case-dock-sketch.png   the wall dock: the side the case slides onto, and the wall side
    case-side-sketch.png   side views: on the dock on the wall, and on a desk at 20 degrees

Concept drawings for the plan, not the model. The OpenSCAD model in
hardware/calendar_case/ is the source of truth once phase E1 exists.

    .venv/bin/python docs/design/tools/make_case_sketch.py --fonts <dir with Montserrat-*.ttf>
"""

import argparse
import math
import os

from PIL import Image, ImageDraw, ImageFont

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
FONTS = None
INK, MUTED, LINE, RED, BG, FILL = (20, 20, 20), (120, 120, 120), (200, 200, 200), (214, 40, 40), (255, 255, 255), (238, 236, 230)
BLUE, ORANGE, GREEN, DOCK_FILL = (40, 90, 200), (255, 170, 60), (40, 140, 80), (214, 232, 218)

# Real geometry (mm), front-view coordinates
COVER = (-116.0, 116.0, -85.6, 108.3)   # outer footprint, 232 x 194
PCB = (-112.8, 112.8, 55.76, 105.76)     # 225.6 x 50 strip, sticks out 22.2 above the bezel
LANYARD = [(-106.8, 99.74), (106.8, 99.74)]
RESET = (-13.0, 96.0)
BOOT = (-39.25, 84.0)
USER_A = (-106.8, 70.0)
UPDATE = (106.8, 87.0)                   # SW6, GPIO15: "update now" (silkscreen says Menu -), wakes the chip
USB = (-8.92, 0.92, 55.0, 62.93)
USB_WINDOW = (-13.0, 5.0, 12.0, 57.0)
J1 = (-78.9, -70.6, 58.25, 67.45)
PWR = (-94.0, -86.3, 67.4, 76.57)

# Proposed (E1 decides the final numbers)
BATTERY = (-25.0, 25.0, -66.0, -6.0)    # 505060P: 50 x 60, between the leg arms, below the USB-C window
HINGE_Y = 29.0                           # hinge axis, 115 mm above the bottom edge
LEG_ARMS = (38.0, 12.0)                  # arm centre |x| and width
LEG_BOTTOM = -82.0
DT_X, DT_W, DT_TOP = 78.0, 8.4, 48.0     # dovetail grooves at x = +-78, 8.4 wide, closed (the stop) at y = 48
DOCK = (-96.0, 96.0, -84.0, 50.0)        # the dock's outline, behind the case, below the PCB band
DOCK_PADS = [(-60.0, 20.0), (60.0, 20.0), (-60.0, -55.0), (60.0, -55.0)]  # Command strip centres (wall side)
STRIP = (16.0, 46.0)                     # plain Command strip, placeholder size (E0 picks)
USB_SLOT = (-15.0, 7.0, DOCK[2], DOCK[3])  # the dock's slot for the USB-C plug and cable, open at the bottom


def font(weight, size):
    return ImageFont.truetype(os.path.join(FONTS, f"Montserrat-{weight}.ttf"), size)


S = 3.0       # px per mm
M = 70        # margin px


def label(d, xy, text, size=15, fill=INK, weight="SemiBold", anchor="la"):
    d.text(xy, text, font=font(weight, size), fill=fill, anchor=anchor)


def make_view(mirror, ox=M, oy=M):
    def P(x, y):
        x = -x if mirror else x
        return (ox + (x - COVER[0]) * S, oy + (COVER[3] - y) * S)

    def R(d, r, **kw):
        a, b = P(r[0], r[3]), P(r[1], r[2])
        box = [min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])]
        d.rectangle(box, **kw)
        return box
    return P, R


def hexes(d, P, region, avoid):
    r = 5.5
    dx, dy = r * 1.9, r * 1.65
    y, row = region[2] + r, 0
    while y < region[3] - r:
        x = region[0] + r + (dx / 2 if row % 2 else 0)
        while x < region[1] - r:
            if not any(a[0] - r < x < a[1] + r and a[2] - r < y < a[3] + r for a in avoid):
                cx, cy = P(x, y)
                pts = [(cx + r * S * 0.82 * math.cos(math.radians(60 * k + 30)),
                        cy + r * S * 0.82 * math.sin(math.radians(60 * k + 30))) for k in range(6)]
                d.polygon(pts, fill=BG, outline=LINE)
            x += dx
        y += dy
        row += 1


def callouts(d, x_text, y_start, items):
    y = y_start
    for pt, text, color, sub in items:
        d.line([pt, (x_text - 6, y + 9)], fill=color, width=1)
        label(d, (x_text, y), text, 15, color, "Bold")
        if sub:
            label(d, (x_text, y + 19), sub, 13, MUTED, "Medium")
        y += 58


def sketch_back():
    w = int((COVER[1] - COVER[0]) * S + 2 * M + 360)
    h = int((COVER[3] - COVER[2]) * S + 2 * M + 40)
    img = Image.new("RGB", (w, h), BG)
    d = ImageDraw.Draw(img)
    P, R = make_view(mirror=True)
    label(d, (M, 20), "Calendar case, seen from the back (concept, to scale)", 20, weight="Bold")
    x0, y0 = P(COVER[1], COVER[3])
    x1, y1 = P(COVER[0], COVER[2])
    d.rounded_rectangle([x0, y0, x1, y1], radius=int(3 * S), fill=FILL, outline=INK, width=3)

    grooves = [(s * DT_X - DT_W / 2, s * DT_X + DT_W / 2, COVER[2], DT_TOP) for s in (-1, 1)]
    arms = [(s * LEG_ARMS[0] - LEG_ARMS[1] / 2 - 2, s * LEG_ARMS[0] + LEG_ARMS[1] / 2 + 2, LEG_BOTTOM - 2, HINGE_Y + 6) for s in (-1, 1)]
    foot = (-LEG_ARMS[0] - 8, LEG_ARMS[0] + 8, LEG_BOTTOM - 2, LEG_BOTTOM + 14)
    solid = arms + [foot, USB_WINDOW, (-122, 122, 50, 112), (BATTERY[0] - 3, BATTERY[1] + 3, BATTERY[2] - 3, BATTERY[3] + 3),
                    (-122, 122, COVER[2] - 2, COVER[2] + 6)] + [(g[0] - 3, g[1] + 3, g[2], g[3] + 3) for g in grooves]
    hexes(d, P, (COVER[0] + 4, COVER[1] - 4, COVER[2] + 4, COVER[3] - 4), solid)

    R(d, PCB, outline=MUTED, width=1)
    for g in grooves:   # dovetail grooves: open at the bottom, closed at the top (the stop)
        R(d, g, fill=DOCK_FILL, outline=GREEN, width=3)
        gx0, gy0 = P(g[0], g[3])
        gx1, _ = P(g[1], g[3])
        d.line([gx0, gy0, gx1, gy0], fill=GREEN, width=6)
    bb = R(d, BATTERY, outline=BLUE, width=3)
    label(d, ((bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2 - 10), "505060P", 14, BLUE, anchor="mm")
    label(d, ((bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2 + 9), "bay", 13, BLUE, "Medium", anchor="mm")
    R(d, J1, fill=BLUE)
    R(d, USB_WINDOW, fill=BG, outline=INK, width=2)
    R(d, USB, fill=INK)
    for s in (-1, 1):
        R(d, (s * LEG_ARMS[0] - LEG_ARMS[1] / 2, s * LEG_ARMS[0] + LEG_ARMS[1] / 2, LEG_BOTTOM, HINGE_Y), fill=(60, 60, 60))
        R(d, (s * LEG_ARMS[0] - 9, s * LEG_ARMS[0] + 9, HINGE_Y - 3, HINGE_Y + 5), fill=INK)
    R(d, (-LEG_ARMS[0] - LEG_ARMS[1] / 2, LEG_ARMS[0] + LEG_ARMS[1] / 2, LEG_BOTTOM, LEG_BOTTOM + 10), fill=(60, 60, 60))
    for s in (-1, 1):
        R(d, (s * LEG_ARMS[0] - 7, s * LEG_ARMS[0] + 7, LEG_BOTTOM + 1, LEG_BOTTOM + 9), fill=ORANGE)
    for (x, y) in LANYARD:
        cx, cy = P(x, y)
        d.ellipse([cx - 4 * S, cy - 4 * S, cx + 4 * S, cy + 4 * S], fill=BG, outline=INK, width=2)
    for pt in (RESET, BOOT):
        cx, cy = P(*pt)
        d.ellipse([cx - 1.5 * S, cy - 1.5 * S, cx + 1.5 * S, cy + 1.5 * S], fill=INK)
    # Top-edge pads: a printed lever from each switch up to a push pad on the case's top edge
    for pt in (USER_A, UPDATE):   # routed inward, round the lanyard bosses at x = +-106.8
        ax, ay = P(*pt)
        px = pt[0] - math.copysign(16, pt[0])
        bx, by = P(px, pt[1])
        _, ty = P(px, COVER[3])
        d.line([ax, ay, bx, by], fill=RED, width=5)
        d.line([bx, by, bx, ty + 2], fill=RED, width=5)
        d.rectangle([bx - 16, ty - 8, bx + 16, ty + 2], fill=RED)
        d.ellipse([ax - 10, ay - 10, ax + 10, ay + 10], outline=RED, width=3)
    R(d, PWR, outline=MUTED, width=2)

    lx = x1 + 34
    callouts(d, lx, y0 - 4, [
        (P(-DT_X, 0), "Dovetail grooves (2)", GREEN, "slide down onto the wall dock; stop at top"),
        (P(*USER_A), "Top-edge pads: User A + update", RED, "levers to the top edge; work in the dock"),
        (P(*RESET), "RESET + BOOT paper-clip holes", INK, "slide it out of the dock to reach them"),
        (P(-4, 40), "USB-C window", INK, "lines up with the dock's cable slot"),
        (P(-LEG_ARMS[0], HINGE_Y), "Print-in-place hinge", INK, "stop at ~40 deg = 20 deg lean"),
        (P(LEG_ARMS[0], -30), "U-shaped leg, folded flush", INK, "TPU feet; clears the dock"),
        (P(0, -36), "Battery bay", BLUE, "505060P between the leg arms"),
        (P(60, -40), "1.2 mm back, hex cut-outs", INK, "as light as stays stiff (old: 119 cm3)"),
        (P(-90, 72), "Power switch (covered)", MUTED, None),
    ])
    d.line([M, y1 + 18, M + 50 * S, y1 + 18], fill=INK, width=3)
    label(d, (M + 50 * S + 8, y1 + 9), "50 mm", 13, INK, "Medium")
    return img


def dashed_rect(d, box, color=LINE, dash=7):
    x0, y0, x1, y1 = box
    for t in range(int(x0), int(x1), dash * 2):
        d.line([t, y0, min(t + dash, x1), y0], fill=color, width=2)
        d.line([t, y1, min(t + dash, x1), y1], fill=color, width=2)
    for t in range(int(y0), int(y1), dash * 2):
        d.line([x0, t, x0, min(t + dash, y1)], fill=color, width=2)
        d.line([x1, t, x1, min(t + dash, y1)], fill=color, width=2)


def sketch_dock():
    pw = int((COVER[1] - COVER[0]) * S)
    w = 2 * pw + 3 * M
    h = int((COVER[3] - COVER[2]) * S + 2 * M + 60)
    img = Image.new("RGB", (w, h), BG)
    d = ImageDraw.Draw(img)
    label(d, (M, 18), "Wall dock (concept, to scale): stays on the wall; the case slides down onto it", 20, weight="Bold")
    for panel, (title, wall_side) in enumerate((("Case side (facing you)", False), ("Wall side", True))):
        ox = M + panel * (pw + M)
        P, R = make_view(mirror=wall_side, ox=ox, oy=M + 20)
        label(d, (ox, M + 2), title, 16, INK, "Bold")
        a, b = P(COVER[0], COVER[3]), P(COVER[1], COVER[2])
        dashed_rect(d, [min(a[0], b[0]), a[1], max(a[0], b[0]), b[1]])
        label(d, (min(a[0], b[0]) + 6, a[1] + 6), "case outline", 12, MUTED, "Medium")
        dk = R(d, DOCK, fill=DOCK_FILL, outline=GREEN, width=3)
        if not wall_side:
            R(d, USB_SLOT, fill=(250, 250, 248), outline=INK, width=2)  # a channel, not a slot: floor on the wall side
            for s in (-1, 1):
                R(d, (s * DT_X - DT_W / 2, s * DT_X + DT_W / 2, DOCK[2], DOCK[3] - 2), fill=GREEN)
                label(d, P(s * DT_X, DOCK[3] + 7), "tongue", 13, GREEN, "Bold", anchor="mm")
            label(d, P(-2, DOCK[3] + 7), "USB-C channel", 13, INK, "Bold", anchor="mm")
            label(d, P(-4, DOCK[2] - 7), "cable out", 13, INK, "Bold", anchor="mm")
        else:
            a2, b2 = P(USB_SLOT[0], USB_SLOT[3]), P(USB_SLOT[1], USB_SLOT[2])
            dashed_rect(d, [min(a2[0], b2[0]), a2[1], max(a2[0], b2[0]), b2[1]], color=MUTED, dash=5)
            label(d, P(-4, -20), "channel", 11, MUTED, "Medium", anchor="mm")
            label(d, P(-4, -26), "(hidden)", 11, MUTED, "Medium", anchor="mm")
            for (x, y) in DOCK_PADS:
                R(d, (x - STRIP[0] / 2, x + STRIP[0] / 2, y - STRIP[1] / 2, y + STRIP[1] / 2), fill=(255, 225, 225), outline=RED, width=3)
            label(d, P(-60, -55 - STRIP[1] / 2 - 8), "Command strips (4)", 13, RED, "Bold", anchor="mm")
            p0, p1 = P(DOCK[0] + 4, 46), P(DOCK[1] - 4, 46)
            d.line([p0, p1], fill=MUTED, width=1)
            label(d, P(30, 42), "level line", 12, MUTED, "Medium", anchor="mm")
        label(d, (dk[0], dk[3] + 22), f"{DOCK[1] - DOCK[0]:.0f} x {DOCK[3] - DOCK[2]:.0f} mm, ~6 mm thick (proposed)", 13, MUTED, "Medium")
    return img


def sketch_side():
    W, H = 1260, 600
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    label(d, (30, 20), "Side views (concept, to scale): in the wall dock, and on a desk", 20, weight="Bold")
    s, T, DT = 2.0, 17.0, 6.0
    hgt = COVER[3] - COVER[2]
    hinge_h = HINGE_Y - COVER[2]

    wx, base = 110, 500
    d.rectangle([wx - 22, 80, wx - 10, base + 30], fill=(225, 225, 225))
    label(d, (wx - 16, base + 50), "wall", 14, MUTED, anchor="mm")
    dock_y0 = base - (DOCK[3] - COVER[2]) * s
    dock_y1 = base - (DOCK[2] - COVER[2]) * s
    for py in (DOCK_PADS[0][1], DOCK_PADS[2][1]):
        y = base - (py - COVER[2]) * s
        d.rectangle([wx - 10, y - STRIP[1] / 2 * s, wx - 6, y + STRIP[1] / 2 * s], fill=(255, 205, 205), outline=RED)
    d.rectangle([wx - 6, dock_y0, wx - 6 + DT * s, dock_y1], fill=DOCK_FILL, outline=GREEN, width=3)
    cx = wx - 6 + DT * s
    d.rectangle([cx, base - hgt * s, cx + T * s, base], outline=INK, width=3, fill=FILL)
    py0 = base - (USB_WINDOW[3] - COVER[2]) * s
    d.rectangle([cx - 5, py0, cx + 4, py0 + 40], fill=(90, 90, 90))
    d.line([(cx - 1, py0 + 40), (cx - 1, dock_y1 + 30)], fill=(90, 90, 90), width=4)
    tx = cx + T * s + 20
    label(d, (tx, dock_y0 + 10), "slide down onto the dock", 14, GREEN, "Bold")
    label(d, (tx, dock_y0 + 30), "lift up to take it off", 13, MUTED, "Medium")
    label(d, (tx, dock_y0 + 64), "USB-C cable runs down", 14, INK, "Bold")
    label(d, (tx, dock_y0 + 84), "the dock's channel: charge docked", 13, MUTED, "Medium")
    label(d, (tx, dock_y0 + 118), "Command strips hold", 14, RED, "Bold")
    label(d, (tx, dock_y0 + 138), "the dock; it stays up", 13, MUTED, "Medium")

    ox, oy = 760, base
    d.line([560, oy, 1230, oy], fill=INK, width=3)
    label(d, (580, oy + 12), "desk", 14, MUTED)
    a = math.radians(20)
    up = (math.sin(a), -math.cos(a))
    nrm = (math.cos(a), math.sin(a))

    def Q(along, depth):
        return (ox + (up[0] * along + nrm[0] * depth) * s, oy + (up[1] * along + nrm[1] * depth) * s)
    d.polygon([Q(0, 0), Q(hgt, 0), Q(hgt, T), Q(0, T)], fill=FILL, outline=INK)
    label(d, Q(hgt * 0.55, -12), "display", 13, MUTED, "Medium", anchor="mm")
    hinge = Q(hinge_h, T)
    hx_mm, hy_mm = (hinge[0] - ox) / s, (oy - hinge[1]) / s
    foot_x = hx_mm + math.sqrt(max(0, 115 ** 2 - hy_mm ** 2))
    foot = (ox + foot_x * s, oy)
    d.line([hinge, foot], fill=(60, 60, 60), width=9)
    d.rectangle([foot[0] - 9, oy - 5, foot[0] + 9, oy], fill=ORANGE)
    d.ellipse([hinge[0] - 7, hinge[1] - 7, hinge[0] + 7, hinge[1] + 7], fill=INK)
    d.line([(ox, oy), (ox, oy - 230)], fill=LINE, width=1)
    label(d, (ox - 120, oy - 222), "20 deg lean", 14, INK, "Bold")
    label(d, (hinge[0] + 14, hinge[1] - 22), "hinge + stop", 14, INK, "Bold")
    label(d, ((hinge[0] + foot[0]) / 2 + 16, (hinge[1] + foot[1]) / 2), "leg ~115 mm", 14, INK, "Bold")
    label(d, (foot[0] + 14, oy - 26), "TPU foot", 13, INK, "Bold")
    label(d, (foot[0] - 40, oy + 12), f"foot ~{foot_x:.0f} mm behind", 13, MUTED, "Medium")
    return img


def main():
    global FONTS
    ap = argparse.ArgumentParser()
    ap.add_argument("--fonts", required=True)
    FONTS = ap.parse_args().fonts
    for name, img in (("case-back-sketch.png", sketch_back()), ("case-dock-sketch.png", sketch_dock()),
                      ("case-side-sketch.png", sketch_side())):
        path = os.path.join(OUT, name)
        img.save(path, optimize=True)
        print("wrote", os.path.relpath(path))


if __name__ == "__main__":
    main()
