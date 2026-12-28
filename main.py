#!/usr/bin/env python3
"""Definitely Innocent: the cat, the sofa, and all the evidence.

One deterministic 1024x1024 PNG, Python standard library only. Painted on a
2048x2048 supersampled canvas (scanline polygons, ellipses, capsule strokes),
box-downsampled, PNG written with zlib/struct. No fonts, no captions, no
external images, no randomness: identical output every run.
"""
import math
import os
import struct
import zlib

S = 2
W = H = 1024
CW, CH = W * S, H * S


def hx(code):
    code = code.lstrip("#")
    return tuple(int(code[i:i + 2], 16) for i in (0, 2, 4))


class Canvas:
    def __init__(self):
        self.px = bytearray(CW * CH * 3)

    def _span(self, y, x0, x1, rgb):
        if y < 0 or y >= CH:
            return
        x0 = max(0, int(x0)); x1 = min(CW - 1, int(x1))
        if x1 < x0:
            return
        i = (y * CW + x0) * 3
        self.px[i:i + (x1 - x0 + 1) * 3] = bytes(rgb) * (x1 - x0 + 1)

    def vgrad(self, top, bottom, y0=0, y1=H):
        for yy in range(int(y0 * S), int(y1 * S)):
            t = (yy / S - y0) / max(1.0, y1 - y0)
            rgb = tuple(round(top[k] + (bottom[k] - top[k]) * t) for k in range(3))
            self._span(yy, 0, CW - 1, rgb)

    def rect(self, x, y, w, h, rgb):
        for yy in range(int(y * S), int((y + h) * S)):
            self._span(yy, x * S, (x + w) * S - 1, rgb)

    def ellipse(self, cx, cy, rx, ry, rgb):
        for yy in range(int((cy - ry) * S), int((cy + ry) * S) + 1):
            dy = (yy / S - cy) / ry
            if abs(dy) >= 1:
                continue
            dx = rx * math.sqrt(1 - dy * dy)
            self._span(yy, (cx - dx) * S, (cx + dx) * S, rgb)

    def circle(self, cx, cy, r, rgb):
        self.ellipse(cx, cy, r, r, rgb)

    def poly(self, pts, rgb):
        ys = [p[1] for p in pts]
        for yy in range(int(min(ys) * S), int(max(ys) * S) + 1):
            y = yy / S
            nodes = []
            for i in range(len(pts)):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % len(pts)]
                if (y1 <= y < y2) or (y2 <= y < y1):
                    nodes.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self._span(yy, nodes[i] * S, nodes[i + 1] * S, rgb)

    def line(self, x1, y1, x2, y2, width, rgb):
        ang = math.atan2(y2 - y1, x2 - x1) + math.pi / 2
        ox, oy = math.cos(ang) * width / 2, math.sin(ang) * width / 2
        self.poly([(x1 + ox, y1 + oy), (x2 + ox, y2 + oy),
                   (x2 - ox, y2 - oy), (x1 - ox, y1 - oy)], rgb)
        self.circle(x1, y1, width / 2, rgb)
        self.circle(x2, y2, width / 2, rgb)

    def ring(self, cx, cy, r, width, rgb, a0=0.0, a1=360.0):
        steps = max(24, int(abs(a1 - a0)))
        for i in range(steps + 1):
            a = math.radians(a0 + (a1 - a0) * i / steps)
            self.circle(cx + r * math.cos(a), cy + r * math.sin(a), width / 2, rgb)

    def blob(self, cx, cy, rx, ry, wobble, seed, rgb):
        pts = []
        for i in range(48):
            a = 2 * math.pi * i / 48
            k = 1 + wobble * math.sin(3 * a + seed) + 0.5 * wobble * math.sin(5 * a + seed * 2)
            pts.append((cx + rx * k * math.cos(a), cy + ry * k * math.sin(a)))
        self.poly(pts, rgb)

    def heart(self, cx, cy, size, rgb):
        self.circle(cx - size * 0.42, cy - size * 0.25, size * 0.48, rgb)
        self.circle(cx + size * 0.42, cy - size * 0.25, size * 0.48, rgb)
        self.poly([(cx - size * 0.86, cy - size * 0.05),
                   (cx + size * 0.86, cy - size * 0.05),
                   (cx, cy + size)], rgb)

    def downsample(self):
        out = bytearray(W * H * 3)
        for y in range(H):
            for x in range(W):
                acc = [0, 0, 0]
                for dy in range(S):
                    base = ((y * S + dy) * CW + x * S) * 3
                    for dx in range(S):
                        i = base + dx * 3
                        acc[0] += self.px[i]; acc[1] += self.px[i + 1]; acc[2] += self.px[i + 2]
                j = (y * W + x) * 3
                out[j] = acc[0] // 4; out[j + 1] = acc[1] // 4; out[j + 2] = acc[2] // 4
        return bytes(out)


def write_png(path, raw):
    def chunk(tag, data):
        body = tag + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xffffffff)
    scan = b"".join(b"\x00" + raw[y * W * 3:(y + 1) * W * 3] for y in range(H))
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(scan, 9))
           + chunk(b"IEND", b""))
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


# palette -----------------------------------------------------------------
WALL, WALL_D, FLOOR = hx("f3dfc2"), hx("e6c9a0"), hx("b57a45")
SOFA, SOFA_D, SOFA_L = hx("3e7d8c"), hx("2c5c69"), hx("57a0ae")
CAT, CAT_D, CREAM = hx("f2a65a"), hx("d17f35"), hx("fff3d6")
INK, WHITE, PINK = hx("2b2b33"), hx("ffffff"), hx("ffb3ab")
RED, GOLD, TEAL = hx("e4574d"), hx("f4b942"), hx("2aa198")
STUFF, WOOD, GREEN = hx("fffaf0"), hx("7c4520"), hx("6ab04c")


def room(c):
    c.vgrad(WALL, WALL_D, 0, 780)
    c.rect(0, 780, 1024, 244, FLOOR)
    for x in range(-160, 1200, 180):
        c.line(x, 1024, x + 110, 780, 5, hx("9c6636"))
    c.line(0, 780, 1024, 780, 8, WOOD)
    # rug with rings
    c.ellipse(512, 918, 440, 92, RED)
    c.ellipse(512, 918, 392, 76, hx("f2d8a7"))
    c.ellipse(512, 918, 330, 58, hx("e88a6d"))
    # crooked picture of a fish, knocked sideways by *someone*
    c.poly([(96, 128), (316, 84), (348, 272), (128, 316)], WOOD)
    c.poly([(118, 140), (302, 102), (328, 258), (144, 296)], hx("bfe6f2"))
    c.ellipse(224, 196, 62, 34, GOLD)
    c.poly([(282, 196), (326, 166), (326, 226)], hx("e09a2b"))
    c.circle(196, 188, 8, INK)
    c.ring(160, 150, 12, 5, WHITE)
    # window right with evening light and a torn curtain hem
    c.rect(806, 84, 170, 250, WOOD)
    c.rect(822, 100, 138, 218, hx("ffd9a8"))
    c.circle(918, 150, 34, GOLD)
    c.line(891, 100, 891, 318, 9, WOOD)
    c.poly([(806, 84), (862, 84), (846, 250), (822, 214), (806, 268)], TEAL)
    c.poly([(976, 84), (924, 84), (940, 230), (958, 196), (976, 244)], TEAL)
    # floor lamp, shade askew
    c.line(84, 780, 84, 470, 12, INK)
    c.ellipse(84, 788, 52, 14, INK)
    c.poly([(30, 470), (150, 430), (176, 540), (52, 566)], GOLD)
    c.ellipse(108, 540, 52, 16, hx("ffe29a"))
    # plant pot tipped over, soil spilled
    c.poly([(884, 880), (972, 880), (952, 962), (904, 962)], hx("c96f4a"))
    c.blob(928, 876, 58, 20, 0.2, 1.0, hx("5b3a24"))
    for ang in (-70, -40, -10, 25):
        a = math.radians(ang)
        x2, y2 = 928 + 92 * math.cos(a), 872 + 92 * math.sin(a)
        c.line(928, 872, x2, y2, 11, GREEN)
        c.ellipse(x2, y2, 24, 13, hx("7fbc6d"))


def claw_marks(c, x, y, length, angle_deg, rgb=WHITE, width=9):
    """Four parallel slashes: the signature nobody signed."""
    a = math.radians(angle_deg)
    px, py = math.cos(a + math.pi / 2), math.sin(a + math.pi / 2)
    for i in range(4):
        ox, oy = px * (i - 1.5) * 17, py * (i - 1.5) * 17
        c.line(x + ox, y + oy,
               x + ox + length * math.cos(a), y + oy + length * math.sin(a),
               width, rgb)


def sofa(c):
    # backrest, two cushions: left merely sat on, right thoroughly wrecked
    c.rect(330, 330, 620, 300, SOFA_D)
    c.ellipse(640, 340, 310, 58, SOFA_D)
    c.rect(356, 356, 278, 252, SOFA)
    c.rect(650, 356, 278, 252, SOFA)
    c.ellipse(495, 364, 139, 22, SOFA_L)
    c.ellipse(789, 364, 139, 22, SOFA_L)
    # cat-shaped dent pressed into the right back cushion
    c.ellipse(800, 500, 82, 88, SOFA_D)
    c.circle(800, 420, 46, SOFA_D)
    c.poly([(762, 392), (778, 348), (796, 386)], SOFA_D)
    c.poly([(838, 392), (822, 348), (804, 386)], SOFA_D)
    # seat cushions
    c.rect(340, 596, 300, 96, SOFA_L)
    c.rect(652, 596, 300, 96, SOFA_L)
    c.ellipse(490, 602, 150, 18, hx("6cb2c0"))
    c.ellipse(802, 602, 150, 18, hx("6cb2c0"))
    # base + stubby legs
    c.rect(330, 684, 620, 92, SOFA_D)
    c.rect(368, 776, 34, 44, WOOD)
    c.rect(884, 776, 34, 44, WOOD)
    # armrests: left pristine, right shredded to ribbons
    c.rect(300, 478, 92, 298, SOFA)
    c.ellipse(346, 486, 48, 34, SOFA_L)
    c.rect(892, 478, 92, 298, SOFA)
    c.ellipse(938, 486, 48, 34, SOFA_L)
    claw_marks(c, 908, 540, 96, 78, WHITE, 6)
    claw_marks(c, 926, 660, 78, 96, hx("d9f0f2"), 6)
    for i in range(5):   # fabric ribbons curling off the arm
        y = 560 + i * 42
        c.ring(986, y, 20, 9, SOFA_L, -60, 190)
    # the big tear in the right seat cushion, stuffing erupting
    c.poly([(700, 640), (820, 612), (896, 652), (800, 690), (712, 678)], SOFA_D)
    for x, y, r in [(760, 632, 46), (824, 644, 40), (792, 604, 34), (716, 656, 30), (862, 628, 28)]:
        c.blob(x, y, r, r * 0.72, 0.28, x * 0.01, STUFF)
    claw_marks(c, 676, 420, 104, 62, WHITE, 6)
    claw_marks(c, 420, 640, 70, 24, hx("d9f0f2"), 6)
    # a spring has escaped and is enjoying its freedom
    pts = [(806 + (26 if i % 2 else -26), 596 - i * 17) for i in range(7)]
    for i in range(len(pts) - 1):
        c.line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], 9, hx("8fa3ab"))
    c.circle(pts[-1][0], pts[-1][1] - 12, 13, RED)
    # toppled cushion on the floor, clawed, stuffing trail to the cat
    c.poly([(560, 856), (760, 824), (796, 916), (596, 952)], SOFA)
    c.poly([(584, 862), (744, 836), (772, 904), (612, 932)], SOFA_L)
    claw_marks(c, 630, 856, 80, 30, WHITE, 6)
    c.blob(742, 884, 40, 28, 0.3, 2.0, STUFF)
    for x, y, r in [(540, 900, 26), (478, 928, 20), (420, 902, 16), (852, 940, 22), (910, 896, 17)]:
        c.blob(x, y, r, r * 0.66, 0.3, x * 0.013, STUFF)
    # orange fur tufts everywhere the sofa was "never touched"
    for x, y in [(470, 470), (720, 520), (880, 430), (560, 640), (940, 620), (660, 880), (396, 560)]:
        for k in range(3):
            c.line(x, y, x - 11 + k * 11, y - 19, 5, CAT)


def cat(c):
    """Sitting beside the evidence. Halo optional. Innocence total."""
    # tail wrapped neatly around the paws -- with stuffing stuck to it
    c.ring(238, 838, 96, 40, CAT, 8, 168)
    c.ring(238, 838, 96, 40, CAT_D, 8, 52)
    c.blob(330, 884, 26, 18, 0.3, 1.0, STUFF)
    # haunches and upright body
    c.ellipse(158, 806, 66, 84, CAT_D)
    c.ellipse(318, 806, 66, 84, CAT_D)
    c.ellipse(238, 730, 104, 148, CAT)
    c.ellipse(238, 772, 62, 96, CREAM)
    # tabby stripes
    for y in (640, 684, 728):
        c.line(152, y, 196, y + 10, 13, CAT_D)
        c.line(324, y, 280, y + 10, 13, CAT_D)
    # front legs pressed together, paws side by side like a choirboy
    c.line(212, 742, 206, 876, 40, CAT)
    c.line(264, 742, 270, 876, 40, CAT)
    c.ellipse(204, 892, 34, 20, CREAM)
    c.ellipse(272, 892, 34, 20, CREAM)
    for x in (204, 272):
        c.line(x - 12, 882, x - 12, 898, 5, CAT_D)
        c.line(x + 12, 882, x + 12, 898, 5, CAT_D)
    # ...except one paw has a thread and a wad of stuffing on it
    c.blob(292, 878, 24, 17, 0.3, 3.0, STUFF)
    c.ring(316, 850, 22, 6, hx("d9f0f2"), 120, 400)
    # head, big and round
    c.poly([(160, 512), (176, 400), (238, 470)], CAT)     # ears
    c.poly([(316, 512), (300, 400), (238, 470)], CAT)
    c.poly([(178, 492), (186, 430), (222, 472)], PINK)
    c.poly([(298, 492), (290, 430), (254, 472)], PINK)
    c.circle(238, 548, 112, CAT)
    c.ellipse(238, 596, 66, 48, CREAM)
    for x in (204, 238, 272):                              # forehead stripes
        c.line(x, 448, x, 486, 11, CAT_D)
    # the face: huge eyes looking innocently AWAY from the sofa
    for x in (196, 280):
        c.ellipse(x, 540, 27, 34, WHITE)
        c.ellipse(x - 11, 532, 13, 19, INK)
        c.circle(x - 16, 522, 6, WHITE)
        c.ring(x, 496, 30, 8, CAT_D, 195, 345)             # raised brows
    c.poly([(226, 586), (250, 586), (238, 602)], PINK)    # nose
    c.ring(224, 606, 15, 7, INK, 20, 160)                  # tiny "who, me?" mouth
    c.ring(252, 606, 15, 7, INK, 20, 160)
    c.ellipse(162, 592, 24, 15, PINK)
    c.ellipse(314, 592, 24, 15, PINK)
    for side in (-1, 1):                                   # whiskers
        for k, dy in enumerate((-14, 4, 22)):
            c.line(238 + side * 52, 592 + dy // 2,
                   238 + side * 138, 578 + dy, 6, WHITE)
    # a single sofa thread draped over one ear. Never touched it.
    c.ring(300, 452, 30, 7, SOFA_L, 90, 330)
    c.blob(326, 486, 17, 13, 0.3, 4.0, STUFF)
    # halo, slightly crooked
    c.ellipse(238, 372, 60, 21, GOLD)
    c.ellipse(238, 372, 45, 11, WALL)


def extras(c):
    # yarn ball unravelled across the rug, string leading to the sofa
    c.circle(120, 950, 42, TEAL)
    for a in (20, 70, 120, 160):
        c.ring(120, 950, 34, 7, hx("1d7a70"), a, a + 150)
    pts = [(158, 962), (260, 986), (380, 958), (500, 984), (620, 946), (720, 920)]
    for i in range(len(pts) - 1):
        c.line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], 7, TEAL)
    # scratching post in the corner: pristine, untouched, ignored
    c.rect(936, 560, 56, 220, hx("d8b98a"))
    for y in range(576, 776, 28):
        c.line(936, y, 992, y, 6, hx("b8935e"))
    c.rect(916, 776, 96, 18, WOOD)
    c.ellipse(964, 548, 44, 20, hx("d8b98a"))
    c.circle(964, 522, 17, RED)
    # drifting fur in the lamplight
    for i, (x, y) in enumerate([(420, 300), (600, 220), (760, 300), (520, 420),
                                (880, 520), (360, 520), (680, 160)]):
        c.blob(x, y, 17, 10, 0.3, i * 1.7, CAT if i % 2 else STUFF)
    # paw prints in spilled stuffing, leading away from the scene
    for x, y in [(452, 846), (396, 876), (346, 846)]:
        c.ellipse(x, y, 17, 13, STUFF)
        for t in range(3):
            c.circle(x - 14 + t * 14, y - 16, 6, STUFF)


def main():
    # The joke is told back to front: room first, then the shredded sofa
    # with stuffing and claw marks as the evidence, then the wide-eyed
    # cat sitting innocently beside it, halo crooked, thread on its ear.
    c = Canvas()
    room(c)
    sofa(c)
    cat(c)
    extras(c)
    path = os.environ.get("ENTRY_PNG", "/output/entry.png")
    size = write_png(path, c.downsample())
    print(f"wrote {path}: {W}x{H}, {size} bytes")


if __name__ == "__main__":
    main()
