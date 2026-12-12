"""Procedural PNG: the fridge at 3 a.m. — leftovers playing poker.

Pure standard library. Draws at 2x supersampling with a tiny software
rasterizer (rects, ellipses, polygons, thick lines), box-downsamples to
1024x1024 and encodes PNG via zlib/struct. Fully deterministic.
"""

import math
import os
import struct
import zlib

SIZE = 1024
SS = 2
W = SIZE * SS


class Canvas:
    def __init__(self):
        self.buf = bytearray(W * W * 3)

    def _blend_row(self, y, x0, x1, rgb, alpha):
        if y < 0 or y >= W:
            return
        x0 = max(0, x0)
        x1 = min(W - 1, x1)
        if x1 < x0:
            return
        base = y * W * 3
        if alpha >= 255:
            self.buf[base + x0 * 3: base + (x1 + 1) * 3] = bytes(rgb) * (x1 - x0 + 1)
            return
        inv = 255 - alpha
        r, g, b = rgb
        for x in range(x0, x1 + 1):
            i = base + x * 3
            self.buf[i] = (r * alpha + self.buf[i] * inv) // 255
            self.buf[i + 1] = (g * alpha + self.buf[i + 1] * inv) // 255
            self.buf[i + 2] = (b * alpha + self.buf[i + 2] * inv) // 255

    def rect(self, x, y, w, h, rgb, alpha=255):
        x0, y0 = int(x * SS), int(y * SS)
        x1, y1 = int((x + w) * SS) - 1, int((y + h) * SS) - 1
        for yy in range(y0, y1 + 1):
            self._blend_row(yy, x0, x1, rgb, alpha)

    def ellipse(self, cx, cy, rx, ry, rgb, alpha=255):
        y0, y1 = int((cy - ry) * SS), int((cy + ry) * SS)
        for yy in range(y0, y1 + 1):
            t = ((yy / SS) - cy) / ry
            if abs(t) > 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            self._blend_row(yy, int((cx - dx) * SS), int((cx + dx) * SS), rgb, alpha)

    def circle(self, cx, cy, r, rgb, alpha=255):
        self.ellipse(cx, cy, r, r, rgb, alpha)

    def ring(self, cx, cy, r, width, rgb, alpha=255):
        steps = max(24, int(r * 2))
        for i in range(steps + 1):
            a = 2 * math.pi * i / steps
            self.circle(cx + r * math.cos(a), cy + r * math.sin(a), width / 2, rgb, alpha)

    def polygon(self, pts, rgb, alpha=255):
        ys = [p[1] for p in pts]
        y0, y1 = int(min(ys) * SS), int(max(ys) * SS)
        n = len(pts)
        for yy in range(y0, y1 + 1):
            y = yy / SS
            xs = []
            for i in range(n):
                x1, y1p = pts[i]
                x2, y2p = pts[(i + 1) % n]
                if (y1p <= y < y2p) or (y2p <= y < y1p):
                    xs.append(x1 + (y - y1p) * (x2 - x1) / (y2p - y1p))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self._blend_row(yy, int(xs[i] * SS), int(xs[i + 1] * SS), rgb, alpha)

    def line(self, x1, y1, x2, y2, width, rgb, alpha=255):
        dist = math.hypot(x2 - x1, y2 - y1)
        steps = max(2, int(dist * SS))
        for i in range(steps + 1):
            t = i / steps
            self.circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, width / 2, rgb, alpha)

    def rrect(self, x, y, w, h, rad, rgb, alpha=255):
        self.rect(x + rad, y, w - 2 * rad, h, rgb, alpha)
        self.rect(x, y + rad, w, h - 2 * rad, rgb, alpha)
        for cx, cy in ((x + rad, y + rad), (x + w - rad, y + rad),
                       (x + rad, y + h - rad), (x + w - rad, y + h - rad)):
            self.circle(cx, cy, rad, rgb, alpha)


# Palette
INK = (24, 22, 34)
WALL_TOP = (16, 20, 44)
WALL_BOT = (8, 10, 26)
FLOOR = (26, 20, 30)
GLOW = (255, 236, 180)
FRIDGE_OUT = (94, 122, 134)
FRIDGE_IN = (250, 244, 214)
SHELF = (214, 226, 224)
CHEESE = (246, 196, 64)
CHEESE_D = (222, 158, 40)
WHITE = (252, 250, 244)
RED = (208, 48, 56)
BLUE = (52, 96, 200)
GREEN = (46, 160, 92)
BLACK = (18, 18, 24)


def background(c):
    for row in range(SIZE):
        t = row / SIZE
        rgb = tuple(int(WALL_TOP[i] + (WALL_BOT[i] - WALL_TOP[i]) * t) for i in range(3))
        c.rect(0, row, SIZE, 1, rgb)
    c.rect(0, 846, SIZE, SIZE - 846, FLOOR)
    for x in range(0, SIZE, 128):
        c.line(x, 846, x - 60, SIZE, 3, (16, 12, 20))
    c.line(0, 846, SIZE, 846, 4, (40, 32, 44))
    # moon window, top right
    c.rrect(856, 56, 128, 168, 10, (30, 40, 78))
    c.rrect(866, 66, 108, 148, 8, (14, 24, 58))
    c.circle(936, 112, 26, (244, 238, 200))
    c.circle(924, 104, 22, (14, 24, 58))
    for sx, sy in ((892, 92), (906, 150), (952, 176), (884, 196)):
        c.circle(sx, sy, 3, (220, 228, 255))
    c.line(920, 66, 920, 214, 5, (30, 40, 78))
    c.line(866, 140, 974, 140, 5, (30, 40, 78))


def clock(c):
    cx, cy, r = 118, 128, 72
    c.circle(cx, cy, r + 8, (52, 58, 84))
    c.circle(cx, cy, r, (238, 234, 220))
    for i in range(12):
        a = 2 * math.pi * i / 12
        c.circle(cx + (r - 12) * math.cos(a), cy + (r - 12) * math.sin(a), 4, INK)
    c.line(cx, cy, cx, cy - 44, 8, INK)          # minute hand up
    c.line(cx, cy, cx + 38, cy, 10, RED)         # hour hand on 3
    c.circle(cx, cy, 7, INK)


def jar(c, x, y, w, h, body, lid):
    c.rrect(x, y, w, h, 8, body)
    c.rrect(x - 2, y - 12, w + 4, 14, 5, lid)
    c.rect(x + 6, y + 10, 7, h - 24, WHITE, 90)


def fridge(c):
    # halo of light spilling into the dark kitchen
    c.ellipse(512, 500, 470, 430, GLOW, 26)
    c.ellipse(512, 500, 380, 350, GLOW, 30)
    # cabinet
    c.rrect(196, 118, 470, 742, 26, FRIDGE_OUT)
    c.rrect(216, 138, 430, 702, 18, FRIDGE_IN)
    c.ellipse(431, 470, 215, 330, (255, 250, 226), 120)
    # shelves with sleepy jars and bottles
    for sy in (300, 452, 604):
        c.rect(228, sy, 406, 12, SHELF)
        c.rect(228, sy + 12, 406, 5, (178, 196, 196))
    jar(c, 252, 224, 52, 76, (232, 120, 90), RED)
    jar(c, 322, 240, 44, 60, (150, 196, 120), GREEN)
    c.rrect(392, 206, 34, 94, 12, (120, 170, 220))
    c.rect(402, 188, 14, 22, BLUE)
    jar(c, 452, 232, 58, 68, (246, 210, 110), (200, 140, 40))
    c.ellipse(566, 272, 44, 28, (240, 240, 235))
    c.ellipse(566, 264, 36, 20, (250, 250, 248))
    jar(c, 258, 384, 46, 68, (196, 140, 200), (130, 80, 160))
    c.rrect(540, 366, 40, 86, 14, (240, 160, 90))
    c.rect(552, 348, 16, 22, RED)
    jar(c, 600, 392, 40, 60, (140, 210, 190), (40, 140, 130))
    # crisper drawer hint at the bottom
    c.rrect(240, 756, 382, 62, 12, (226, 236, 228))
    c.rrect(392, 776, 78, 12, 6, (160, 182, 182))
    # open door, swung toward the viewer on the right
    door = [(666, 138), (866, 212), (866, 792), (666, 856)]
    c.polygon(door, (110, 140, 152))
    inner = [(682, 168), (848, 234), (848, 764), (682, 822)]
    c.polygon(inner, (238, 242, 228))
    for t in (0.30, 0.55, 0.80):
        y1 = 168 + (822 - 168) * t
        y2 = 234 + (764 - 234) * t
        c.line(690, y1, 840, y2, 10, SHELF)
    jar(c, 716, 300, 40, 58, (246, 190, 90), RED)
    jar(c, 776, 330, 36, 52, (160, 205, 140), GREEN)
    c.rrect(724, 470, 34, 78, 12, (235, 130, 140))
    c.rect(734, 452, 14, 20, RED)
    jar(c, 786, 500, 38, 54, (150, 180, 230), BLUE)
    c.line(664, 150, 664, 844, 6, (70, 96, 108))


def eyes(c, x, y, gap, r=7, look=0):
    for s in (-1, 1):
        c.circle(x + s * gap, y, r + 4, WHITE)
        c.circle(x + s * gap + look, y + 1, r, BLACK)
        c.circle(x + s * gap + look + 2, y - 2, 2, WHITE)


def milk_carton(c, x, y):
    # body + folded top; the nervous loser, sweating
    c.polygon([(x - 52, y), (x + 52, y), (x + 52, y + 150), (x - 52, y + 150)], WHITE)
    c.polygon([(x - 52, y), (x, y - 52), (x + 52, y)], (210, 226, 240))
    c.polygon([(x, y - 52), (x + 52, y), (x + 20, y)], (186, 206, 228))
    c.rect(x - 52, y + 96, 104, 54, BLUE)
    c.circle(x, y + 123, 17, WHITE)
    eyes(c, x, y + 42, 20, 6, look=5)
    c.ellipse(x, y + 78, 13, 16, BLACK)          # worried open mouth
    c.line(x - 34, y + 24, x - 10, y + 32, 6, BLACK)
    c.line(x + 34, y + 24, x + 10, y + 32, 6, BLACK)
    for dx, dy in ((-66, 6), (66, -4), (-60, 44), (62, 40)):
        c.ellipse(x + dx, y + dy, 7, 12, (120, 196, 240))
        c.polygon([(x + dx - 7, y + dy - 2), (x + dx + 7, y + dy - 2),
                   (x + dx, y + dy - 22)], (120, 196, 240))
    c.line(x - 52, y + 110, x - 92, y + 76, 11, WHITE)   # arms up in panic
    c.line(x + 52, y + 110, x + 92, y + 76, 11, WHITE)


def egg(c, x, y):
    c.ellipse(x, y, 58, 74, (250, 246, 236))
    c.ellipse(x - 18, y - 26, 18, 26, WHITE, 160)
    eyes(c, x, y - 12, 21, 8)
    c.ellipse(x, y + 30, 15, 20, BLACK)          # shocked O mouth
    c.line(x - 38, y - 44, x - 14, y - 52, 6, BLACK)
    c.line(x + 38, y - 44, x + 14, y - 52, 6, BLACK)
    c.line(x - 54, y + 34, x - 88, y + 8, 10, (250, 246, 236))
    c.line(x + 54, y + 34, x + 88, y + 8, 10, (250, 246, 236))


def carrot(c, x, y):
    # angry: green top, tapered orange body
    for a in (-0.7, -0.25, 0.25, 0.7):
        c.line(x, y - 78, x + 46 * math.sin(a), y - 138, 13, (58, 168, 84))
    c.polygon([(x - 44, y - 84), (x + 44, y - 84), (x + 10, y + 92),
               (x - 10, y + 92)], (244, 128, 44))
    c.ellipse(x, y - 84, 44, 14, (250, 150, 70))
    for dy, wdt in ((-34, 26), (2, 20), (38, 14)):
        c.line(x - wdt, y + dy, x + wdt, y + dy + 6, 6, (206, 96, 28))
    eyes(c, x, y - 46, 18, 6, look=-4)
    c.line(x - 32, y - 68, x - 8, y - 56, 8, BLACK)   # furious brows
    c.line(x + 32, y - 68, x + 8, y - 56, 8, BLACK)
    c.line(x - 14, y + 24, x + 14, y + 16, 7, BLACK)  # grimace
    c.line(x - 40, y + 6, x - 78, y + 34, 10, (244, 128, 44))
    c.line(x + 40, y + 6, x + 78, y - 22, 10, (244, 128, 44))


def pickle(c, x, y):
    # the cool winner: sunglasses, smirk, leaning back
    c.rrect(x - 40, y - 104, 80, 208, 40, (74, 160, 76))
    for dx, dy in ((-18, -60), (16, -30), (-14, 6), (18, 44), (-16, 74)):
        c.circle(x + dx, y + dy, 6, (96, 186, 96))
    c.rect(x - 46, y - 72, 92, 30, BLACK)        # shades
    c.rrect(x - 44, y - 74, 38, 34, 10, (30, 30, 40))
    c.rrect(x + 6, y - 74, 38, 34, 10, (30, 30, 40))
    c.line(x - 36, y - 66, x - 16, y - 48, 5, (150, 200, 230))
    c.line(x + 14, y - 66, x + 34, y - 48, 5, (150, 200, 230))
    for i in range(9):                            # smirk arc
        a = math.radians(20 + i * 14)
        c.circle(x + 4 + 22 * math.cos(a), y - 6 + 14 * math.sin(a), 4, BLACK)
    c.line(x - 38, y + 30, x - 84, y + 66, 11, (74, 160, 76))
    c.line(x + 38, y + 30, x + 80, y - 6, 11, (74, 160, 76))


def card(c, x, y, suit_rgb, pips):
    c.rrect(x, y, 62, 88, 8, WHITE)
    c.rrect(x, y, 62, 88, 8, WHITE)
    for dx, dy in pips:
        c.circle(x + dx, y + dy, 8, suit_rgb)
    c.circle(x + 13, y + 14, 5, suit_rgb)
    c.circle(x + 49, y + 74, 5, suit_rgb)


def chip_stack(c, x, y, n, rgb):
    for i in range(n):
        yy = y - i * 13
        c.ellipse(x, yy, 34, 12, rgb)
        c.ellipse(x, yy - 3, 34, 12, tuple(min(255, v + 36) for v in rgb))
        for a in range(0, 360, 60):
            c.circle(x + 27 * math.cos(math.radians(a)),
                     yy - 3 + 8 * math.sin(math.radians(a)), 4, WHITE)


def table_and_game(c):
    # cheese-wedge poker table
    c.polygon([(196, 724), (828, 724), (884, 836), (140, 836)], CHEESE)
    c.polygon([(140, 836), (884, 836), (884, 884), (140, 884)], CHEESE_D)
    c.ellipse(512, 724, 316, 34, (252, 214, 96))
    for hx, hy, hr in ((300, 786, 26), (470, 812, 18), (660, 780, 30),
                       (780, 820, 16), (560, 756, 13), (238, 828, 12)):
        c.ellipse(hx, hy, hr, hr * 0.55, CHEESE_D)
    # community cards
    card(c, 398, 668, RED, [(31, 30), (18, 54), (44, 54)])
    card(c, 472, 660, BLACK, [(31, 44)])
    card(c, 546, 668, RED, [(20, 28), (42, 28), (20, 60), (42, 60)])
    # held cards near each player
    card(c, 262, 640, BLACK, [(31, 30), (31, 58)])
    card(c, 700, 636, RED, [(31, 44)])
    # chips: pickle (right) is winning big, milk (left) nearly broke
    chip_stack(c, 238, 742, 2, BLUE)
    chip_stack(c, 420, 770, 4, RED)
    chip_stack(c, 612, 766, 5, GREEN)
    chip_stack(c, 792, 752, 9, RED)
    chip_stack(c, 726, 786, 6, BLUE)
    # scattered chips in the pot
    for x, y, rgb in ((492, 756, RED), (536, 766, BLUE), (512, 782, GREEN)):
        c.ellipse(x, y, 26, 10, rgb)
        c.ellipse(x, y - 3, 26, 10, tuple(min(255, v + 36) for v in rgb))


def render():
    c = Canvas()
    background(c)
    clock(c)
    fridge(c)
    # players gathered in the fridge light, behind the cheese table
    milk_carton(c, 286, 520)
    egg(c, 452, 596)
    carrot(c, 606, 588)
    pickle(c, 756, 600)
    table_and_game(c)
    # warm light pool on the floor, brightest under the open door
    c.ellipse(512, 918, 380, 52, GLOW, 34)
    c.ellipse(640, 906, 210, 36, GLOW, 30)
    return c


def encode_png(c):
    raw = bytearray()
    buf = c.buf
    for y in range(SIZE):
        raw.append(0)
        row0 = (y * SS) * W * 3
        row1 = (y * SS + 1) * W * 3
        for x in range(SIZE):
            i0 = row0 + x * SS * 3
            i1 = row1 + x * SS * 3
            for ch in range(3):
                total = (buf[i0 + ch] + buf[i0 + 3 + ch]
                         + buf[i1 + ch] + buf[i1 + 3 + ch])
                raw.append(total // 4)

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b""))


def main() -> None:
    os.makedirs("/output", exist_ok=True)
    with open("/output/entry.png", "wb") as fh:
        fh.write(encode_png(render()))


if __name__ == "__main__":
    main()
