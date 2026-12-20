#!/usr/bin/env python3
"""Caught Red-Handed: The Guilty Cat.

A flat-cartoon scene drawn from scratch with the Python standard library
only: an orange tabby frozen mid-lick, cleaning coffee off its own paw,
beside the mug it just knocked over. Renders deterministically to
/output/entry.png (1024x1024) with 2x supersampling for smooth edges.
"""

import hashlib
import math
import os
import struct
import zlib

W = 1024
H = 1024
SS = 2  # supersampling factor; everything is drawn at W*SS, then averaged

# Palette: warm kitchen cream, teal mug, orange tabby, coffee brown.
INK = (43, 32, 24)
WALL = (247, 231, 199)
WALL_SHADE = (238, 216, 175)
GLOW = (253, 243, 214)
TABLE = (199, 138, 79)
TABLE_DARK = (166, 106, 56)
TABLE_LINE = (178, 118, 64)
CAT = (244, 150, 62)
CAT_DARK = (217, 111, 38)
CAT_LIGHT = (255, 183, 102)
CREAM = (255, 244, 224)
PINK = (244, 130, 148)
PINK_DARK = (222, 96, 120)
TEAL = (24, 138, 140)
TEAL_DARK = (16, 104, 110)
TEAL_LIGHT = (64, 175, 174)
COFFEE = (92, 50, 30)
COFFEE_DARK = (66, 34, 20)
COFFEE_LIGHT = (138, 86, 52)
WHITE = (255, 253, 248)
YELLOW = (250, 197, 66)
RED = (214, 69, 55)


class Canvas:
    """Tiny RGB rasterizer: scanline spans, stamped strokes, no libraries."""

    def __init__(self, width, height, scale):
        self.w = width * scale
        self.h = height * scale
        self.s = scale
        self.px = bytearray(self.w * self.h * 3)

    def _span(self, y, x0, x1, color):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, x0)
        x1 = min(self.w - 1, x1)
        if x1 < x0:
            return
        start = (y * self.w + x0) * 3
        self.px[start:start + (x1 - x0 + 1) * 3] = bytes(color) * (x1 - x0 + 1)

    def fill_all(self, color):
        self.px[:] = bytes(color) * (self.w * self.h)

    def rect(self, x0, y0, x1, y1, color):
        s = self.s
        for y in range(int(y0 * s), int(y1 * s) + 1):
            self._span(y, int(x0 * s), int(x1 * s), color)

    def ellipse(self, cx, cy, rx, ry, color):
        s = self.s
        top = int((cy - ry) * s)
        bottom = int((cy + ry) * s)
        for y in range(top, bottom + 1):
            t = ((y / s) - cy) / ry
            if -1.0 <= t <= 1.0:
                dx = rx * math.sqrt(1.0 - t * t)
                self._span(y, int((cx - dx) * s), int((cx + dx) * s), color)

    def ring_ellipse(self, cx, cy, rx, ry, color, width, fill=None):
        self.ellipse(cx, cy, rx, ry, color)
        if fill is not None:
            self.ellipse(cx, cy, rx - width, ry - width, fill)

    def polygon(self, points, color):
        s = self.s
        ys = [p[1] for p in points]
        top = int(min(ys) * s)
        bottom = int(max(ys) * s)
        n = len(points)
        for y in range(top, bottom + 1):
            fy = y / s
            nodes = []
            for i in range(n):
                x_a, y_a = points[i]
                x_b, y_b = points[(i + 1) % n]
                if (y_a <= fy < y_b) or (y_b <= fy < y_a):
                    nodes.append(x_a + (fy - y_a) * (x_b - x_a) / (y_b - y_a))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self._span(y, int(nodes[i] * s), int(nodes[i + 1] * s), color)

    def capsule(self, p, q, radius, color):
        dist = math.hypot(q[0] - p[0], q[1] - p[1])
        steps = max(1, int(dist / max(1.0, radius * 0.55)))
        for i in range(steps + 1):
            t = i / steps
            self.ellipse(p[0] + (q[0] - p[0]) * t,
                         p[1] + (q[1] - p[1]) * t, radius, radius, color)

    def polyline(self, points, radius, color):
        for i in range(len(points) - 1):
            self.capsule(points[i], points[i + 1], radius, color)

    def outlined_polygon(self, points, fill, width=7):
        self.polygon(points, fill)
        ring = points + [points[0]]
        self.polyline(ring, width / 2, INK)

    def rounded_rect(self, x0, y0, x1, y1, radius, color):
        self.rect(x0 + radius, y0, x1 - radius, y1, color)
        self.rect(x0, y0 + radius, x1, y1 - radius, color)
        for cx, cy in ((x0 + radius, y0 + radius), (x1 - radius, y0 + radius),
                       (x0 + radius, y1 - radius), (x1 - radius, y1 - radius)):
            self.ellipse(cx, cy, radius, radius, color)

    def arc(self, cx, cy, rx, ry, start_deg, end_deg, radius, color):
        steps = max(8, int(abs(end_deg - start_deg) / 4))
        prev = None
        for i in range(steps + 1):
            a = math.radians(start_deg + (end_deg - start_deg) * i / steps)
            point = (cx + rx * math.cos(a), cy + ry * math.sin(a))
            if prev is not None:
                self.capsule(prev, point, radius, color)
            prev = point

    def downsample(self):
        """Box-average the supersampled buffer down to W x H bytes."""
        s = self.s
        out = bytearray(W * H * 3)
        src = self.px
        stride = self.w * 3
        area = s * s
        for y in range(H):
            base_src = y * s * stride
            base_out = y * W * 3
            for x in range(W):
                r = g = b = 0
                col = x * s * 3
                for dy in range(s):
                    row = base_src + dy * stride + col
                    for dx in range(s):
                        i = row + dx * 3
                        r += src[i]
                        g += src[i + 1]
                        b += src[i + 2]
                o = base_out + x * 3
                out[o] = r // area
                out[o + 1] = g // area
                out[o + 2] = b // area
        return bytes(out)


def rotated(points, cx, cy, degrees):
    a = math.radians(degrees)
    cos_a, sin_a = math.cos(a), math.sin(a)
    return [(cx + (x - cx) * cos_a - (y - cy) * sin_a,
             cy + (x - cx) * sin_a + (y - cy) * cos_a) for x, y in points]


# A chunky hand-drawn stroke font, just the glyphs this picture needs.
# Each glyph is a list of polylines in a 0.7 x 1.0 box, y pointing down.
GLYPHS = {
    "A": [[(0, 1), (0.35, 0), (0.7, 1)], [(0.15, 0.64), (0.55, 0.64)]],
    "C": [[(0.66, 0.2), (0.42, 0.03), (0.14, 0.14), (0.03, 0.5),
           (0.14, 0.86), (0.42, 0.97), (0.66, 0.8)]],
    "E": [[(0.62, 0), (0, 0), (0, 1), (0.62, 1)], [(0, 0.5), (0.5, 0.5)]],
    "G": [[(0.66, 0.2), (0.42, 0.03), (0.14, 0.14), (0.03, 0.5),
           (0.14, 0.86), (0.42, 0.97), (0.68, 0.84), (0.68, 0.56),
           (0.42, 0.56)]],
    "I": [[(0.35, 0), (0.35, 1)], [(0.08, 0), (0.62, 0)],
          [(0.08, 1), (0.62, 1)]],
    "J": [[(0.62, 0), (0.62, 0.78), (0.46, 0.97), (0.16, 0.95),
           (0.03, 0.74)]],
    "L": [[(0, 0), (0, 1), (0.62, 1)]],
    "N": [[(0, 1), (0, 0), (0.7, 1), (0.7, 0)]],
    "P": [[(0, 1), (0, 0), (0.48, 0), (0.68, 0.17), (0.68, 0.38),
           (0.48, 0.55), (0, 0.55)]],
    "S": [[(0.64, 0.16), (0.4, 0.01), (0.13, 0.12), (0.05, 0.34),
           (0.22, 0.5), (0.54, 0.58), (0.67, 0.74), (0.54, 0.94),
           (0.24, 0.99), (0.05, 0.87)]],
    "T": [[(0, 0), (0.7, 0)], [(0.35, 0), (0.35, 1)]],
    "U": [[(0, 0), (0, 0.74), (0.15, 0.96), (0.55, 0.96), (0.7, 0.74),
           (0.7, 0)]],
    "W": [[(0, 0), (0.16, 1), (0.35, 0.34), (0.54, 1), (0.7, 0)]],
    "1": [[(0.18, 0.22), (0.46, 0), (0.46, 1)], [(0.16, 1), (0.66, 1)]],
}


def text_width(message, size):
    advance = size * 0.92
    return advance * len(message) - size * 0.22


def draw_text(canvas, message, cx, top, size, color, radius=None):
    if radius is None:
        radius = size * 0.085
    advance = size * 0.92
    x = cx - text_width(message, size) / 2
    for ch in message:
        if ch == ".":
            canvas.ellipse(x + size * 0.18, top + size * 0.94,
                           radius * 1.15, radius * 1.15, color)
        elif ch in GLYPHS:
            for line in GLYPHS[ch]:
                points = [(x + gx * size, top + gy * size) for gx, gy in line]
                canvas.polyline(points, radius, color)
        x += advance


def paw_print(canvas, cx, cy, size, color, angle=0):
    """One little print: a pad and four toes, rotated as a group."""
    parts = [(0, 0.22, 0.34, 0.27), (-0.42, -0.18, 0.15, 0.2),
             (-0.15, -0.36, 0.16, 0.22), (0.15, -0.36, 0.16, 0.22),
             (0.42, -0.18, 0.15, 0.2)]
    a = math.radians(angle)
    for dx, dy, rx, ry in parts:
        px = cx + (dx * math.cos(a) - dy * math.sin(a)) * size
        py = cy + (dx * math.sin(a) + dy * math.cos(a)) * size
        canvas.ellipse(px, py, rx * size, ry * size, color)


def draw_room(c):
    c.fill_all(WALL)
    # Soft spotlight behind the suspect.
    c.ellipse(420, 520, 430, 420, GLOW)
    c.ellipse(420, 520, 340, 335, (255, 248, 226))
    # Wall panelling line and a crooked picture: the room felt the crime.
    c.rect(0, 668, W, 682, WALL_SHADE)
    frame = [(58, 250), (212, 228), (228, 372), (74, 396)]
    c.outlined_polygon(frame, (146, 96, 58), 8)
    inner = [(82, 268), (196, 252), (208, 354), (94, 372)]
    c.polygon(inner, (196, 226, 232))
    fish = rotated([(112, 316), (150, 292), (184, 314), (150, 336)], 148, 314, -8)
    c.polygon(fish, TEAL)
    c.polygon(rotated([(112, 316), (92, 298), (94, 334)], 104, 316, -8), TEAL_DARK)
    c.ellipse(166, 308, 5, 5, INK)
    # A clock on the other side, hands frozen at the moment of impact.
    c.ring_ellipse(912, 300, 72, 72, INK, 7, WHITE)
    c.capsule((912, 300), (912, 252), 6, INK)
    c.capsule((912, 300), (950, 322), 6, INK)
    c.ellipse(912, 300, 9, 9, RED)
    # Tabletop with a front edge, so the spill has somewhere to spread.
    c.polygon([(0, 682), (W, 682), (W, 1024), (0, 1024)], TABLE)
    for y in (752, 838, 924):
        c.rect(0, y, W, y + 5, TABLE_LINE)
    c.rect(0, 682, W, 694, TABLE_DARK)
    c.ellipse(430, 936, 330, 52, TABLE_DARK)   # shadow under the cat
    c.ellipse(812, 918, 190, 38, TABLE_DARK)   # shadow under the mug


def draw_spill(c):
    # The coffee lake: overlapping blobs make an irregular puddle edge.
    blobs = [(700, 884, 300, 74), (520, 916, 250, 62), (860, 852, 190, 58),
             (392, 946, 190, 46), (640, 842, 210, 52), (238, 972, 150, 36)]
    for cx, cy, rx, ry in blobs:
        c.ellipse(cx, cy, rx, ry, COFFEE)
    # Glossy streaks so it reads as liquid, not a brown rug.
    c.arc(610, 892, 190, 40, 18, 140, 7, COFFEE_LIGHT)
    c.arc(800, 862, 120, 30, 25, 130, 6, COFFEE_LIGHT)
    c.arc(430, 934, 120, 26, 30, 120, 5, COFFEE_LIGHT)
    # Splash droplets flung across the table.
    for cx, cy, r in ((180, 884, 13), (238, 846, 9), (128, 936, 10),
                      (934, 946, 12), (976, 884, 8), (560, 806, 8),
                      (316, 826, 7), (902, 782, 7)):
        c.ellipse(cx, cy, r, r * 0.72, COFFEE)
    # Paw prints in the spill, marching straight back to the cat.
    paw_print(c, 668, 872, 46, COFFEE_LIGHT, -24)
    paw_print(c, 758, 938, 48, COFFEE_LIGHT, 18)
    paw_print(c, 612, 958, 42, COFFEE_LIGHT, -14)


def draw_mug(c):
    # Tipped on its side, mouth toward the cat, still pouring.
    body = rotated([(742, 736), (908, 736), (892, 884), (758, 884)],
                   825, 810, 14)
    # Handle loop on the far side, half sunk behind the body.
    c.arc(912, 812, 46, 66, -95, 95, 16, INK)
    c.arc(912, 812, 46, 66, -95, 95, 9, TEAL)
    c.outlined_polygon(body, TEAL, 8)
    # Shading band and a cream paw-print emblem on the mug.
    band = rotated([(752, 842), (900, 842), (892, 884), (758, 884)],
                   825, 810, 14)
    c.polygon(band, TEAL_DARK)
    paw_print(c, 826, 796, 52, CREAM, 14)
    # Open mouth: dark coffee inside a cream rim, tilted toward the spill.
    c.ring_ellipse(744, 812, 40, 86, INK, 6, CREAM)
    c.ellipse(744, 812, 29, 74, COFFEE_DARK)
    c.ellipse(738, 776, 15, 34, COFFEE_LIGHT)
    # The last stream escaping onto the table.
    c.polyline([(724, 866), (690, 896), (648, 912)], 13, COFFEE)
    c.polyline([(724, 866), (690, 896), (648, 912)], 6, COFFEE_LIGHT)
    # Wisps of steam: it was fresh, and he knows it.
    for base_x in (772, 842):
        wave = [(base_x + 13 * math.sin(step * 1.15), 702 - step * 15)
                for step in range(8)]
        c.polyline(wave, 5, (214, 198, 170))


def draw_cat(c):
    # Tail curling round the left side, tip flicking up behind him.
    tail = [(232, 850), (150, 892), (94, 848), (84, 762), (118, 690),
            (168, 652)]
    c.polyline(tail, 32, INK)
    c.polyline(tail, 23, CAT)
    c.capsule((88, 800), (90, 762), 22, CAT_DARK)
    c.capsule((104, 716), (128, 686), 22, CAT_DARK)
    # Sitting body: a plump pear with a cream chest.
    c.ring_ellipse(408, 742, 238, 226, INK, 8, CAT)
    c.ellipse(408, 792, 128, 150, CREAM)
    for x, y, r in ((238, 700, 15), (226, 782, 15), (584, 716, 15),
                    (592, 798, 15)):
        c.capsule((x, y), (x + (26 if x < 408 else -26), y + 10), r, CAT_DARK)
    # Left paw planted squarely in the puddle.
    c.capsule((300, 842), (282, 922), 44, INK)
    c.capsule((300, 842), (282, 922), 35, CAT)
    c.ring_ellipse(280, 934, 62, 40, INK, 7, CAT_LIGHT)
    c.ellipse(280, 948, 56, 26, COFFEE)
    for dx in (-32, 0, 32):
        c.capsule((280 + dx, 912), (280 + dx, 934), 4, INK)
    # Right hind foot splayed on the table, toes in the spill.
    c.ring_ellipse(578, 946, 74, 38, INK, 7, CAT_LIGHT)
    c.ellipse(578, 962, 66, 24, COFFEE)
    for dx in (-38, 0, 38):
        c.capsule((578 + dx, 922), (578 + dx, 946), 4, INK)
    # Ears flattened sideways in pure guilt, before the head covers bases.
    left_ear = [(238, 356), (108, 300), (176, 452)]
    right_ear = [(582, 356), (712, 300), (644, 452)]
    c.outlined_polygon(left_ear, CAT, 8)
    c.outlined_polygon(right_ear, CAT, 8)
    c.polygon([(222, 362), (148, 328), (188, 424)], PINK)
    c.polygon([(598, 362), (672, 328), (632, 424)], PINK)
    # The big round head: the face is the joke, so it gets the frame.
    c.ring_ellipse(410, 472, 232, 208, INK, 8, CAT)
    # Forehead stripes.
    for dx, tilt in ((-72, -14), (0, 0), (72, 14)):
        c.capsule((410 + dx, 282), (410 + dx + tilt, 348), 13, CAT_DARK)
    for dx in (-196, 196):
        c.capsule((410 + dx, 470), (410 + dx * 0.82, 492), 11, CAT_DARK)
        c.capsule((410 + dx, 534), (410 + dx * 0.84, 548), 11, CAT_DARK)
    # Cream muzzle.
    c.ellipse(410, 566, 132, 86, CREAM)
    # Huge eyes locked on the viewer: caught, and he knows you know.
    for cx in (322, 498):
        c.ring_ellipse(cx, 452, 64, 80, INK, 7, WHITE)
        c.ellipse(cx + 6, 466, 27, 38, (74, 122, 52))
        c.ellipse(cx + 6, 466, 15, 27, INK)
        c.ellipse(cx - 4, 446, 10, 13, WHITE)
        c.ellipse(cx + 16, 486, 5, 6, WHITE)
    # Worried brows, raised in the middle.
    c.polyline([(258, 356), (322, 330), (382, 352)], 10, INK)
    c.polyline([(438, 352), (498, 330), (562, 356)], 10, INK)
    # Sweat drops flying off: the panic is physical.
    for cx, cy, r in ((168, 420, 17), (656, 408, 19), (700, 486, 14),
                      (128, 512, 13)):
        c.polygon([(cx, cy - r * 1.7), (cx - r, cy + r * 0.5),
                   (cx + r, cy + r * 0.5)], (120, 190, 226))
        c.ellipse(cx, cy + r * 0.45, r, r * 0.85, (120, 190, 226))
    # Nose and a small open mouth, mid-lick.
    c.outlined_polygon([(382, 528), (438, 528), (410, 560)], PINK_DARK, 5)
    c.ring_ellipse(452, 592, 34, 26, INK, 5, (122, 44, 48))
    # Whiskers drooping with shame.
    for side in (-1, 1):
        for dy, droop in ((-16, 6), (8, 22), (32, 40)):
            start = (410 + side * 92, 556 + dy)
            end = (410 + side * 252, 548 + dy + droop)
            mid = (410 + side * 176, 546 + dy + droop // 3)
            c.polyline([start, mid, end], 4, INK)
    # Raised right paw, coated in coffee, held up for cleaning.
    c.capsule((566, 700), (626, 580), 46, INK)
    c.capsule((566, 700), (626, 580), 37, CAT)
    c.ring_ellipse(636, 544, 56, 64, INK, 7, CAT_LIGHT)
    c.ellipse(636, 578, 48, 34, COFFEE)          # coffee-soaked lower paw
    for dx, dy in ((-32, -32), (0, -44), (32, -32)):
        c.ellipse(636 + dx, 544 + dy, 13, 16, PINK)
    c.ellipse(636, 534, 21, 16, PINK)
    # Drips falling from the paw back into the lake.
    for cx, cy, r in ((618, 648, 10), (660, 690, 12), (640, 742, 9)):
        c.polygon([(cx, cy - r * 1.8), (cx - r, cy + r * 0.4),
                   (cx + r, cy + r * 0.4)], COFFEE)
        c.ellipse(cx, cy + r * 0.4, r, r * 0.85, COFFEE)
    # The tongue, curving out to the paw: frozen in the act.
    tongue = [(466, 594), (522, 606), (572, 590), (600, 564)]
    c.polyline(tongue, 20, INK)
    c.polyline(tongue, 14, PINK)
    c.polyline([(484, 590), (530, 598), (574, 584)], 4, PINK_DARK)
    c.ellipse(602, 562, 16, 14, PINK)
    # Coffee moustache on the muzzle: more evidence.
    c.arc(410, 560, 84, 52, 25, 155, 9, COFFEE)


def draw_bubble(c):
    # Speech bubble across the top, tail pointing at the culprit.
    c.polygon([(452, 196), (512, 196), (452, 292)], WHITE)
    c.polyline([(452, 196), (452, 292)], 5, INK)
    c.polyline([(512, 196), (452, 292)], 5, INK)
    c.rounded_rect(96, 36, 928, 216, 52, INK)
    c.rounded_rect(104, 44, 920, 208, 46, WHITE)
    draw_text(c, "I WAS JUST", 512, 58, 56, INK)
    draw_text(c, "CLEANING UP.", 512, 132, 56, RED)


def draw_evidence_tag(c):
    # One yellow crime-scene marker, for the record.
    c.outlined_polygon([(872, 918), (962, 918), (944, 986), (890, 986)],
                       YELLOW, 6)
    draw_text(c, "1", 917, 928, 46, INK, radius=5)


def render():
    canvas = Canvas(W, H, SS)
    draw_room(canvas)
    draw_spill(canvas)
    draw_mug(canvas)
    draw_cat(canvas)
    draw_bubble(canvas)
    draw_evidence_tag(canvas)
    return canvas.downsample()


def encode_png(rgb):
    rows = []
    stride = W * 3
    for y in range(H):
        rows.append(b"\x00" + rgb[y * stride:(y + 1) * stride])

    def chunk(tag, data):
        body = tag + data
        return (struct.pack(">I", len(data)) + body +
                struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF))

    header = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) +
            chunk(b"IDAT", zlib.compress(b"".join(rows), 9)) +
            chunk(b"IEND", b""))


# Pinned output: the render is deterministic, so any drift is a bug.
EXPECTED_BYTES = 56197
EXPECTED_SHA256 = (
    "e5583cc3c8dfe69b1da947335ae1c6831282f7358c28087ba5b5885aba6f5078"
)


def main():
    png = encode_png(render())
    digest = hashlib.sha256(png).hexdigest()
    if len(png) != EXPECTED_BYTES or digest != EXPECTED_SHA256:
        raise SystemExit(
            f"output drifted: {len(png)} bytes, sha256 {digest}; "
            f"expected {EXPECTED_BYTES} bytes, sha256 {EXPECTED_SHA256}")
    out_dir = "/output" if os.path.isdir("/output") else "."
    path = os.path.join(out_dir, "entry.png")
    with open(path, "wb") as handle:
        handle.write(png)
    print(f"wrote {path}: {len(png)} bytes")


if __name__ == "__main__":
    main()
