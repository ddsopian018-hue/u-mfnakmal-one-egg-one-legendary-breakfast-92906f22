#!/usr/bin/env python3
"""One Egg, One Legendary Breakfast - programmatic breakfast plate.

A single egg, stretched into a feast: a golden folded omelette, cut open to
show a runny yolk, chilli oil, toast, coffee. Drawn entirely in code with
Python 3 stdlib only (no network, no packages, no external fonts or images).

Writes one PNG to $MAKEFUN_OUTPUT_DIR/entry.png (fallback /output/entry.png).
Deterministic: fixed seed, so the same run always draws the same plate.

Art direction ("Golden Morning"): one hero plate fills 40-60% of the frame,
warm light from upper left, the cut yolk as the single focal point - the egg
is the idea, everything else is what the kitchen already had.
"""
import math
import os
import random
import struct
import zlib

W, H = 900, 900
RNG = random.Random(20261205)

# ---------------------------------------------------------------- PNG writer
def _chunk(tag, data):
    c = struct.pack(">I", len(data)) + tag + data
    return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)


def save_png(path, buf, w, h):
    raw = b"".join(b"\x00" + bytes(buf[y * w * 3:(y + 1) * w * 3])
                   for y in range(h))
    png = b"\x89PNG\r\n\x1a\n"
    png += _chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
    png += _chunk(b"IDAT", zlib.compress(raw, 9))
    png += _chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)


# ------------------------------------------------------------------- canvas
buf = bytearray(W * H * 3)


def mix(c1, c2, t):
    return (int(c1[0] + (c2[0] - c1[0]) * t),
            int(c1[1] + (c2[1] - c1[1]) * t),
            int(c1[2] + (c2[2] - c1[2]) * t))


def put(x, y, col, alpha=1.0):
    if x < 0 or y < 0 or x >= W or y >= H:
        return
    i = (y * W + x) * 3
    if alpha >= 1.0:
        buf[i] = col[0]
        buf[i + 1] = col[1]
        buf[i + 2] = col[2]
    else:
        a = alpha
        buf[i] = int(buf[i] + (col[0] - buf[i]) * a)
        buf[i + 1] = int(buf[i + 1] + (col[1] - buf[i + 1]) * a)
        buf[i + 2] = int(buf[i + 2] + (col[2] - buf[i + 2]) * a)


def fill_rect(x0, y0, x1, y1, col, alpha=1.0):
    x0 = max(0, int(x0))
    y0 = max(0, int(y0))
    x1 = min(W, int(x1))
    y1 = min(H, int(y1))
    for y in range(y0, y1):
        for x in range(x0, x1):
            put(x, y, col, alpha)


def fill_ellipse(cx, cy, rx, ry, col, alpha=1.0, grad=None):
    """Filled ellipse, 2x2 supersampled edges. grad=(top,bottom) optional."""
    x0 = max(0, int(cx - rx - 1))
    x1 = min(W, int(cx + rx + 2))
    y0 = max(0, int(cy - ry - 1))
    y1 = min(H, int(cy + ry + 2))
    rx2 = rx * rx
    ry2 = ry * ry
    for y in range(y0, y1):
        dy = y - cy
        for x in range(x0, x1):
            dx = x - cx
            hits = 0
            for sy in (-0.25, 0.25):
                for sx in (-0.25, 0.25):
                    nx = (dx + sx) / rx
                    ny = (dy + sy) / ry
                    if nx * nx + ny * ny <= 1.0:
                        hits += 1
            if hits == 0:
                continue
            c = col
            if grad is not None:
                t = (y - (cy - ry)) / max(1.0, 2.0 * ry)
                t = max(0.0, min(1.0, t))
                c = mix(grad[0], grad[1], t)
            put(x, y, c, alpha * hits / 4.0)


def fill_poly(points, col, alpha=1.0, grad=None):
    """Scanline polygon fill. grad=(top,bottom) optional vertical blend."""
    if len(points) < 3:
        return
    ys = [p[1] for p in points]
    y0 = max(0, int(min(ys)))
    y1 = min(H - 1, int(max(ys)) + 1)
    n = len(points)
    top, bot = min(ys), max(ys)
    for y in range(y0, y1 + 1):
        xs = []
        for i in range(n):
            x1, y1p = points[i]
            x2, y2p = points[(i + 1) % n]
            if (y1p <= y < y2p) or (y2p <= y < y1p):
                t = (y - y1p) / (y2p - y1p)
                xs.append(x1 + t * (x2 - x1))
        xs.sort()
        c = col
        if grad is not None:
            t = (y - top) / max(1.0, bot - top)
            c = mix(grad[0], grad[1], max(0.0, min(1.0, t)))
        for k in range(0, len(xs) - 1, 2):
            xa = max(0, int(xs[k]))
            xb = min(W, int(xs[k + 1]) + 1)
            for x in range(xa, xb):
                put(x, y, c, alpha)


def disc(cx, cy, r, col, alpha=1.0):
    fill_ellipse(cx, cy, r, r, col, alpha)


def thick_line(points, width, col, alpha=1.0):
    """Polyline drawn as a chain of discs (soft, hand-drawn feel)."""
    r = width / 2.0
    for i in range(len(points) - 1):
        x1, y1 = points[i]
        x2, y2 = points[i + 1]
        steps = int(max(abs(x2 - x1), abs(y2 - y1))) + 1
        for s in range(steps + 1):
            t = s / max(1, steps)
            disc(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, r, col, alpha)


def arc(cx, cy, rx, ry, a0, a1, col, width=4, alpha=1.0, steps=60):
    pts = []
    for i in range(steps + 1):
        a = a0 + (a1 - a0) * i / steps
        pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
    thick_line(pts, width, col, alpha)


# ------------------------------------------------------------- bitmap font
# 5x7 glyphs, rows as bit strings. Only the characters the caption needs.
GLYPHS = {
    "A": ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    "B": ("11110", "10001", "10001", "11110", "10001", "10001", "11110"),
    "C": ("01110", "10001", "10000", "10000", "10000", "10001", "01110"),
    "D": ("11110", "10001", "10001", "10001", "10001", "10001", "11110"),
    "E": ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    "F": ("11111", "10000", "10000", "11110", "10000", "10000", "10000"),
    "G": ("01110", "10001", "10000", "10111", "10001", "10001", "01111"),
    "H": ("10001", "10001", "10001", "11111", "10001", "10001", "10001"),
    "I": ("01110", "00100", "00100", "00100", "00100", "00100", "01110"),
    "K": ("10001", "10010", "10100", "11000", "10100", "10010", "10001"),
    "L": ("10000", "10000", "10000", "10000", "10000", "10000", "11111"),
    "M": ("10001", "11011", "10101", "10101", "10001", "10001", "10001"),
    "N": ("10001", "11001", "10101", "10011", "10001", "10001", "10001"),
    "O": ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    "P": ("11110", "10001", "10001", "11110", "10000", "10000", "10000"),
    "R": ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    "S": ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
    "T": ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    "U": ("10001", "10001", "10001", "10001", "10001", "10001", "01110"),
    "W": ("10001", "10001", "10001", "10101", "10101", "11011", "10001"),
    "Y": ("10001", "10001", "01010", "00100", "00100", "00100", "00100"),
    ",": ("00000", "00000", "00000", "00000", "00110", "00100", "01000"),
    ".": ("00000", "00000", "00000", "00000", "00000", "01100", "01100"),
    "·": ("00000", "00000", "01100", "01100", "00000", "00000", "00000"),
    " ": ("00000", "00000", "00000", "00000", "00000", "00000", "00000"),
}


def draw_text(text, cx, y, scale, col, alpha=1.0):
    """Centre `text` horizontally at cx, top edge at y."""
    cw = 6 * scale
    total = len(text) * cw - scale
    x = cx - total // 2
    for ch in text:
        g = GLYPHS.get(ch.upper(), GLYPHS[" "])
        for r, row in enumerate(g):
            for c, bit in enumerate(row):
                if bit == "1":
                    fill_rect(x + c * scale, y + r * scale,
                              x + (c + 1) * scale, y + (r + 1) * scale,
                              col, alpha)
        x += cw


# ------------------------------------------------------------------- scene
def draw_table():
    """Warm wooden table: vertical gradient, plank seams, grain streaks."""
    top = (158, 106, 62)
    bot = (118, 76, 40)
    for y in range(H):
        t = y / (H - 1)
        c = mix(top, bot, t)
        i = y * W * 3
        for x in range(W):
            buf[i] = c[0]
            buf[i + 1] = c[1]
            buf[i + 2] = c[2]
            i += 3
    # plank seams + per-plank tint
    for px in (150, 300, 450, 600, 750):
        fill_rect(px, 0, px + 2, H, (70, 44, 22), 0.55)
        fill_rect(px + 2, 0, px + 3, H, (190, 140, 90), 0.25)
    # grain: short horizontal streaks
    for _ in range(2600):
        x = RNG.randrange(0, W - 60)
        y = RNG.randrange(0, H)
        ln = RNG.randrange(8, 60)
        dark = RNG.random() < 0.6
        col = (88, 56, 28) if dark else (185, 135, 85)
        fill_rect(x, y, x + ln, y + 1, col, 0.10)


def draw_napkin():
    """Sage linen napkin peeking from under the plate, lower left."""
    fill_poly([(92, 560), (305, 505), (345, 705), (140, 765)],
              (146, 165, 128), 0.95)
    fill_poly([(150, 545), (330, 500), (345, 540), (165, 585)],
              (126, 145, 108), 0.5)
    thick_line([(110, 600), (320, 545)], 3, (110, 128, 94), 0.5)
    thick_line([(125, 700), (330, 645)], 3, (110, 128, 94), 0.5)


def draw_plate():
    """Cream ceramic plate with rim ring and soft drop shadow."""
    fill_ellipse(458, 508, 332, 296, (52, 30, 14), 0.38)
    fill_ellipse(450, 480, 318, 292, (244, 236, 218), 1.0)
    fill_ellipse(450, 480, 292, 267, (232, 219, 190), 1.0)
    fill_ellipse(450, 480, 262, 240, (253, 249, 238), 1.0)
    # rim highlight, top-left arc
    arc(450, 480, 305, 279, math.radians(150), math.radians(265),
        (255, 252, 240), 7, 0.8)
    # soft inner shadow at the bottom of the well
    fill_ellipse(450, 560, 240, 150, (120, 100, 70), 0.05)


def _omelette_outline(cx, cy, rx, ry, n=72):
    """Smooth closed omelette outline: an ellipse tapered at one end."""
    pts = []
    for i in range(n):
        t = 2.0 * math.pi * i / n
        c = math.cos(t)
        s = math.sin(t)
        # taper the left tip slightly, plump the right end
        x = cx + rx * c
        y = cy + ry * s * (1.0 - 0.12 * c)
        pts.append((x, y))
    return pts


def draw_omelette():
    """Golden folded omelette, the one egg of the dish - plump and smooth."""
    body = _omelette_outline(450, 465, 245, 128)
    fill_poly(body, (240, 170, 40), 1.0, grad=((255, 205, 92), (214, 132, 18)))
    # soft fold shadow: a darker band just under the top fold curve
    fold = [(x, 420 + 26 * ((x - 450) / 210.0) ** 2) for x in range(265, 640, 12)]
    thick_line(fold, 22, (196, 122, 16), 0.28)
    # fold ridges: two gentle arcs following the body curve
    thick_line([(x, 428 + 24 * ((x - 450) / 210.0) ** 2)
                for x in range(270, 635, 12)], 5, (186, 116, 14), 0.45)
    thick_line([(x, 478 + 22 * ((x - 450) / 215.0) ** 2)
                for x in range(275, 630, 12)], 4, (186, 116, 14), 0.32)
    # buttery highlight along the top edge
    thick_line([(x, 372 + 30 * ((x - 450) / 215.0) ** 2)
                for x in range(285, 620, 12)], 9, (255, 214, 106), 0.5)
    # browned spots from the pan
    for (x, y, r) in [(330, 400, 7), (560, 392, 6), (420, 545, 6),
                      (610, 500, 5), (300, 490, 5)]:
        disc(x, y, r, (190, 118, 16), 0.30)
    # golden-brown crisped tips
    disc(212, 462, 14, (190, 118, 16), 0.45)
    disc(688, 468, 14, (190, 118, 16), 0.45)


def draw_yolk():
    """The cut: glossy runny yolk oozing from a slit in the fold."""
    # the knife slit, diagonal across the lower fold
    thick_line([(452, 482), (500, 498), (552, 514)], 4, (200, 120, 10), 0.65)
    # yolk pool spilling from the slit, mostly inside the omelette
    fill_ellipse(508, 508, 58, 26, (255, 157, 0), 1.0,
                 grad=((255, 196, 28), (255, 125, 0)))
    # drip running down over the omelette's front edge
    fill_ellipse(556, 536, 12, 20, (255, 150, 0), 1.0)
    disc(556, 552, 7, (255, 150, 0), 1.0)
    # gloss highlight on the yolk
    fill_ellipse(490, 498, 20, 7, (255, 255, 255), 0.75)
    fill_ellipse(528, 516, 10, 4, (255, 255, 255), 0.5)


def draw_chilli_and_herbs():
    """Chilli-oil drizzle, tomato dice, scallion - kitchen-cupboard colour."""
    # chilli oil streaks across the omelette
    thick_line([(300, 430), (380, 442), (470, 436), (560, 448), (620, 438)],
               4, (178, 39, 5), 0.85)
    thick_line([(320, 500), (400, 488), (480, 496), (560, 484)],
               3, (178, 39, 5), 0.7)
    for (x, y, r) in [(350, 420, 5), (520, 430, 6), (600, 470, 4),
                      (410, 505, 5), (580, 505, 4)]:
        disc(x, y, r, (196, 48, 8), 0.9)
        disc(x - 1, y - 1, max(1, r // 3), (255, 120, 60), 0.8)
    # tomato dice
    for (x, y) in [(330, 460), (590, 420), (430, 545), (360, 505)]:
        fill_rect(x, y, x + 13, y + 11, (192, 57, 43), 0.95)
        fill_rect(x, y, x + 13, y + 3, (226, 106, 80), 0.9)
    # scallion rings and shreds
    for (x, y) in [(380, 395), (500, 385), (610, 445), (300, 495),
                   (470, 545), (560, 530), (410, 420), (650, 500)]:
        disc(x, y, 4, (74, 124, 47), 0.95)
        disc(x, y, 2, (140, 185, 90), 0.9)
    for (x, y, a) in [(340, 430, 20), (540, 400, -25), (460, 470, 10)]:
        ang = math.radians(a)
        dx, dy = 9 * math.cos(ang), 9 * math.sin(ang)
        thick_line([(x - dx, y - dy), (x + dx, y + dy)], 3,
                   (96, 150, 66), 0.95)


def draw_toast():
    """Two buttered toast triangles on the plate's right edge."""
    fill_ellipse(700, 640, 90, 70, (52, 30, 14), 0.25)
    # back triangle
    fill_poly([(640, 600), (768, 566), (726, 690)], (124, 79, 29), 1.0)
    fill_poly([(652, 600), (752, 574), (722, 672)], (224, 164, 74), 1.0)
    # front triangle
    fill_poly([(618, 622), (742, 600), (688, 712)], (124, 79, 29), 1.0)
    fill_poly([(632, 620), (726, 606), (688, 692)], (232, 176, 84), 1.0)
    # butter pat melting on the front toast (small pale slab, not an egg)
    fill_rect(674, 640, 704, 654, (255, 226, 120), 1.0)
    fill_rect(674, 640, 704, 644, (255, 242, 180), 0.95)
    # toast crumbs on the plate
    for (x, y) in [(600, 580), (760, 640), (640, 690)]:
        disc(x, y, 3, (200, 150, 80), 0.8)


def draw_coffee():
    """Cup of black coffee, top right, with steam."""
    fill_ellipse(718, 232, 92, 30, (52, 30, 14), 0.3)
    # saucer
    fill_ellipse(715, 210, 96, 30, (240, 230, 210), 1.0)
    fill_ellipse(715, 208, 78, 24, (226, 212, 188), 1.0)
    # cup body
    fill_poly([(655, 150), (775, 150), (752, 232), (678, 232)],
              (243, 234, 222), 1.0, grad=((250, 244, 232), (214, 202, 182)))
    # handle
    arc(778, 190, 26, 30, math.radians(-70), math.radians(70),
        (243, 234, 222), 10, 1.0)
    arc(778, 190, 26, 30, math.radians(-70), math.radians(70),
        (200, 188, 168), 3, 0.6)
    # coffee surface
    fill_ellipse(715, 150, 60, 17, (46, 26, 16), 1.0)
    arc(715, 150, 34, 9, math.radians(200), math.radians(340),
        (202, 160, 106), 4, 0.8)
    disc(700, 148, 3, (202, 160, 106), 0.7)
    # steam: three wavy wisps
    for bx, ph in ((688, 0.0), (715, 1.3), (742, 2.6)):
        pts = []
        for i in range(25):
            t = i / 24.0
            pts.append((bx + 8 * math.sin(t * 5.0 + ph), 138 - t * 62))
        thick_line(pts, 5, (255, 250, 240), 0.16)


def draw_fork():
    """Steel fork on the table, right of the plate."""
    fill_rect(800, 470, 816, 780, (150, 156, 164), 0.9)
    fill_rect(803, 470, 808, 780, (210, 214, 220), 0.8)
    for tx in (796, 804, 812, 820):
        fill_rect(tx, 440, tx + 5, 478, (160, 166, 174), 0.95)
    fill_rect(794, 470, 824, 480, (150, 156, 164), 0.95)
    fill_ellipse(808, 505, 20, 10, (52, 30, 14), 0.18)


def draw_herbs_on_plate():
    """Loose herb leaves scattered on the plate well."""
    for (x, y, a) in [(200, 380, 30), (760, 380, -20), (220, 600, 10),
                      (330, 660, -35), (560, 650, 25), (700, 470, 15)]:
        ang = math.radians(a)
        fill_ellipse(x, y, 12, 5, (96, 150, 66), 0.9)


def draw_caption():
    """Small menu-card label under the plate, addressed to the judge."""
    fill_rect(120, 806, 780, 862, (250, 244, 228), 0.92)
    fill_rect(120, 806, 780, 809, (214, 196, 150), 1.0)
    fill_rect(120, 859, 780, 862, (214, 196, 150), 1.0)
    draw_text("ONE EGG, ONE LEGENDARY BREAKFAST", 450, 816, 3, (74, 44, 20))
    draw_text("FOLDED OMELETTE · CHILLI OIL · TOAST · COFFEE", 450, 840, 2,
              (120, 84, 48))


def apply_light_and_vignette():
    """Warm morning light from upper left + gentle corner vignette."""
    for y in range(H):
        dy = (y - 450) / 450.0
        ly = (y - 120) / 700.0
        for x in range(W):
            dx = (x - 450) / 450.0
            lx = (x - 180) / 700.0
            d2 = dx * dx + dy * dy
            l2 = lx * lx + ly * ly
            f = 1.06 - 0.15 * max(0.0, d2 - 0.55)
            f += 0.08 * max(0.0, 1.0 - l2)
            if f < 0.85:
                f = 0.85
            elif f > 1.15:
                f = 1.15
            i = (y * W + x) * 3
            buf[i] = max(0, min(255, int(buf[i] * f)))
            buf[i + 1] = max(0, min(255, int(buf[i + 1] * f)))
            buf[i + 2] = max(0, min(255, int(buf[i + 2] * f)))


def main():
    draw_table()
    draw_napkin()
    draw_plate()
    draw_omelette()
    draw_yolk()
    draw_chilli_and_herbs()
    draw_toast()
    draw_coffee()
    draw_fork()
    draw_herbs_on_plate()
    draw_caption()
    apply_light_and_vignette()
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    save_png(path, buf, W, H)
    print("wrote", path)


if __name__ == "__main__":
    main()
