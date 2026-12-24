#!/usr/bin/env python3
"""A Cat Secretly Running a Christmas Bakery.

Pure-stdlib procedural storybook illustration.  Everything is drawn with
scanline shapes on a 2x supersampled canvas, box-downscaled to 1024x1024,
and written with a hand-rolled PNG encoder (zlib + struct).  No Pillow,
no font files, no network: the lettering uses a tiny 5x7 bitmap font
defined below.
"""

import math
import os
import struct
import zlib

SS = 2                      # supersample factor
W = H = 1024                # final size
CW = CH = W * SS            # canvas size


def C(hexstr):
    h = hexstr.lstrip('#')
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def mix(a, b, t):
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))


# ---------------------------------------------------------------- palette
WALL_TOP   = C('#123b38')
WALL_BOT   = C('#2b5d4c')
PLUM       = C('#4a2b45')
FLOOR      = C('#6b4226')
FLOOR_DK   = C('#54331d')
WOOD       = C('#8a5a33')
WOOD_LT    = C('#a97a47')
WOOD_DK    = C('#5f3c20')
CREAM      = C('#fff3d9')
PAPER      = C('#f7e7c3')
ORANGE     = C('#e8893a')
ORANGE_LT  = C('#f5a65b')
ORANGE_DK  = C('#c96a24')
STRIPE     = C('#b85c1e')
PINK       = C('#f2a0a5')
PINK_DK    = C('#d96b74')
RED        = C('#b5332c')
RED_DK     = C('#8e2620')
GREEN      = C('#2e7d4f')
GREEN_DK   = C('#1f5c39')
GREEN_LT   = C('#4da86c')
GOLD       = C('#f2b544')
AMBER      = C('#ffcf7d')
BROWN      = C('#7a4a21')
CRUST      = C('#c98a45')
CRUST_DK   = C('#a06a2e')
DARK       = C('#2b1c14')
WHITE      = C('#ffffff')
NIGHT      = C('#1d2f57')
NIGHT_LT   = C('#33507e')
SNOW       = C('#eef4fb')
BRICK      = C('#9c4a38')
BRICK_DK   = C('#7c382a')
SILVER     = C('#c9ccd4')
SILVER_DK  = C('#9aa0ac')


class Canvas:
    def __init__(self):
        self.buf = bytearray(CW * CH * 3)

    # -- low level ------------------------------------------------------
    def span(self, x0, x1, y, color, alpha=1.0):
        """Fill design-space span [x0,x1] on design row y (canvas rows)."""
        if y < 0 or y >= CH:
            return
        x0 = max(0, int(round(x0 * SS)))
        x1 = min(CW - 1, int(round(x1 * SS)))
        if x1 < x0:
            return
        base = (y * CW + x0) * 3
        n = x1 - x0 + 1
        if alpha >= 1.0:
            self.buf[base:base + n * 3] = bytes(color) * n
        else:
            ia = 1.0 - alpha
            r, g, b = color
            buf = self.buf
            for i in range(base, base + n * 3, 3):
                buf[i] = int(buf[i] * ia + r * alpha)
                buf[i + 1] = int(buf[i + 1] * ia + g * alpha)
                buf[i + 2] = int(buf[i + 2] * ia + b * alpha)

    def vgrad(self, y0, y1, top, bot, x0=0, x1=W):
        for dy in range(int(y0), int(y1)):
            t = (dy - y0) / max(1, (y1 - y0))
            col = mix(top, bot, t)
            for yy in range(dy * SS, dy * SS + SS):
                self.span(x0, x1, yy, col)

    # -- shapes (design coordinates) ------------------------------------
    def rect(self, x0, y0, x1, y1, color, alpha=1.0):
        for yy in range(int(round(y0 * SS)), int(round(y1 * SS))):
            self.span(x0, x1, yy, color, alpha)

    def rrect(self, x0, y0, x1, y1, r, color, alpha=1.0):
        r = min(r, (x1 - x0) / 2, (y1 - y0) / 2)
        for dy in range(int(math.floor(y0)), int(math.ceil(y1))):
            # inset from rounded corners
            inset = 0.0
            if dy < y0 + r:
                d = (y0 + r) - dy - 0.5
                inset = r - math.sqrt(max(0.0, r * r - d * d))
            elif dy > y1 - r:
                d = dy - (y1 - r) + 0.5
                inset = r - math.sqrt(max(0.0, r * r - d * d))
            for yy in range(dy * SS, dy * SS + SS):
                self.span(x0 + inset, x1 - inset, yy, color, alpha)

    def ellipse(self, cx, cy, rx, ry, color, alpha=1.0):
        y0 = int(math.floor(cy - ry))
        y1 = int(math.ceil(cy + ry))
        for dy in range(y0, y1 + 1):
            t = (dy + 0.5 - cy) / ry
            if abs(t) >= 1:
                continue
            half = rx * math.sqrt(1 - t * t)
            for yy in range(dy * SS, dy * SS + SS):
                self.span(cx - half, cx + half, yy, color, alpha)

    def circle(self, cx, cy, r, color, alpha=1.0):
        self.ellipse(cx, cy, r, r, color, alpha)

    def ellipse_ring(self, cx, cy, rx, ry, thick, color, alpha=1.0):
        irx, iry = rx - thick, ry - thick
        for dy in range(int(math.floor(cy - ry)), int(math.ceil(cy + ry)) + 1):
            t = (dy + 0.5 - cy) / ry
            if abs(t) >= 1:
                continue
            half = rx * math.sqrt(1 - t * t)
            ti = (dy + 0.5 - cy) / iry if iry > 0 else 2
            ihalf = irx * math.sqrt(1 - ti * ti) if abs(ti) < 1 else 0
            for yy in range(dy * SS, dy * SS + SS):
                if ihalf > 0:
                    self.span(cx - half, cx - ihalf, yy, color, alpha)
                    self.span(cx + ihalf, cx + half, yy, color, alpha)
                else:
                    self.span(cx - half, cx + half, yy, color, alpha)

    def poly(self, pts, color, alpha=1.0):
        ys = [p[1] for p in pts]
        n = len(pts)
        for dy in range(int(math.floor(min(ys))), int(math.ceil(max(ys))) + 1):
            yc = dy + 0.5
            nodes = []
            for i in range(n):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % n]
                if (y0 <= yc < y1) or (y1 <= yc < y0):
                    nodes.append(x0 + (yc - y0) / (y1 - y0) * (x1 - x0))
            nodes.sort()
            for yy in range(dy * SS, dy * SS + SS):
                for i in range(0, len(nodes) - 1, 2):
                    self.span(nodes[i], nodes[i + 1], yy, color, alpha)

    def line(self, x0, y0, x1, y1, thick, color, alpha=1.0):
        dx, dy = x1 - x0, y1 - y0
        length = math.hypot(dx, dy) or 1
        nx, ny = -dy / length * thick / 2, dx / length * thick / 2
        self.poly([(x0 + nx, y0 + ny), (x1 + nx, y1 + ny),
                   (x1 - nx, y1 - ny), (x0 - nx, y0 - ny)], color, alpha)
        self.circle(x0, y0, thick / 2, color, alpha)
        self.circle(x1, y1, thick / 2, color, alpha)

    def polyline(self, pts, thick, color, alpha=1.0):
        for i in range(len(pts) - 1):
            self.line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1],
                      thick, color, alpha)

    def arc(self, cx, cy, rx, ry, a0, a1, thick, color, alpha=1.0):
        steps = max(8, int(abs(a1 - a0) * max(rx, ry) / 4))
        pts = [(cx + rx * math.cos(a0 + (a1 - a0) * i / steps),
                cy + ry * math.sin(a0 + (a1 - a0) * i / steps))
               for i in range(steps + 1)]
        self.polyline(pts, thick, color, alpha)

    def curve(self, p0, p1, p2, thick, color, alpha=1.0):
        """Quadratic bezier stroke."""
        pts = []
        for i in range(25):
            t = i / 24
            x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0]
            y = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]
            pts.append((x, y))
        self.polyline(pts, thick, color, alpha)


# ------------------------------------------------------------------- font
FONT = {
    'A': ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    'B': ["11110", "10001", "10001", "11110", "10001", "10001", "11110"],
    'C': ["01110", "10001", "10000", "10000", "10000", "10001", "01110"],
    'D': ["11100", "10010", "10001", "10001", "10001", "10010", "11100"],
    'E': ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    'F': ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    'G': ["01110", "10001", "10000", "10111", "10001", "10001", "01111"],
    'H': ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    'I': ["01110", "00100", "00100", "00100", "00100", "00100", "01110"],
    'K': ["10001", "10010", "10100", "11000", "10100", "10010", "10001"],
    'L': ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    'M': ["10001", "11011", "10101", "10101", "10001", "10001", "10001"],
    'N': ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    'O': ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    'P': ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    'R': ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    'S': ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    'T': ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    'U': ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
    'W': ["10001", "10001", "10001", "10101", "10101", "11011", "10001"],
    'Y': ["10001", "10001", "01010", "00100", "00100", "00100", "00100"],
    '-': ["00000", "00000", "00000", "01110", "00000", "00000", "00000"],
    ' ': ["00000"] * 7,
}


def text_width(s, scale):
    return len(s) * 6 * scale - scale


def draw_text(cv, s, cx, cy, scale, color):
    x = cx - text_width(s, scale) / 2
    y = cy - 7 * scale / 2
    for ch in s:
        glyph = FONT.get(ch, FONT[' '])
        for row in range(7):
            for col in range(5):
                if glyph[row][col] == '1':
                    cv.rrect(x + col * scale, y + row * scale,
                             x + (col + 1) * scale, y + (row + 1) * scale,
                             scale * 0.32, color)
        x += 6 * scale


# ------------------------------------------------------------------ scene
def star(cv, cx, cy, r, color):
    pts = []
    for i in range(10):
        ang = -math.pi / 2 + i * math.pi / 5
        rad = r if i % 2 == 0 else r * 0.45
        pts.append((cx + rad * math.cos(ang), cy + rad * math.sin(ang)))
    cv.poly(pts, color)


def bauble(cv, cx, cy, r, color):
    cv.circle(cx, cy, r, color)
    cv.circle(cx - r * 0.35, cy - r * 0.35, r * 0.28, WHITE, 0.75)


def garland(cv, x0, x1, y, sag, bulbs=True):
    pts = []
    for i in range(41):
        t = i / 40
        pts.append((x0 + (x1 - x0) * t, y + sag * 4 * t * (1 - t)))
    cv.polyline(pts, 5, GREEN_DK)
    cv.polyline([(p[0], p[1] - 3) for p in pts], 3, GREEN)
    cols = [RED, GOLD, C('#4fa3c9'), PINK, GREEN_LT]
    for i in range(1, 14):
        t = i / 14
        gx = x0 + (x1 - x0) * t
        gy = y + sag * 4 * t * (1 - t)
        if bulbs:
            cv.circle(gx, gy + 9, 10, cols[i % len(cols)], 0.35)   # glow
            bauble(cv, gx, gy + 9, 6, cols[i % len(cols)])
        else:
            bauble(cv, gx, gy + 4, 5, cols[i % len(cols)])


def loaf(cv, cx, cy, w, color=CRUST):
    cv.ellipse(cx, cy, w / 2, w * 0.26, color)
    cv.ellipse(cx, cy - w * 0.06, w * 0.42, w * 0.20, mix(color, CREAM, 0.25))
    for dx in (-0.22, 0, 0.22):
        cv.line(cx + dx * w - 6, cy - w * 0.16, cx + dx * w + 6,
                cy - w * 0.05, 4, CRUST_DK)


def mince_pie(cv, cx, cy, r):
    cv.ellipse(cx, cy, r, r * 0.62, CRUST_DK)
    cv.ellipse(cx, cy - r * 0.14, r * 0.92, r * 0.55, CRUST)
    cv.line(cx - r * 0.55, cy - r * 0.30, cx + r * 0.55, cy + r * 0.05,
            r * 0.22, mix(CRUST, CREAM, 0.35))
    cv.line(cx - r * 0.55, cy + r * 0.05, cx + r * 0.55, cy - r * 0.30,
            r * 0.22, mix(CRUST, CREAM, 0.35))
    cv.circle(cx, cy - r * 0.13, r * 0.16, RED)


def croissant(cv, cx, cy, s):
    for dx, r in ((-0.62, 0.30), (-0.32, 0.42), (0, 0.48), (0.32, 0.42),
                  (0.62, 0.30)):
        cv.ellipse(cx + dx * s, cy + abs(dx) * s * 0.22, r * s, r * s * 0.78,
                   CRUST)
        cv.ellipse(cx + dx * s - r * s * 0.2, cy + abs(dx) * s * 0.22 - r * s * 0.25,
                   r * s * 0.55, r * s * 0.4, mix(CRUST, AMBER, 0.45))


def cupcake(cv, cx, cy, s, icing):
    cv.poly([(cx - s * 0.42, cy), (cx + s * 0.42, cy),
             (cx + s * 0.30, cy + s * 0.62), (cx - s * 0.30, cy + s * 0.62)],
            RED)
    for dx in (-0.22, 0, 0.22):
        cv.line(cx + dx * s, cy + 3, cx + dx * s * 0.8, cy + s * 0.58, 3,
                RED_DK)
    cv.ellipse(cx, cy - s * 0.10, s * 0.48, s * 0.30, icing)
    cv.ellipse(cx, cy - s * 0.34, s * 0.34, s * 0.24, icing)
    cv.circle(cx, cy - s * 0.58, s * 0.13, RED)
    cv.circle(cx - s * 0.04, cy - s * 0.62, s * 0.045, WHITE)


def paw_print(cv, cx, cy, s, color, alpha=0.85, ang=0.0):
    ca, sa = math.cos(ang), math.sin(ang)

    def rot(dx, dy):
        return (cx + dx * ca - dy * sa, cy + dx * sa + dy * ca)

    px, py = rot(0, s * 0.25)
    cv.ellipse(px, py, s * 0.42, s * 0.34, color, alpha)
    for dx, dy in ((-0.48, -0.28), (-0.17, -0.48), (0.17, -0.48),
                   (0.48, -0.28)):
        px, py = rot(dx * s, dy * s)
        cv.ellipse(px, py, s * 0.16, s * 0.21, color, alpha)


def steam(cv, cx, cy, s, alpha=0.55):
    for dx in (-0.5, 0.1, 0.65):
        pts = []
        for i in range(17):
            t = i / 16
            pts.append((cx + dx * s + math.sin(t * 5.2 + dx * 4) * s * 0.16,
                        cy - t * s * 1.5))
        cv.polyline(pts, 5, WHITE, alpha * (1 - 0.4))


def build():
    cv = Canvas()

    # ---- room: wall, warm light pool, floor ---------------------------
    cv.vgrad(0, 905, WALL_TOP, WALL_BOT)
    # plum side shading
    cv.rect(0, 0, 70, 905, PLUM, 0.35)
    cv.rect(954, 0, 1024, 905, PLUM, 0.35)
    # amber pool of lamplight behind the cat (opaque steps, wall only)
    for i in range(30, 0, -1):
        t = i / 30
        cv.ellipse(512, 470, 120 + 330 * t, 110 + 320 * t,
                   mix(C('#7d6a35'), WALL_BOT, t * 0.92))
    # wainscot line + floor
    cv.rect(0, 888, 1024, 905, WOOD_DK)
    cv.vgrad(905, 1024, FLOOR, FLOOR_DK)
    for x in range(40, 1024, 128):
        cv.line(x, 908, x - 30, 1024, 4, FLOOR_DK, 0.7)
    cv.line(0, 950, 1024, 950, 3, FLOOR_DK, 0.5)
    # rug
    cv.ellipse(512, 985, 330, 42, RED_DK)
    cv.ellipse(512, 982, 300, 36, RED)
    cv.ellipse_ring(512, 982, 268, 29, 5, GOLD)

    # ---- snowy window (right) ------------------------------------------
    wx0, wy0, wx1, wy1 = 742, 108, 972, 402
    cv.rrect(wx0 - 14, wy0 - 14, wx1 + 14, wy1 + 14, 26, WOOD_DK)
    cv.vgrad(wy0, wy1, NIGHT, NIGHT_LT, wx0, wx1)
    # moon + stars + snowy hills
    cv.circle(902, 168, 30, C('#f7ead0'))
    cv.circle(890, 158, 26, NIGHT)
    for sx, sy, sr in ((790, 150, 4), (835, 205, 3), (775, 245, 3),
                       (945, 250, 4), (870, 285, 3), (805, 320, 3)):
        star(cv, sx, sy, sr + 3, C('#ffe9b0'))
    # snowy hills, kept strictly inside the window frame
    hill = [(wx0, wy1), (wx0, 356)]
    for i in range(21):
        hx = wx0 + (wx1 - wx0) * i / 20
        hill.append((hx, 356 - 26 * math.sin(i / 20 * math.pi)))
    hill.append((wx1, wy1))
    cv.poly(hill, SNOW)
    hill2 = [(wx0, wy1), (wx0, 384)]
    for i in range(21):
        hx = wx0 + (wx1 - wx0) * i / 20
        hill2.append((hx, 384 - 18 * math.sin(i / 20 * math.pi + 0.6)))
    hill2.append((wx1, wy1))
    cv.poly(hill2, mix(SNOW, NIGHT_LT, 0.16))
    # tiny firs on the hill
    for tx, ts in ((786, 30), (824, 22), (922, 26)):
        cv.poly([(tx - ts / 2, 368), (tx + ts / 2, 368), (tx, 368 - ts * 1.5)],
                C('#22456b'))
    # falling snow
    import random
    rng = random.Random(20261224)
    for _ in range(70):
        cv.circle(rng.uniform(wx0 + 8, wx1 - 8), rng.uniform(wy0 + 8, wy1 - 8),
                  rng.uniform(1.6, 3.6), WHITE, 0.9)
    # frame bars
    cv.rect((wx0 + wx1) / 2 - 6, wy0, (wx0 + wx1) / 2 + 6, wy1, WOOD_DK)
    cv.rect(wx0, 248, wx1, 260, WOOD_DK)
    cv.rrect(wx0 - 20, wy1 + 8, wx1 + 20, wy1 + 26, 8, WOOD)
    # snow on sill + tiny potted fir
    cv.ellipse(866, wy1 + 12, 88, 10, SNOW)
    cv.poly([(762, wy1 + 6), (786, wy1 + 6), (780, wy1 - 16), (768, wy1 - 16)],
            BRICK)
    for i, (ty, tw) in enumerate(((wy1 - 16, 34), (wy1 - 44, 26),
                                  (wy1 - 68, 17))):
        cv.poly([(774 - tw / 2, ty), (774 + tw / 2, ty), (774, ty - 34)],
                GREEN_DK if i % 2 else GREEN)
    star(cv, 774, wy1 - 106, 8, GOLD)
    # wreath on the window
    cv.ellipse_ring(857, 185, 44, 44, 17, GREEN_DK)
    cv.ellipse_ring(857, 185, 44, 44, 9, GREEN)
    for i in range(10):
        a = i / 10 * math.tau
        bauble(cv, 857 + 40 * math.cos(a), 185 + 40 * math.sin(a), 5.5,
               RED if i % 2 else GOLD)
    cv.poly([(857, 232), (838, 218), (840, 244)], RED)
    cv.poly([(857, 232), (876, 218), (874, 244)], RED)
    cv.circle(857, 232, 7, RED_DK)

    # ---- shelves (right, under window) ---------------------------------
    for sy in (492, 592):
        cv.rrect(726, sy, 982, sy + 14, 6, WOOD)
        cv.rect(726, sy + 14, 982, sy + 20, WOOD_DK)
    # jars + loaves on shelves
    for jx, jc, jh in ((756, C('#d96b4f'), 52), (800, C('#e9b44c'), 62),
                       (846, C('#7fae5a'), 48)):
        cv.rrect(jx - 19, 492 - jh, jx + 19, 492, 9, mix(jc, CREAM, 0.35))
        cv.rrect(jx - 19, 492 - jh + 12, jx + 19, 492, 9, jc)
        cv.rrect(jx - 15, 492 - jh - 10, jx + 15, 492 - jh + 4, 5, WOOD_DK)
        cv.circle(jx - 7, 492 - jh + 26, 5, WHITE, 0.55)
    loaf(cv, 925, 468, 96)
    croissant(cv, 772, 568, 62)
    mince_pie(cv, 845, 574, 30)
    mince_pie(cv, 902, 576, 26)
    cupcake(cv, 952, 552, 44, PINK)

    # ---- brick oven (left) ----------------------------------------------
    cv.rrect(38, 300, 272, 700, 30, BRICK_DK)
    cv.rrect(50, 312, 260, 688, 24, BRICK)
    # brick courses
    for by in range(340, 688, 34):
        cv.line(56, by, 254, by, 3, BRICK_DK, 0.55)
    for i, by in enumerate(range(340, 680, 34)):
        for bx in range(90 + (i % 2) * 34, 254, 68):
            cv.line(bx, by, bx, by + 34, 3, BRICK_DK, 0.45)
    # chimney + smoke curls
    cv.rrect(196, 222, 246, 320, 8, BRICK)
    cv.rrect(188, 210, 254, 232, 8, BRICK_DK)
    steam(cv, 221, 205, 34, 0.5)
    # arched mouth with fire, high enough to glow over the counter goods
    cv.ellipse(155, 472, 84, 98, C('#3a1f12'))
    cv.rect(71, 472, 239, 606, C('#3a1f12'))
    cv.ellipse(155, 492, 70, 80, C('#6e2f10'))
    cv.rect(85, 492, 225, 598, C('#6e2f10'))
    cv.ellipse(155, 572, 60, 36, C('#e86a1e'))
    cv.ellipse(155, 582, 44, 27, GOLD)
    cv.ellipse(155, 588, 25, 17, C('#ffe9a8'))
    for fx, fh, fc in ((116, 48, C('#e86a1e')), (155, 64, GOLD),
                       (194, 46, C('#e86a1e'))):
        cv.poly([(fx - 16, 584), (fx + 16, 584), (fx, 584 - fh)], fc)
        cv.poly([(fx - 8, 584), (fx + 8, 584), (fx, 584 - fh * 0.62)],
                C('#ffe9a8'))
    # loaves baking on a shelf above the flames
    cv.rrect(82, 524, 228, 536, 5, C('#3a1f12'))
    loaf(cv, 118, 506, 60, mix(CRUST, AMBER, 0.35))
    loaf(cv, 192, 506, 60, mix(CRUST, AMBER, 0.35))
    cv.rrect(64, 600, 246, 618, 7, WOOD_DK)
    # mantel with candles + garland
    cv.rrect(30, 288, 280, 308, 8, WOOD)
    garland(cv, 44, 266, 316, 20, bulbs=False)
    for cx_ in (72, 238):
        cv.rrect(cx_ - 7, 252, cx_ + 7, 288, 4, CREAM)
        cv.ellipse(cx_, 242, 6, 11, GOLD)
        cv.ellipse(cx_, 246, 3, 6, C('#fff3c4'))
        cv.circle(cx_, 244, 20, AMBER, 0.28)
    # firewood stack
    for i, (lx, ly) in enumerate(((78, 668), (128, 668), (103, 644))):
        cv.rrect(lx - 26, ly - 11, lx + 26, ly + 11, 10, BROWN)
        cv.circle(lx - 26, ly, 11, PAPER)
        cv.circle(lx - 26, ly, 6, CRUST)
    # oven mitt hanging by the hearth
    cv.rrect(252, 560, 286, 618, 15, RED)
    cv.rrect(252, 560, 286, 578, 8, CREAM)
    cv.circle(269, 600, 6, CREAM)

    # ---- clock showing nearly midnight + CLOSED sign --------------------
    cv.circle(338, 168, 52, WOOD_DK)
    cv.circle(338, 168, 45, PAPER)
    for i in range(12):
        a = i / 12 * math.tau
        cv.circle(338 + 37 * math.cos(a), 168 + 37 * math.sin(a),
                  3.4 if i % 3 == 0 else 2, BROWN)
    cv.line(338, 168, 338, 136, 6, DARK)          # minute hand on 12
    cv.line(338, 168, 330, 142, 8, DARK)          # hour hand near 12
    cv.circle(338, 168, 6, RED)
    # hanging CLOSED sign, flipped for the night
    cv.line(120, 92, 96, 138, 4, DARK)
    cv.line(120, 92, 196, 138, 4, DARK)
    cv.circle(120, 90, 6, GOLD)
    cv.rrect(52, 138, 240, 208, 12, WOOD_DK)
    cv.rrect(60, 146, 232, 200, 9, PAPER)
    draw_text(cv, "CLOSED", 146, 166, 4.4, RED_DK)
    draw_text(cv, "TO HUMANS", 146, 190, 2.6, BROWN)

    # ---- string lights across the top ------------------------------------
    garland(cv, -10, 520, 22, 58)
    garland(cv, 500, 1034, 22, 58)

    # =====================================================================
    # THE CAT — centre stage, caught in the act
    # =====================================================================
    # tail slips around the counter front (drawn after the counter);
    # here only the part rising behind the shelves is hinted
    cv.curve((648, 660), (742, 664), (760, 590), 40, ORANGE)

    # body behind the counter
    cv.ellipse(512, 640, 168, 190, ORANGE)
    cv.ellipse(512, 660, 140, 165, ORANGE_LT)
    # apron
    cv.poly([(432, 545), (592, 545), (622, 760), (402, 760)], CREAM)
    cv.poly([(432, 545), (592, 545), (600, 620), (424, 620)],
            mix(CREAM, PAPER, 0.6))
    cv.line(432, 545, 402, 760, 6, RED)
    cv.line(592, 545, 622, 760, 6, RED)
    for by in (600, 636):
        cv.circle(512, by, 7, RED)
        cv.circle(510, by - 2, 2.4, CREAM)
    # apron pocket with a tiny spoon + paw emblem
    cv.rrect(472, 648, 552, 712, 12, PAPER)
    cv.rrect(472, 648, 552, 664, 8, RED)
    paw_print(cv, 512, 692, 26, PINK_DK, 0.9)
    cv.line(560, 640, 578, 596, 7, SILVER_DK)
    cv.ellipse(580, 588, 10, 14, SILVER)
    # neckerchief
    cv.poly([(448, 512), (576, 512), (512, 592)], RED)
    cv.poly([(448, 512), (576, 512), (512, 570)], RED_DK)
    cv.circle(512, 522, 15, RED_DK)
    cv.circle(512, 522, 9, RED)
    for dx, dy in ((-34, 18), (30, 22), (-8, 38)):
        cv.circle(512 + dx, 512 + dy, 4, CREAM)

    # left arm stretched out holding a tray of mince pies
    cv.curve((408, 600), (330, 628), (282, 606), 52, ORANGE)
    cv.arc(330, 622, 26, 26, 2.6, 4.4, 12, STRIPE)
    # right arm raised in a guilty wave
    cv.curve((616, 590), (700, 540), (716, 452), 52, ORANGE)
    cv.arc(682, 532, 26, 26, -0.6, 1.4, 12, STRIPE)

    # ---- head ----
    # ears (behind hat)
    cv.poly([(386, 318), (356, 168), (486, 248)], ORANGE)
    cv.poly([(638, 318), (668, 168), (538, 248)], ORANGE)
    cv.poly([(392, 292), (376, 200), (458, 252)], PINK)
    cv.poly([(632, 292), (648, 200), (566, 252)], PINK)
    cv.poly([(356, 168), (338, 150), (376, 186)], ORANGE_DK)   # ear tufts
    cv.poly([(668, 168), (686, 150), (648, 186)], ORANGE_DK)
    # face
    cv.ellipse(512, 382, 168, 146, ORANGE)
    cv.ellipse(512, 368, 150, 128, ORANGE_LT)
    # cheek fluff
    for sx in (-1, 1):
        cv.poly([(512 + sx * 150, 420), (512 + sx * 196, 462),
                 (512 + sx * 138, 486)], ORANGE)
        cv.poly([(512 + sx * 142, 468), (512 + sx * 180, 512),
                 (512 + sx * 120, 520)], ORANGE)
    # forehead + cheek stripes
    for dx, ln in ((-52, 44), (-18, 56), (18, 56), (52, 44)):
        cv.line(512 + dx, 262, 512 + dx * 1.12, 262 + ln, 13, STRIPE)
    for sx in (-1, 1):
        cv.line(512 + sx * 150, 392, 512 + sx * 104, 402, 11, STRIPE)
        cv.line(512 + sx * 144, 438, 512 + sx * 102, 440, 11, STRIPE)
    # muzzle
    cv.ellipse(470, 466, 56, 42, CREAM)
    cv.ellipse(554, 466, 56, 42, CREAM)
    cv.ellipse(512, 492, 44, 30, CREAM)
    # nose + guilty little "o" mouth
    cv.poly([(494, 446), (530, 446), (512, 468)], PINK_DK)
    cv.ellipse(512, 449, 18, 8, PINK)
    cv.ellipse(512, 500, 15, 19, C('#7c2d2d'))
    cv.ellipse(512, 508, 9, 10, PINK_DK)
    cv.arc(512, 478, 34, 22, 0.35, math.pi - 0.35, 5, BROWN)
    # eyes: huge, dilated, staring straight at the viewer
    for sx in (-1, 1):
        ex = 512 + sx * 72
        cv.ellipse(ex, 384, 42, 50, WHITE)
        cv.ellipse(ex, 388, 34, 42, C('#3f7d4e'))
        cv.ellipse(ex, 390, 26, 34, C('#57a05a'))
        cv.ellipse(ex, 392, 15, 26, DARK)          # dilated pupil
        cv.circle(ex - 11, 368, 10, WHITE)
        cv.circle(ex + 12, 406, 5, WHITE, 0.9)
        # raised guilty eyebrows
        cv.arc(ex, 322, 40, 26, math.pi * 1.08, math.pi * 1.92, 9, STRIPE)
        # upper lid line
        cv.arc(ex, 384, 43, 51, math.pi * 1.05, math.pi * 1.95, 7, ORANGE_DK)
    # blush + flour dusting on nose and cheek
    cv.ellipse(408, 452, 30, 17, PINK, 0.55)
    cv.ellipse(616, 452, 30, 17, PINK, 0.55)
    cv.ellipse(540, 438, 26, 15, WHITE, 0.85)
    cv.circle(566, 452, 9, WHITE, 0.8)
    cv.circle(512, 436, 8, WHITE, 0.7)
    # whiskers
    for sx in (-1, 1):
        for dy, tilt in ((-16, -14), (2, 0), (20, 16)):
            cv.line(512 + sx * 78, 462 + dy, 512 + sx * 208, 452 + dy + tilt,
                    4.5, WHITE, 0.9)

    # baker's hat, tilted, flour-dusted, holly sprig
    hat_cx, hat_cy = 508, 238
    cv.ellipse(hat_cx - 78, hat_cy - 18, 62, 52, CREAM)
    cv.ellipse(hat_cx + 78, hat_cy - 18, 62, 52, CREAM)
    cv.ellipse(hat_cx, hat_cy - 52, 76, 62, WHITE)
    cv.ellipse(hat_cx - 40, hat_cy - 34, 58, 48, WHITE)
    cv.ellipse(hat_cx + 42, hat_cy - 34, 58, 48, mix(WHITE, PAPER, 0.5))
    cv.rrect(hat_cx - 104, hat_cy + 6, hat_cx + 104, hat_cy + 52, 16, CREAM)
    cv.rrect(hat_cx - 104, hat_cy + 38, hat_cx + 104, hat_cy + 52, 8, PAPER)
    for dx in (-70, -35, 0, 35, 70):
        cv.line(hat_cx + dx, hat_cy + 14, hat_cx + dx, hat_cy + 44, 5,
                mix(PAPER, CRUST, 0.35))
    # holly on the hat band
    for ang in (-0.7, 0.0, 0.7):
        lx = hat_cx + 82 + 20 * math.sin(ang)
        ly = hat_cy + 26 - 16 * math.cos(ang)
        cv.ellipse(lx, ly, 9, 17, GREEN)
    bauble(cv, hat_cx + 82, hat_cy + 30, 8, RED)
    bauble(cv, hat_cx + 96, hat_cy + 40, 6.5, RED)

    # raised paw with pink toe beans + flour (drawn over arm end)
    cv.ellipse(722, 420, 40, 46, ORANGE)
    cv.ellipse(722, 430, 30, 34, ORANGE_LT)
    cv.ellipse(722, 442, 17, 14, PINK)
    for dx, dy in ((-24, 402), (-8, 390), (9, 390), (25, 402)):
        cv.ellipse(722 + dx, dy, 8.5, 11, PINK)
    cv.circle(700, 452, 10, WHITE, 0.85)
    cv.circle(742, 398, 7, WHITE, 0.8)

    # tray of mince pies balanced on the left paw
    cv.ellipse(268, 612, 46, 34, ORANGE)            # paw under tray
    cv.ellipse(262, 596, 104, 24, SILVER_DK)
    cv.ellipse(262, 590, 104, 24, SILVER)
    cv.ellipse(262, 588, 88, 18, mix(SILVER, WHITE, 0.5))
    mince_pie(cv, 196, 576, 34)
    mince_pie(cv, 262, 566, 38)
    mince_pie(cv, 328, 576, 34)
    steam(cv, 262, 540, 40, 0.5)

    # =====================================================================
    # Counter
    # =====================================================================
    cv.ellipse(512, 918, 470, 26, DARK, 0.35)       # floor shadow
    cv.rrect(96, 700, 928, 916, 14, WOOD_DK)
    cv.rrect(108, 712, 916, 904, 10, WOOD)
    # front panels
    for px in (140, 330, 520, 710):
        cv.rrect(px, 748, px + 160, 880, 12, mix(WOOD, WOOD_DK, 0.35))
        cv.rrect(px + 12, 760, px + 148, 868, 9, WOOD)
    # tail slips out from behind the counter top and curls down the front
    cv.curve((704, 694), (792, 792), (800, 888), 31, ORANGE)
    cv.curve((800, 888), (806, 940), (762, 946), 28, ORANGE)
    cv.arc(782, 842, 24, 28, 0.5, 2.3, 11, STRIPE)
    cv.arc(798, 902, 22, 24, 0.2, 2.0, 10, STRIPE)
    cv.circle(756, 944, 17, ORANGE_LT)

    # counter top
    cv.rrect(76, 672, 948, 716, 14, WOOD_LT)
    cv.rrect(76, 672, 948, 690, 10, mix(WOOD_LT, CREAM, 0.35))
    cv.rect(76, 706, 948, 716, WOOD_DK)
    # garland swag on the counter front
    garland(cv, 120, 512, 724, 34)
    garland(cv, 512, 904, 724, 34)
    # plaque: the joke, front and centre
    cv.rrect(348, 796, 676, 888, 16, WOOD_DK)
    cv.rrect(358, 806, 666, 878, 12, PAPER)
    draw_text(cv, "NO HUMANS", 512, 832, 4.9, RED_DK)
    draw_text(cv, "CAT IN CHARGE", 512, 862, 2.9, BROWN)
    for sx, sy in ((374, 820), (650, 820), (374, 864), (650, 864)):
        cv.circle(sx, sy, 5, GOLD)

    # ---- goodies on the counter ------------------------------------------
    # gingerbread house (right end of the counter, clear of the oven)
    gx, gy = 806, 672
    cv.rrect(gx - 62, gy - 92, gx + 62, gy, 8, C('#9a5a2e'))
    cv.poly([(gx - 78, gy - 88), (gx + 78, gy - 88), (gx, gy - 168)],
            C('#7c4520'))
    cv.poly([(gx - 78, gy - 88), (gx + 78, gy - 88), (gx, gy - 168)],
            C('#7c4520'))
    # icing roof edge + snow
    cv.line(gx - 78, gy - 88, gx, gy - 168, 13, WHITE)
    cv.line(gx + 78, gy - 88, gx, gy - 168, 13, WHITE)
    cv.line(gx - 78, gy - 84, gx + 78, gy - 84, 10, WHITE)
    for i in range(7):
        bauble(cv, gx - 60 + i * 20, gy - 78, 6,
               [RED, GOLD, GREEN_LT][i % 3])
    cv.rrect(gx - 20, gy - 58, gx + 20, gy, 16, C('#6e3c1a'))   # door
    cv.circle(gx + 11, gy - 28, 4, GOLD)
    cv.ellipse_ring(gx, gy - 118, 17, 17, 6, GREEN)             # wreath
    bauble(cv, gx, gy - 104, 5, RED)
    for sx in (-42, 42):
        cv.rrect(gx + sx - 14, gy - 66, gx + sx + 14, gy - 34, 6, AMBER)
        cv.line(gx + sx, gy - 66, gx + sx, gy - 34, 4, C('#6e3c1a'))
        cv.line(gx + sx - 14, gy - 50, gx + sx + 14, gy - 50, 4, C('#6e3c1a'))
    star(cv, gx, gy - 182, 13, GOLD)

    # rolling pin + spilled flour + paw prints (centre-left)
    cv.ellipse(392, 676, 96, 17, WHITE, 0.92)
    cv.ellipse(340, 668, 52, 13, WHITE, 0.9)
    cv.rrect(316, 640, 468, 664, 12, mix(WOOD_LT, CREAM, 0.3))
    cv.rrect(292, 646, 320, 658, 6, WOOD_DK)
    cv.rrect(464, 646, 492, 658, 6, WOOD_DK)
    paw_print(cv, 356, 700, 17, mix(WOOD_LT, WHITE, 0.75), 0.95, 0.4)
    paw_print(cv, 412, 706, 15, mix(WOOD_LT, WHITE, 0.75), 0.9, -0.3)

    # plate of croissants + cupcakes (centre-right)
    cv.ellipse(620, 682, 86, 17, SILVER_DK)
    cv.ellipse(620, 678, 86, 17, PAPER)
    croissant(cv, 578, 652, 58)
    croissant(cv, 662, 656, 52)
    steam(cv, 620, 624, 34, 0.45)
    cupcake(cv, 706, 630, 50, C('#f7c8d8'))

    # flour sack on the floor, front-left, paw-printed
    cv.poly([(104, 918), (114, 786), (206, 786), (216, 918)], PAPER)
    cv.poly([(104, 918), (114, 786), (140, 786), (134, 918)],
            mix(PAPER, CRUST, 0.18))
    cv.rrect(110, 770, 210, 800, 10, mix(PAPER, CRUST, 0.3))
    cv.ellipse(160, 776, 44, 14, WHITE)
    draw_text(cv, "FLOUR", 160, 862, 3.0, BROWN)
    paw_print(cv, 160, 826, 15, PINK_DK, 0.85)
    cv.ellipse(160, 922, 58, 11, WHITE, 0.35)

    # stool (drawn before its occupant)
    cv.ellipse(884, 958, 64, 16, WOOD_DK)
    cv.ellipse(884, 950, 64, 16, WOOD)
    for lx in (846, 922):
        cv.line(lx, 958, lx - 8, 1010, 12, WOOD_DK)

    # ---- mouse assistant in a Santa hat, holding a spoon ------------------
    mx, my = 884, 944
    cv.curve((mx + 26, my - 6), (mx + 66, my - 2), (mx + 62, my - 44), 6,
             PINK)
    cv.ellipse(mx, my - 26, 34, 30, C('#9aa3b2'))          # body
    cv.ellipse(mx - 4, my - 18, 22, 20, C('#c7cedb'))
    cv.circle(mx - 26, my - 66, 17, C('#9aa3b2'))          # ears
    cv.circle(mx + 20, my - 70, 17, C('#9aa3b2'))
    cv.circle(mx - 26, my - 66, 10, PINK)
    cv.circle(mx + 20, my - 70, 10, PINK)
    cv.ellipse(mx - 4, my - 52, 30, 26, C('#aab3c2'))      # head
    cv.ellipse(mx - 26, my - 42, 15, 11, C('#c7cedb'))     # snout
    cv.circle(mx - 40, my - 46, 5.5, PINK_DK)
    cv.circle(mx - 14, my - 58, 6.5, DARK)                 # eye
    cv.circle(mx - 16, my - 60, 2.2, WHITE)
    cv.line(mx - 38, my - 40, mx - 62, my - 36, 2.5, WHITE, 0.9)
    cv.line(mx - 38, my - 36, mx - 60, my - 28, 2.5, WHITE, 0.9)
    # Santa hat
    cv.poly([(mx - 30, my - 72), (mx + 26, my - 74), (mx + 44, my - 108)],
            RED)
    cv.rrect(mx - 34, my - 80, mx + 30, my - 64, 8, WHITE)
    cv.circle(mx + 46, my - 106, 10, WHITE)
    # spoon held up like a sceptre
    cv.line(mx - 30, my - 22, mx - 58, my - 66, 6, WOOD_LT)
    cv.ellipse(mx - 62, my - 74, 11, 15, WOOD_LT)
    cv.circle(mx - 30, my - 22, 9, C('#9aa3b2'))
    cv.ellipse(mx - 16, my + 2, 14, 7, PINK)               # feet
    cv.ellipse(mx + 14, my + 2, 14, 7, PINK)

    # floury paw prints on the floor
    paw_print(cv, 300, 952, 20, WHITE, 0.55, 0.5)
    paw_print(cv, 368, 978, 18, WHITE, 0.45, -0.2)
    paw_print(cv, 660, 966, 19, WHITE, 0.5, 0.3)
    paw_print(cv, 150, 982, 17, WHITE, 0.4, 0.9)

    # sparkles in the lamplight
    for sx, sy, sr in ((300, 420, 9), (724, 300, 8), (648, 150, 7),
                       (368, 250, 7), (780, 640, 8), (250, 560, 7)):
        star(cv, sx, sy, sr, C('#ffe9a8'))

    # soft vignette corners
    for cx_, cy_ in ((0, 0), (1024, 0)):
        cv.circle(cx_, cy_, 210, C('#0c2422'), 0.16)

    return cv


# -------------------------------------------------------------------- PNG
def downscale(buf):
    """Box-downscale the 2x canvas to 1024x1024 RGB bytes."""
    out = bytearray(W * H * 3)
    row = CW * 3
    for y in range(H):
        r0 = (2 * y) * row
        r1 = r0 + row
        o = y * W * 3
        for x in range(W):
            i = x * 6
            j = o + x * 3
            out[j] = (buf[r0 + i] + buf[r0 + i + 3] +
                      buf[r1 + i] + buf[r1 + i + 3]) >> 2
            out[j + 1] = (buf[r0 + i + 1] + buf[r0 + i + 4] +
                          buf[r1 + i + 1] + buf[r1 + i + 4]) >> 2
            out[j + 2] = (buf[r0 + i + 2] + buf[r0 + i + 5] +
                          buf[r1 + i + 2] + buf[r1 + i + 5]) >> 2
    return bytes(out)


def write_png(path, rgb):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        return (struct.pack('>I', len(data)) + tag + data +
                struct.pack('>I', zlib.crc32(tag + data) & 0xffffffff))

    png = (b'\x89PNG\r\n\x1a\n' +
           chunk(b'IHDR', struct.pack('>IIBBBBB', W, H, 8, 2, 0, 0, 0)) +
           chunk(b'IDAT', zlib.compress(bytes(raw), 9)) +
           chunk(b'IEND', b''))
    with open(path, 'wb') as f:
        f.write(png)
    return len(png)


def main():
    cv = build()
    rgb = downscale(cv.buf)
    out_dir = os.environ.get('MAKEFUN_OUTPUT_DIR')
    if out_dir:
        path = os.path.join(out_dir, 'entry.png')
    elif os.path.isdir('/output'):
        path = '/output/entry.png'
    else:
        os.makedirs('output', exist_ok=True)
        path = os.path.join('output', 'entry.png')
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    size = write_png(path, rgb)
    print(f'wrote {path} ({W}x{H}, {size} bytes)')


if __name__ == '__main__':
    main()
