#!/usr/bin/env python3
"""Exhibit A: I Was Never Here.

One original 1024x1024 editorial-cartoon picture, rendered with the Python
standard library only: a tiny scanline rasterizer at 2x supersampling plus a
hand-rolled PNG encoder. No Pillow, no network, fully deterministic.
A golden retriever sits proudly in the middle of an exploded sofa cushion,
surrounded by crime-scene evidence markers, insisting it was never here.
"""
import math
import os
import struct
import zlib

S = 2                      # supersample factor
W = H = 1024
CW, CH = W * S, H * S
buf = bytearray(CW * CH * 3)

INK = (66, 38, 24)
TEAL_TOP = (16, 92, 104)
TEAL_BOT = (38, 140, 148)
FLOOR = (146, 92, 54)
FLOOR_D = (116, 68, 38)
SOFA = (205, 62, 52)
SOFA_D = (164, 40, 38)
SOFA_L = (228, 96, 78)
HOLE = (74, 26, 24)
GOLD = (233, 163, 61)
GOLD_D = (196, 116, 34)
GOLD_L = (248, 196, 104)
CREAM = (255, 238, 205)
FLUFF = (255, 248, 232)
FLUFF_SH = (232, 214, 186)
YELLOW = (250, 199, 44)
WHITE = (255, 255, 255)
BLACK = (30, 24, 22)
PINK = (244, 150, 140)
GREY = (150, 158, 166)


def _set(x, y, c):
    if 0 <= x < CW and 0 <= y < CH:
        i = (y * CW + x) * 3
        buf[i], buf[i + 1], buf[i + 2] = c


def rect(x0, y0, x1, y1, c):
    xa, xb = max(0, int(x0 * S)), min(CW, int(x1 * S))
    ya, yb = max(0, int(y0 * S)), min(CH, int(y1 * S))
    row = bytes(c) * max(0, xb - xa)
    for y in range(ya, yb):
        i = (y * CW + xa) * 3
        buf[i:i + len(row)] = row


def ellipse(cx, cy, rx, ry, c):
    ya = max(0, int((cy - ry) * S))
    yb = min(CH, int((cy + ry) * S) + 1)
    for y in range(ya, yb):
        t = ((y / S) - cy) / ry
        if abs(t) >= 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        xa = max(0, int((cx - dx) * S))
        xb = min(CW, int((cx + dx) * S))
        if xb > xa:
            row = bytes(c) * (xb - xa)
            i = (y * CW + xa) * 3
            buf[i:i + len(row)] = row


def disc(cx, cy, r, c):
    ellipse(cx, cy, r, r, c)


def poly(points, c):
    ys = [p[1] for p in points]
    ya = max(0, int(min(ys) * S))
    yb = min(CH, int(max(ys) * S) + 1)
    n = len(points)
    for y in range(ya, yb):
        fy = y / S
        xs = []
        for i in range(n):
            x1, y1 = points[i]
            x2, y2 = points[(i + 1) % n]
            if (y1 <= fy < y2) or (y2 <= fy < y1):
                xs.append(x1 + (fy - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            xa = max(0, int(xs[i] * S))
            xb = min(CW, int(xs[i + 1] * S))
            if xb > xa:
                row = bytes(c) * (xb - xa)
                j = (y * CW + xa) * 3
                buf[j:j + len(row)] = row


def line(x1, y1, x2, y2, w, c):
    dist = math.hypot(x2 - x1, y2 - y1)
    steps = max(1, int(dist * 2))
    for i in range(steps + 1):
        t = i / steps
        disc(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, w / 2, c)


def polyline(points, w, c, close=False):
    pts = list(points) + ([points[0]] if close else [])
    for a, b in zip(pts, pts[1:]):
        line(a[0], a[1], b[0], b[1], w, c)


def ellipse_o(cx, cy, rx, ry, c, w=7, ink=INK):
    ellipse(cx, cy, rx + w / 2, ry + w / 2, ink)
    ellipse(cx, cy, rx, ry, c)


def poly_o(points, c, w=7, ink=INK):
    poly(points, c)
    polyline(points, w, ink, close=True)


def rrect(x0, y0, x1, y1, r, c):
    rect(x0 + r, y0, x1 - r, y1, c)
    rect(x0, y0 + r, x1, y1 - r, c)
    for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                   (x0 + r, y1 - r), (x1 - r, y1 - r)):
        disc(cx, cy, r, c)


def rrect_o(x0, y0, x1, y1, r, c, w=7, ink=INK):
    rrect(x0 - w / 2, y0 - w / 2, x1 + w / 2, y1 + w / 2, r + w / 2, ink)
    rrect(x0, y0, x1, y1, r, c)


def arc(cx, cy, rx, ry, a0, a1, w, c):
    steps = max(8, int(abs(a1 - a0) * 40))
    prev = None
    for i in range(steps + 1):
        a = a0 + (a1 - a0) * i / steps
        p = (cx + rx * math.cos(a), cy + ry * math.sin(a))
        if prev:
            line(prev[0], prev[1], p[0], p[1], w, c)
        prev = p


class RNG:
    def __init__(self, seed):
        self.s = seed & 0xFFFFFFFF

    def next(self):
        self.s = (1664525 * self.s + 1013904223) & 0xFFFFFFFF
        return self.s / 4294967296.0

    def between(self, a, b):
        return a + (b - a) * self.next()


# ---- stroke font (grid 0..4 wide, 0..6 tall, y down) -----------------------
GLYPH = {
    'A': [[(0, 6), (2, 0), (4, 6)], [(0.9, 4), (3.1, 4)]],
    'B': [[(0, 0), (0, 6)], [(0, 0), (2.6, 0), (4, 1.4), (2.6, 3), (0, 3)],
          [(2.6, 3), (4, 4.5), (2.6, 6), (0, 6)]],
    'C': [[(4, 1.2), (2.2, 0), (0.4, 1.6), (0.4, 4.4), (2.2, 6), (4, 4.8)]],
    'D': [[(0, 0), (0, 6)], [(0, 0), (2.4, 0), (4, 2), (4, 4), (2.4, 6), (0, 6)]],
    'E': [[(4, 0), (0, 0), (0, 6), (4, 6)], [(0, 3), (3, 3)]],
    'F': [[(4, 0), (0, 0), (0, 6)], [(0, 3), (3, 3)]],
    'G': [[(4, 1.2), (2.2, 0), (0.4, 1.6), (0.4, 4.4), (2.2, 6), (4, 6),
           (4, 3.6), (2.6, 3.6)]],
    'H': [[(0, 0), (0, 6)], [(4, 0), (4, 6)], [(0, 3), (4, 3)]],
    'I': [[(2, 0), (2, 6)], [(0.6, 0), (3.4, 0)], [(0.6, 6), (3.4, 6)]],
    'L': [[(0, 0), (0, 6), (4, 6)]],
    'M': [[(0, 6), (0, 0), (2, 3), (4, 0), (4, 6)]],
    'N': [[(0, 6), (0, 0), (4, 6), (4, 0)]],
    'O': [[(2, 0), (3.6, 1), (4, 3), (3.6, 5), (2, 6), (0.4, 5), (0, 3),
           (0.4, 1), (2, 0)]],
    'P': [[(0, 6), (0, 0), (2.6, 0), (4, 1.5), (2.6, 3), (0, 3)]],
    'R': [[(0, 6), (0, 0), (2.6, 0), (4, 1.5), (2.6, 3), (0, 3)],
          [(2.2, 3), (4, 6)]],
    'S': [[(4, 1.1), (2.2, 0), (0.4, 1.4), (1.2, 3), (3.2, 3.4), (4, 4.6),
           (2.2, 6), (0, 5)]],
    'T': [[(0, 0), (4, 0)], [(2, 0), (2, 6)]],
    'U': [[(0, 0), (0, 4.2), (2, 6), (4, 4.2), (4, 0)]],
    'V': [[(0, 0), (2, 6), (4, 0)]],
    'W': [[(0, 0), (1, 6), (2, 2.2), (3, 6), (4, 0)]],
    'X': [[(0, 0), (4, 6)], [(4, 0), (0, 6)]],
    'Y': [[(0, 0), (2, 3), (4, 0)], [(2, 3), (2, 6)]],
    '1': [[(1, 1.4), (2.2, 0), (2.2, 6)], [(0.8, 6), (3.6, 6)]],
    '2': [[(0.4, 1.6), (2, 0), (3.6, 1.4), (0.4, 6), (4, 6)]],
    '3': [[(0.4, 0.9), (2.4, 0), (3.6, 1.5), (2.1, 3), (3.6, 4.5),
           (2.4, 6), (0.4, 5.2)]],
    '4': [[(3, 6), (3, 0), (0, 4.2), (4, 4.2)]],
    '5': [[(4, 0), (0.2, 0), (0.2, 2.6), (2.8, 2.6), (4, 4.2), (2.4, 6),
           (0.2, 5.4)]],
    '-': [[(0.4, 3), (3.6, 3)]],
    '!': [[(2, 0), (2, 4.2)]],
    '.': [],
    ' ': [],
}


def text_width(s, size):
    return len(s) * size * 0.78


def draw_text(s, cx, cy, size, c, w=None, angle=0.0):
    """Centred stroke text. size = cap height in px."""
    w = w or max(3.0, size * 0.16)
    unit = size / 6.0
    adv = size * 0.78
    total = adv * len(s) - (adv - 4 * unit)
    ca, sa = math.cos(angle), math.sin(angle)

    def xf(x, y):
        x -= total / 2
        y -= size / 2
        return (cx + x * ca - y * sa, cy + x * sa + y * ca)

    for i, ch in enumerate(s.upper()):
        ox = i * adv
        if ch == '.':
            p = xf(ox + 2 * unit, 5.7 * unit)
            disc(p[0], p[1], w * 0.62, c)
            continue
        if ch == '!':
            p = xf(ox + 2 * unit, 5.7 * unit)
            disc(p[0], p[1], w * 0.62, c)
        for stroke in GLYPH.get(ch, []):
            pts = [xf(ox + gx * unit, gy * unit) for gx, gy in stroke]
            polyline(pts, w, c)


# ---- scene pieces ----------------------------------------------------------
def fluff_cluster(cx, cy, scale, rng, n=9):
    blobs = []
    for _ in range(n):
        a = rng.between(0, math.tau)
        d = rng.between(0, scale * 0.85)
        r = rng.between(scale * 0.34, scale * 0.62)
        blobs.append((cx + d * math.cos(a), cy + d * math.sin(a) * 0.62, r))
    for x, y, r in blobs:
        disc(x, y + r * 0.22, r, FLUFF_SH)
    for x, y, r in blobs:
        disc(x, y, r, FLUFF)
    for x, y, r in blobs[::3]:
        arc(x, y, r * 0.62, r * 0.5, math.pi * 1.05, math.pi * 1.75, 3.5,
            FLUFF_SH)


def evidence_marker(x, y, num):
    poly_o([(x - 34, y + 30), (x, y - 38), (x + 34, y + 30)], YELLOW, 6)
    poly([(x - 34, y + 30), (x, y + 14), (x + 34, y + 30)], (232, 168, 24))
    draw_text(str(num), x, y + 4, 40, BLACK, 7)


def paw_print(x, y, ang, c):
    ca, sa = math.cos(ang), math.sin(ang)

    def rot(dx, dy):
        return (x + dx * ca - dy * sa, y + dx * sa + dy * ca)

    p = rot(0, 8)
    ellipse(p[0], p[1], 17, 13, c)
    for dx, dy in ((-20, -8), (-7, -15), (7, -15), (20, -8)):
        p = rot(dx, dy)
        disc(p[0], p[1], 7.5, c)


def draw():
    rng = RNG(20261216)
    # wall gradient + floor
    for y in range(0, 770, 4):
        t = y / 770
        c = tuple(int(TEAL_TOP[i] + (TEAL_BOT[i] - TEAL_TOP[i]) * t)
                  for i in range(3))
        rect(0, y, 1024, y + 4, c)
    rect(0, 770, 1024, 1024, FLOOR)
    for i, y in enumerate(range(806, 1024, 44)):
        rect(0, y, 1024, y + 5, FLOOR_D)
    for x in range(60, 1024, 170):
        rect(x, 770, x + 5, 1024, FLOOR_D)
    rect(0, 758, 1024, 772, (240, 226, 196))

    # crooked picture frame + tilted clock (the room felt it)
    poly_o([(86, 96), (252, 74), (268, 222), (102, 244)], (250, 240, 214), 8)
    poly([(112, 112), (238, 96), (250, 208), (124, 224)], (168, 214, 220))
    disc(196, 140, 26, YELLOW)
    poly([(124, 224), (176, 168), (214, 196), (238, 178), (250, 208)], (96, 160, 110))

    # rug
    ellipse(512, 912, 470, 104, (38, 104, 122))
    ellipse(512, 912, 420, 86, (52, 128, 146))

    # ---- exploded sofa ------------------------------------------------------
    # backrest
    rrect_o(118, 318, 906, 648, 56, SOFA, 9)
    rrect(150, 348, 496, 560, 40, SOFA_L)
    rrect(528, 348, 874, 560, 40, SOFA_L)
    for bx in (240, 400, 624, 784):
        disc(bx, 452, 11, SOFA_D)
    # seat cushions, one split open
    rrect_o(150, 566, 500, 668, 34, SOFA_D, 8)
    rrect_o(524, 566, 874, 668, 34, SOFA_D, 8)
    # armrests
    rrect_o(84, 452, 212, 700, 48, SOFA, 9)
    rrect_o(812, 452, 940, 700, 48, SOFA, 9)
    ellipse(148, 470, 56, 30, SOFA_L)
    ellipse(876, 470, 56, 30, SOFA_L)
    rect(150, 690, 196, 736, INK)
    rect(828, 690, 874, 736, INK)
    # jagged tear in left back cushion + dark hole
    tear = [(196, 386), (262, 352), (300, 410), (366, 372), (398, 448),
            (452, 428), (430, 516), (356, 492), (318, 548), (252, 500),
            (206, 534), (222, 456)]
    poly_o(tear, HOLE, 7)
    # smaller tear right cushion
    tear2 = [(648, 400), (706, 378), (736, 432), (792, 414), (776, 492),
             (706, 472), (668, 512), (640, 456)]
    poly_o(tear2, HOLE, 7)
    # springs popping out
    for sx, sy in ((322, 452), (700, 446)):
        for i in range(4):  # coil rings poking out of the tears
            arc(sx + i * 26, sy, 15, 22, 0, math.tau, 6, GREY)
    # torn fabric flaps hanging from the tears
    poly_o([(252, 500), (318, 548), (286, 612), (238, 566)], SOFA_D, 6)
    poly_o([(706, 472), (776, 492), (748, 556), (700, 524)], SOFA_D, 6)
    # stuffing bursting from tears
    fluff_cluster(262, 378, 76, rng, 11)
    fluff_cluster(438, 502, 52, rng, 8)
    fluff_cluster(806, 478, 54, rng, 9)
    fluff_cluster(190, 520, 64, rng, 8)
    fluff_cluster(838, 540, 70, rng, 8)
    # airborne fluff + motion arcs
    for cx, cy, sc in ((150, 300, 44), (262, 238, 36), (768, 252, 42),
                       (884, 332, 38), (640, 196, 30), (392, 196, 30),
                       (96, 430, 34), (936, 452, 34)):
        fluff_cluster(cx, cy, sc, rng, 7)
    for cx, cy, r in ((300, 400, 168), (716, 438, 140)):
        arc(cx, cy, r, r * 0.8, math.pi * 1.12, math.pi * 1.62, 7, WHITE)
        arc(cx, cy, r + 34, (r + 34) * 0.8, math.pi * 1.2, math.pi * 1.55,
            6, WHITE)

    # ---- the dog (big, centre, sitting proud) ------------------------------
    # tail sweeping out left, fluffy tip
    poly_o([(356, 806), (238, 856), (196, 812), (268, 744), (368, 730)],
           GOLD_D, 8)
    fluff_cluster(232, 824, 40, rng, 6)
    # haunches
    ellipse_o(368, 780, 118, 128, GOLD, 9)
    ellipse_o(656, 780, 118, 128, GOLD, 9)
    ellipse(344, 806, 66, 84, GOLD_L)
    ellipse(680, 806, 66, 84, GOLD_L)
    # body / chest
    poly_o([(512, 452), (642, 560), (668, 800), (600, 884), (424, 884),
            (356, 800), (382, 560)], GOLD, 9)
    poly([(512, 500), (596, 596), (606, 800), (556, 872), (468, 872),
          (418, 800), (428, 596)], CREAM)
    for i in range(5):  # chest fur zigzag
        y = 596 + i * 52
        polyline([(452, y), (512, y + 30), (572, y)], 6, (238, 214, 168))
    # straight front leg (left) + paw
    rrect_o(414, 640, 486, 876, 34, GOLD, 8)
    ellipse_o(450, 884, 58, 34, GOLD_L, 8)
    for tx in (424, 450, 476):
        line(tx, 866, tx, 892, 5, GOLD_D)
    # raised dismissive paw (right leg bent up)
    poly_o([(586, 620), (700, 556), (748, 600), (646, 700), (592, 700)],
           GOLD, 8)
    ellipse(628, 664, 52, 46, GOLD)   # smooth the elbow joint
    arc(628, 664, 52, 46, math.pi * 0.15, math.pi * 0.85, 7, INK)
    ellipse_o(738, 572, 56, 62, GOLD_L, 8)
    ellipse(738, 588, 26, 20, PINK)
    for dx, dy in ((-34, -34), (-12, -46), (12, -46), (34, -34)):
        disc(738 + dx, 572 + dy, 11, PINK)
    # ears (long, wavy, darker) behind head
    poly_o([(408, 300), (330, 330), (316, 500), (356, 596), (420, 560),
            (436, 420)], GOLD_D, 8)
    poly_o([(616, 300), (694, 330), (708, 500), (668, 596), (604, 560),
            (588, 420)], GOLD_D, 8)
    polyline([(372, 380), (356, 500), (384, 556)], 6, (168, 94, 26))
    polyline([(652, 380), (668, 500), (640, 556)], 6, (168, 94, 26))
    # head
    ellipse_o(512, 402, 158, 146, GOLD, 9)
    ellipse(512, 330, 118, 66, GOLD_L)
    # cheek fluff
    poly([(384, 452), (340, 520), (404, 512), (392, 566), (452, 520),
          (448, 452)], GOLD)
    poly([(640, 452), (684, 520), (620, 512), (632, 566), (572, 520),
          (576, 452)], GOLD)
    # muzzle
    ellipse_o(512, 478, 92, 66, CREAM, 7)
    ellipse_o(512, 440, 40, 28, BLACK, 5)
    ellipse(498, 430, 13, 8, (120, 110, 108))
    # smug asymmetric mouth, one corner hooked up in denial
    arc(512, 476, 58, 36, math.pi * 0.05, math.pi * 0.78, 9, INK)
    line(570, 490, 602, 468, 9, INK)
    disc(602, 468, 6, INK)
    # eyes: half-lidded, side-eye away from the wreckage
    for ex in (442, 582):
        ellipse_o(ex, 386, 34, 30, WHITE, 6)
        disc(ex - 17, 392, 15, BLACK)
        disc(ex - 22, 386, 5, WHITE)
        # heavy innocent lid
        poly([(ex - 36, 372), (ex + 36, 372), (ex + 30, 352), (ex - 30, 352)],
             GOLD)
        arc(ex, 382, 36, 30, math.pi * 1.08, math.pi * 1.92, 8, INK)
    # raised innocent brows, one cocked higher than the other
    arc(442, 344, 40, 20, math.pi * 1.1, math.pi * 1.9, 9, GOLD_D)
    arc(582, 324, 42, 24, math.pi * 1.08, math.pi * 1.92, 10, GOLD_D)
    # faint blush only
    ellipse(402, 462, 22, 11, (246, 190, 152))
    ellipse(622, 462, 22, 11, (246, 190, 152))
    # incriminating fluff: on head, on nose, on raised paw
    fluff_cluster(512, 262, 46, rng, 8)
    fluff_cluster(552, 424, 22, rng, 5)
    fluff_cluster(700, 516, 26, rng, 5)

    # ---- fluff everywhere on the floor --------------------------------------
    for cx, cy, sc in ((150, 872, 84), (300, 928, 96), (512, 946, 110),
                       (724, 928, 96), (884, 866, 84), (212, 788, 56),
                       (820, 780, 58), (512, 868, 64)):
        fluff_cluster(cx, cy, sc, rng, 10)
    for _ in range(46):
        x = rng.between(30, 994)
        y = rng.between(700, 990)
        fluff_cluster(x, y, rng.between(13, 30), rng, 5)
    # torn red fabric scraps mixed into the stuffing (not bath foam)
    for sx, sy, a in ((196, 884, 0.4), (356, 952, -0.3), (668, 948, 0.2),
                      (842, 884, -0.5), (512, 900, 0.1), (120, 806, 0.7),
                      (900, 800, -0.7)):
        ca, sa = math.cos(a), math.sin(a)
        pts = [(sx + dx * ca - dy * sa, sy + dx * sa + dy * ca)
               for dx, dy in ((-34, 12), (0, -20), (36, 8), (12, 22),
                              (-14, 20))]
        poly_o(pts, SOFA, 5)
        polyline([pts[0], pts[2]], 4, SOFA_L)
    # paw prints leading away from the sofa
    for x, y, a in ((300, 952, -0.5), (392, 916, -0.4), (640, 916, 0.4),
                    (736, 954, 0.5)):
        paw_print(x, y, a, (96, 58, 34))

    # evidence markers in the fluff
    evidence_marker(158, 806, 1)
    evidence_marker(866, 796, 2)
    evidence_marker(262, 902, 3)
    evidence_marker(762, 902, 4)
    evidence_marker(930, 878, 5)

    # ---- speech bubble --------------------------------------------------------
    poly_o([(676, 232), (626, 322), (720, 262)], WHITE, 6)
    ellipse_o(782, 142, 206, 104, WHITE, 8)
    draw_text("I WAS", 782, 100, 56, BLACK, 10)
    draw_text("NEVER HERE.", 782, 174, 42, SOFA_D, 9)

    # EXHIBIT A tag, top-left, pinned crooked
    tag = [(52, 268), (300, 244), (312, 318), (64, 342)]
    poly_o(tag, YELLOW, 7)
    disc(70, 278, 9, SOFA)
    draw_text("EXHIBIT A", 196, 292, 32, BLACK, 7, angle=-0.055)

    # ---- caution tape across the bottom --------------------------------------
    ang = -0.045
    ca, sa = math.cos(ang), math.sin(ang)

    def tp(x, y):
        return (512 + (x - 512) * ca - (y - 984) * sa,
                984 + (x - 512) * sa + (y - 984) * ca)

    poly([tp(-40, 950), tp(1064, 950), tp(1064, 1018), tp(-40, 1018)], YELLOW)
    polyline([tp(-40, 950), tp(1064, 950)], 7, BLACK)
    polyline([tp(-40, 1018), tp(1064, 1018)], 7, BLACK)
    for x in range(-40, 1080, 92):
        poly([tp(x, 1018), tp(x + 34, 950), tp(x + 62, 950), tp(x + 28, 1018)],
             BLACK)
    # redraw a clean band centre for the words
    poly([tp(120, 962), tp(904, 962), tp(904, 1006), tp(120, 1006)], YELLOW)
    draw_text("DO NOT CROSS", 512, 984, 40, BLACK, 8, angle=ang)


def encode_png():
    # downsample 2x2 box -> 1024x1024 RGB
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        r0 = (2 * y) * CW * 3
        r1 = (2 * y + 1) * CW * 3
        for x in range(W):
            i0 = r0 + 6 * x
            i1 = r1 + 6 * x
            raw.append((buf[i0] + buf[i0 + 3] + buf[i1] + buf[i1 + 3]) >> 2)
            raw.append((buf[i0 + 1] + buf[i0 + 4] + buf[i1 + 1] +
                        buf[i1 + 4]) >> 2)
            raw.append((buf[i0 + 2] + buf[i0 + 5] + buf[i1 + 2] +
                        buf[i1 + 5]) >> 2)

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) +
            chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
            chunk(b"IEND", b""))


def main():
    draw()
    png = encode_png()
    try:
        os.makedirs("/output", exist_ok=True)
        path = "/output/entry.png"
        with open(path, "wb") as f:
            f.write(png)
    except OSError:
        with open("entry.png", "wb") as f:
            f.write(png)


if __name__ == "__main__":
    main()
