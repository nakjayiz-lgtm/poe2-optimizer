# -*- coding: utf-8 -*-
"""
make_icon.py -- procedural app icon for the PoE2 Optimizer (Pillow only).

Generates an ORIGINAL emblem (no game logo or copyrighted art is copied):
  * rounded-square (app-icon / avatar style) charcoal medallion with a soft vignette
  * ornate bronze / gold ring with a bevel, a diagonal specular sweep and studs
  * inner crimson glow disc with a warm ember behind the flame
  * a bold gold roman "II" with serifs and a 3D pillow bevel (lit from top-left),
    a flame ornament above it and a rune-like diamond + ticks below it
  * transparent corners: the icon reads well on both light and dark desktops,
    taskbars and browser tabs

Outputs (next to this script):
  icon.png   512x512 RGBA (rounded square, transparent corners)
  icon.ico   multi-size: 16, 24, 32, 48, 64, 128, 256
             (<=48: 32-bit BMP frames for old shells, >=64: PNG-compressed)
  icon_256.png  256x256 RGBA (for stores / README)

Usage:
  python tools/poe2_optimizer/assets/make_icon.py

Everything is drawn at 4x supersampling (2048 px) and downsampled with LANCZOS;
small sizes additionally get a light unsharp pass so the "II" and the ring stay
crisp at 16 px. Deterministic: same input -> same bytes.
"""
from __future__ import annotations

import functools
import io
import math
import struct
import time
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps

# --------------------------------------------------------------------------- #
#  Canvas / paths
# --------------------------------------------------------------------------- #
BASE = 512            # final icon size
SS = 4                # supersampling factor
S = BASE * SS         # working canvas (2048 x 2048)
HERE = Path(__file__).resolve().parent
ICO_SIZES = [16, 24, 32, 48, 64, 128, 256]
EMBLEM_SCALE = 0.92   # medallion occupies 92 % of the tile (breathing room)
CORNER_R = 104        # rounded-square corner radius in 512-space

# --------------------------------------------------------------------------- #
#  Palette
# --------------------------------------------------------------------------- #
BG_LIT = (34, 30, 23)
BG_BASE = (18, 16, 13)        # #12100d
BG_DEEP = (7, 6, 5)

GOLD_HI = (252, 233, 170)
GOLD_LT = (236, 203, 118)
GOLD = (200, 162, 74)         # #c8a24a
GOLD_DK = (120, 94, 44)
BRONZE_DARK = (74, 59, 34)    # #4a3b22
EDGE_DARK = (20, 14, 8)

RED_HOT = (205, 78, 42)
RED_MID = (132, 36, 23)
RED_LOW = (74, 20, 14)
RED_DEEP = (36, 14, 11)
RED_EDGE = (17, 10, 9)

# geometry (512-space, centre 256,256)
CX = CY = 256
R_DISC = 190          # crimson disc
R_RING_OUT = 218      # main bronze ring
R_RING_IN = 186
R_ACCENT = (181, 177)  # thin inner accent ring (r_out, r_in)
R_OUTER = (229, 224)  # thin outer ring
STUD_R = 202          # radius of the studs sitting on the main ring

# glyph layout
FLAME_TIP, FLAME_BASE, FLAME_HW = 92.0, 158.0, 25.0
BAR_W, BAR_H = 42.0, 198.0
TOP = 166.0
BOT = TOP + BAR_H                       # 364
BAR_DX = 41.0
SERIF_W, SERIF_H = 70.0, 20.0
ORN_Y = 405.0


# --------------------------------------------------------------------------- #
#  Gradient helpers (Pillow only, cached)
# --------------------------------------------------------------------------- #
def colorize(gray: Image.Image, stops) -> Image.Image:
    """Map an L-mode image through a multi-stop RGB colour ramp."""
    stops = sorted(stops, key=lambda s: s[0])
    chans = []
    for ch in range(3):
        lut = []
        for i in range(256):
            t = i / 255.0
            if t <= stops[0][0]:
                lut.append(int(round(stops[0][1][ch])))
                continue
            if t >= stops[-1][0]:
                lut.append(int(round(stops[-1][1][ch])))
                continue
            for (p0, c0), (p1, c1) in zip(stops, stops[1:]):
                if p0 <= t <= p1:
                    f = (t - p0) / (p1 - p0) if p1 > p0 else 0.0
                    lut.append(int(round(c0[ch] + (c1[ch] - c0[ch]) * f)))
                    break
        chans.append(lut)
    return Image.merge("RGB", [gray.point(l) for l in chans])


def radial(size: int) -> Image.Image:
    """256->size radial gradient: 0 at centre, 255 at the rim."""
    return Image.radial_gradient("L").resize((size, size), Image.LANCZOS)


@functools.lru_cache(maxsize=None)
def vgrad() -> Image.Image:
    """Full-canvas vertical gradient: 0 (dark) top -> 255 bottom."""
    g = Image.linear_gradient("L")
    if g.getpixel((0, 0)) > 127:
        g = ImageOps.flip(g)
    return g.resize((S, S), Image.BICUBIC)


@functools.lru_cache(maxsize=None)
def hgrad() -> Image.Image:
    """Full-canvas horizontal gradient: 0 left -> 255 right."""
    g = vgrad().transpose(Image.ROTATE_90)
    if g.getpixel((0, 0)) > 127:
        g = ImageOps.mirror(g)
    return g


@functools.lru_cache(maxsize=None)
def dgrad() -> Image.Image:
    """Full-canvas diagonal gradient: 0 top-left -> 255 bottom-right."""
    return ImageChops.add(vgrad(), hgrad(), scale=2.0)


def stretch(lo: float, hi: float):
    """LUT that re-maps [lo, hi] (0..255) onto the full 0..255 range."""
    return [max(0, min(255, int(round((i - lo) * 255.0 / (hi - lo))))) for i in range(256)]


def band(lo: float, hi: float, soft: float = 0.12):
    """LUT: a diagonal band [lo, hi] (0..1) -> 255, with soft shoulders -> 0."""
    lut = []
    for i in range(256):
        t = i / 255.0
        if lo <= t <= hi:
            lut.append(255)
        elif t < lo:
            lut.append(int(255 * max(0.0, 1.0 - (lo - t) / soft)))
        else:
            lut.append(int(255 * max(0.0, 1.0 - (t - hi) / soft)))
    return lut


# lo/hi chosen so the diagonal gradient spans exactly the ring's extent
RING_LO, RING_HI = 50.0, 205.0


def ring_grad(stops) -> Image.Image:
    return colorize(dgrad().point(stretch(RING_LO, RING_HI)), stops)


# --------------------------------------------------------------------------- #
#  Mask helpers
# --------------------------------------------------------------------------- #
def ellipse_mask(cx, cy, r) -> Image.Image:
    m = Image.new("L", (S, S), 0)
    ImageDraw.Draw(m).ellipse([P(cx - r), P(cy - r), P(cx + r), P(cy + r)], fill=255)
    return m


def annulus_mask(cx, cy, r_out, r_in) -> Image.Image:
    m = Image.new("L", (S, S), 0)
    d = ImageDraw.Draw(m)
    d.ellipse([P(cx - r_out), P(cy - r_out), P(cx + r_out), P(cy + r_out)], fill=255)
    d.ellipse([P(cx - r_in), P(cy - r_in), P(cx + r_in), P(cy + r_in)], fill=0)
    return m


def rounded_mask(radius: float, inset: float = 0.0) -> Image.Image:
    """Rounded-square mask covering the whole 512 tile (antialiased via supersampling)."""
    m = Image.new("L", (S, S), 0)
    ImageDraw.Draw(m).rounded_rectangle(
        [P(inset), P(inset), P(BASE - inset), P(BASE - inset)], radius=P(radius), fill=255)
    return m


def place(local_rgb: Image.Image, center, r) -> Image.Image:
    """Place a (2r x 2r) local layer at center on a full canvas."""
    full = Image.new("RGB", (S, S), (0, 0, 0))
    full.paste(local_rgb, (P(center[0] - r), P(center[1] - r)))
    return full


def paste(canvas: Image.Image, src, mask: Image.Image, alpha: float = 1.0) -> None:
    """Alpha-composite a colour (tuple) or RGB image through an L mask."""
    if alpha < 1.0:
        mask = mask.point(lambda v, a=alpha: int(v * a))
    if isinstance(src, Image.Image):
        layer = src.convert("RGBA")
        layer.putalpha(mask)
    else:
        layer = Image.new("RGBA", (S, S), tuple(src) + (255,))
        layer.putalpha(mask)
    canvas.alpha_composite(layer)


def P(v: float) -> int:
    """Scale a coordinate from the 512-space into the supersampled canvas."""
    return int(round(v * SS))


# --------------------------------------------------------------------------- #
#  Ornament shapes
# --------------------------------------------------------------------------- #
def flame_points(cx, y_tip, y_base, half_w, power, samples=96):
    """Teardrop / flame silhouette: pointed at both ends, belly biased low."""
    ws = [((i / samples) ** power) * ((1.0 - i / samples) ** 0.5) for i in range(samples + 1)]
    peak = max(ws)
    right = [
        (cx + half_w * w / peak, y_tip + (y_base - y_tip) * i / samples)
        for i, w in enumerate(ws)
    ]
    left = [(2 * cx - x, y) for x, y in reversed(right)]
    return right + left


def diamond(cx, cy, r):
    return [(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)]


def glyph_shapes():
    """All gold elements: flame (hollow), the roman II with serifs, rune ornament."""
    shapes = []
    shapes.append(("poly", flame_points(CX, FLAME_TIP, FLAME_BASE, FLAME_HW, 0.60)))
    shapes.append(("hole", flame_points(CX, FLAME_TIP + 33, FLAME_BASE - 1, FLAME_HW * 0.42, 0.90)))
    for bx in (CX - BAR_DX, CX + BAR_DX):
        shapes.append(("rect", (bx - BAR_W / 2, TOP, bx + BAR_W / 2, BOT)))                 # shaft
        shapes.append(("rect", (bx - SERIF_W / 2, TOP, bx + SERIF_W / 2, TOP + SERIF_H)))    # top serif
        shapes.append(("rect", (bx - SERIF_W / 2, BOT - SERIF_H, bx + SERIF_W / 2, BOT)))    # bottom serif
    # bottom rune ornament: diamond flanked by ticks with dots
    shapes.append(("poly", diamond(CX, ORN_Y, 11.0)))
    for s in (-1, 1):
        shapes.append(("line", (CX + s * 28, ORN_Y, CX + s * 57, ORN_Y, 4.5)))
        shapes.append(("circle", (CX + s * 64, ORN_Y, 4.5)))
    return shapes


def draw_shapes(shapes, fill=255, outline=0.0) -> Image.Image:
    """Render shapes filled (outline=0) or as outlines grown by `outline` px."""
    m = Image.new("L", (S, S), 0)
    d = ImageDraw.Draw(m)
    for sh in shapes:
        kind = sh[0]
        if kind == "hole" and not outline:
            d.polygon([(P(x), P(y)) for x, y in sh[1]], fill=0)
            continue
        if kind in ("poly", "hole"):
            pts = [(P(x), P(y)) for x, y in sh[1]]
            if outline:
                w = max(1, P(outline * 2))
                d.line(pts + [pts[0], pts[1]], fill=fill, width=w, joint="curve")
            else:
                d.polygon(pts, fill=fill)
        elif kind == "rect":
            x0, y0, x1, y1 = sh[1]
            if outline:
                d.rectangle([P(x0 - outline), P(y0 - outline), P(x1 + outline), P(y1 + outline)],
                            outline=fill, width=max(1, P(outline * 2)))
            else:
                d.rectangle([P(x0), P(y0), P(x1), P(y1)], fill=fill)
        elif kind == "line":
            x0, y0, x1, y1, w0 = sh[1]
            w = w0 + (2 * outline if outline else 0)
            d.line([(P(x0), P(y0)), (P(x1), P(y1))], fill=fill, width=max(1, P(w)))
            for px_, py_ in ((x0, y0), (x1, y1)):
                r = w / 2
                d.ellipse([P(px_ - r), P(py_ - r), P(px_ + r), P(py_ + r)], fill=fill)
        elif kind == "circle":
            cx_, cy_, r = sh[1]
            r += outline if outline else 0
            d.ellipse([P(cx_ - r), P(cy_ - r), P(cx_ + r), P(cy_ + r)], fill=fill)
    return m


def specular_mask(shapes) -> Image.Image:
    """Thin highlight strips on the left flank / top edges of the II."""
    m = Image.new("L", (S, S), 0)
    d = ImageDraw.Draw(m)
    for bx in (CX - BAR_DX, CX + BAR_DX):
        left = bx - BAR_W / 2
        d.rectangle([P(left + 4), P(TOP + SERIF_H + 5), P(left + 10), P(BOT - SERIF_H - 5)], fill=235)
        d.rectangle([P(bx - SERIF_W / 2 + 5), P(TOP + 4), P(bx + SERIF_W / 2 - 5), P(TOP + 8)], fill=185)
        d.rectangle([P(bx - SERIF_W / 2 + 5), P(BOT - SERIF_H + 4), P(bx + SERIF_W / 2 - 5), P(BOT - SERIF_H + 8)], fill=120)
    return m.filter(ImageFilter.GaussianBlur(P(1.2)))


def shade_mask(shapes) -> Image.Image:
    """Soft shade strips along the right flank / bottom edges of the II (3D pillow)."""
    m = Image.new("L", (S, S), 0)
    d = ImageDraw.Draw(m)
    for bx in (CX - BAR_DX, CX + BAR_DX):
        right = bx + BAR_W / 2
        d.rectangle([P(right - 9), P(TOP + SERIF_H + 4), P(right - 2), P(BOT - SERIF_H - 4)], fill=170)
        d.rectangle([P(bx - SERIF_W / 2 + 5), P(BOT - 7), P(bx + SERIF_W / 2 - 5), P(BOT - 3)], fill=150)
        d.rectangle([P(bx - SERIF_W / 2 + 5), P(TOP + SERIF_H - 5), P(bx + SERIF_W / 2 - 5), P(TOP + SERIF_H - 1)], fill=110)
    return m.filter(ImageFilter.GaussianBlur(P(1.4)))


def studs():
    """(cx, cy, radius, is_big) studs on the ring: 4 big cardinals + 8 small."""
    out = []
    for k in range(12):
        ang = math.radians(-90 + k * 30)
        big = (k % 3 == 0)
        out.append((CX + STUD_R * math.cos(ang), CY + STUD_R * math.sin(ang), 9.5 if big else 6.0, big))
    return out


def sparkle(canvas: Image.Image, cx: float, cy: float, r: float, alpha: float = 0.9) -> None:
    """Small 4-point specular star (light glint on the ring)."""
    m = Image.new("L", (S, S), 0)
    d = ImageDraw.Draw(m)
    pts = [(cx, cy - r), (cx + r * 0.16, cy - r * 0.16), (cx + r, cy), (cx + r * 0.16, cy + r * 0.16),
           (cx, cy + r), (cx - r * 0.16, cy + r * 0.16), (cx - r, cy), (cx - r * 0.16, cy - r * 0.16)]
    d.polygon([(P(x), P(y)) for x, y in pts], fill=255)
    # soft halo
    halo = m.filter(ImageFilter.GaussianBlur(P(r * 0.35))).point(lambda v: int(v * 0.55))
    paste(canvas, (255, 238, 190), halo, alpha * 0.55)
    paste(canvas, (255, 250, 228), m.filter(ImageFilter.GaussianBlur(P(0.5))), alpha)


# --------------------------------------------------------------------------- #
#  Build the medallion (transparent layer)
# --------------------------------------------------------------------------- #
def build_emblem() -> Image.Image:
    canvas = Image.new("RGBA", (S, S), (0, 0, 0, 0))

    # ---- 1. inner crimson glow disc -------------------------------------- #
    gx, gy = CX, CY - 4
    disc_rgb = place(
        colorize(radial(P(2 * R_DISC)), [
            (0.00, (228, 96, 52)), (0.10, RED_HOT), (0.24, (166, 50, 30)), (0.42, RED_MID),
            (0.64, RED_LOW), (0.84, RED_DEEP), (1.00, RED_EDGE)]),
        (gx, gy), R_DISC)
    paste(canvas, disc_rgb, ellipse_mask(gx, gy, R_DISC), 1.0)

    # soft inner shadow under the ring (depth)
    shade = annulus_mask(gx, gy, R_DISC, R_DISC - 30).filter(ImageFilter.GaussianBlur(P(9)))
    paste(canvas, (10, 5, 4), ImageChops.multiply(shade, ellipse_mask(gx, gy, R_DISC)), 0.55)

    # ember glow behind the flame
    gr = 92.0
    ember = radial(P(2 * gr)).point(lambda v: int((255 - v) * 0.40))
    full = Image.new("L", (S, S), 0)
    full.paste(ember, (P(CX - gr), P(126 - gr)))
    full = ImageChops.multiply(full, ellipse_mask(gx, gy, R_DISC - 4))
    paste(canvas, (255, 122, 56), full)

    # subtle radial rays of light on the disc
    rays = Image.new("L", (S, S), 0)
    rd = ImageDraw.Draw(rays)
    for k in range(16):
        if k % 2 == 0:
            continue
        ang = math.radians(k * 22.5 + 11.25)
        p0 = (P(CX + 40 * math.cos(ang)), P(CY + 40 * math.sin(ang)))
        p1 = (P(CX + 184 * math.cos(ang)), P(CY + 184 * math.sin(ang)))
        rd.line([p0, p1], fill=255, width=P(7))
    rays = rays.filter(ImageFilter.GaussianBlur(P(5)))
    rays = ImageChops.multiply(rays, ellipse_mask(gx, gy, R_DISC - 2))
    paste(canvas, (255, 150, 80), rays, 0.085)

    # ---- 2. thin inner gold accent ring ---------------------------------- #
    paste(canvas, ring_grad([(0.0, (250, 222, 140)), (0.5, (176, 142, 70)), (1.0, (84, 64, 34))]),
          annulus_mask(CX, CY, R_ACCENT[0], R_ACCENT[1]), 0.95)

    # ---- 3. gold glyph group: shadow -> dark halo -> gold -> bevel ------- #
    shapes = glyph_shapes()
    glyph_mask = draw_shapes(shapes)

    s_near = ImageChops.offset(glyph_mask, 0, P(9)).filter(ImageFilter.GaussianBlur(P(7))).point(lambda v: int(v * 0.80))
    s_far = ImageChops.offset(glyph_mask, 0, P(5)).filter(ImageFilter.GaussianBlur(P(22))).point(lambda v: int(v * 0.55))
    paste(canvas, (4, 2, 2), ImageChops.add(s_near, s_far, scale=1.0, offset=0))

    halo = draw_shapes(shapes, outline=4.2).filter(ImageFilter.GaussianBlur(P(0.7)))
    paste(canvas, EDGE_DARK, halo, 0.90)

    gold = colorize(vgrad(), [
        (0.00, GOLD_HI), (0.20, (254, 238, 176)), (0.40, GOLD_LT), (0.58, (214, 178, 88)),
        (0.78, (150, 118, 56)), (1.00, (108, 82, 40))])
    paste(canvas, gold, glyph_mask, 1.0)

    # 3D pillow bevel: right-side shade (inside glyph), then left-side highlight
    paste(canvas, (92, 66, 30), ImageChops.multiply(shade_mask(shapes), glyph_mask), 0.55)
    paste(canvas, (255, 248, 222), ImageChops.multiply(specular_mask(shapes), glyph_mask), 0.62)

    # flame inner core: warm hot spot inside the hollow flame
    core_r = 15.0
    core = radial(P(2 * core_r)).point(lambda v: int((255 - v) * 0.55))
    core_full = Image.new("L", (S, S), 0)
    core_full.paste(core, (P(CX - core_r), P(136 - core_r)))
    paste(canvas, (255, 214, 120), ImageChops.multiply(core_full, glyph_mask), 1.0)

    # ---- 4. ornate bronze / gold ring with bevel ------------------------- #
    paste(canvas, ring_grad([
        (0.00, (253, 235, 168)), (0.10, (242, 211, 122)), (0.30, GOLD), (0.52, (156, 126, 62)),
        (0.78, BRONZE_DARK), (1.00, (46, 36, 20))]),
        annulus_mask(CX, CY, R_RING_OUT, R_RING_IN), 1.0)

    # outer rim highlight (light comes from top-left)
    paste(canvas, ring_grad([(0.0, (255, 245, 200)), (0.35, (238, 206, 120)), (0.7, (170, 138, 70)), (1.0, (112, 88, 44))]),
          annulus_mask(CX, CY, R_RING_OUT - 0.8, R_RING_OUT - 5.2), 0.95)
    # inner shadow bevel
    paste(canvas, ring_grad([(0.0, (104, 82, 42)), (0.40, (68, 54, 30)), (0.75, (34, 26, 14)), (1.0, (20, 15, 9))]),
          annulus_mask(CX, CY, R_RING_IN + 5.4, R_RING_IN), 0.96)
    # thin dark separators framing the decorated band
    sep = [(0.0, (34, 26, 13)), (1.0, (14, 10, 6))]
    paste(canvas, ring_grad(sep), annulus_mask(CX, CY, R_RING_OUT - 5.2, R_RING_OUT - 6.6), 0.70)
    paste(canvas, ring_grad(sep), annulus_mask(CX, CY, R_RING_IN + 6.8, R_RING_IN + 5.4), 0.70)
    # crisp dark outline on both ring edges
    for rr in (R_RING_OUT + 0.6, R_RING_IN - 0.4):
        paste(canvas, (10, 8, 5), annulus_mask(CX, CY, rr + 0.9, rr - 0.9), 0.78)

    # diagonal specular sweep across the decorated band (top-left glint)
    sweep = dgrad().point(band(0.30, 0.40, 0.10))
    paste(canvas, ring_grad([(0.0, (255, 250, 224)), (0.5, (255, 240, 190)), (1.0, (230, 200, 120))]),
          ImageChops.multiply(sweep, annulus_mask(CX, CY, R_RING_OUT - 6.6, R_RING_IN + 5.4)), 0.50)
    # bottom-right falloff on the same band (darker, calmer)
    fall = dgrad().point(band(0.80, 0.90, 0.10))
    paste(canvas, (26, 18, 9), ImageChops.multiply(fall, annulus_mask(CX, CY, R_RING_OUT - 6.6, R_RING_IN + 5.4)), 0.30)

    # outer thin ring
    paste(canvas, ring_grad([(0.0, (246, 214, 128)), (0.42, (178, 144, 70)), (0.8, (94, 74, 40)), (1.0, (62, 48, 28))]),
          annulus_mask(CX, CY, R_OUTER[0], R_OUTER[1]), 0.95)
    # hairline outer dark edge for contrast on light desktops
    paste(canvas, (12, 9, 6), annulus_mask(CX, CY, R_OUTER[0] + 1.6, R_OUTER[0] + 0.4), 0.55)

    # ---- 5. studs on the ring -------------------------------------------- #
    edge_m = Image.new("L", (S, S), 0)
    fill_m = Image.new("L", (S, S), 0)
    big_hl = Image.new("L", (S, S), 0)
    de, df, dh = ImageDraw.Draw(edge_m), ImageDraw.Draw(fill_m), ImageDraw.Draw(big_hl)
    for sx, sy, sr, big in studs():
        de.polygon([(P(x), P(y)) for x, y in diamond(sx, sy, sr + 2.2)], fill=255)
        df.polygon([(P(x), P(y)) for x, y in diamond(sx, sy, sr)], fill=255)
        if big:
            dh.polygon([(P(x), P(y)) for x, y in diamond(sx - sr * 0.22, sy - sr * 0.24, sr * 0.42)], fill=255)
            dh.polygon([(P(x), P(y)) for x, y in diamond(sx + sr * 0.20, sy + sr * 0.22, sr * 0.32)], fill=120)
    paste(canvas, EDGE_DARK, edge_m.filter(ImageFilter.GaussianBlur(P(0.5))), 0.92)
    paste(canvas, ring_grad([(0.0, (255, 240, 178)), (0.45, (232, 197, 108)), (0.8, (162, 130, 64)), (1.0, (110, 88, 44))]), fill_m, 1.0)
    paste(canvas, (255, 250, 228), big_hl.filter(ImageFilter.GaussianBlur(P(0.5))), 0.85)

    # ---- 6. light glints (top-left of the ring, ember of the flame) ------ #
    sparkle(canvas, CX - 150, CY - 152, 15.0, 0.80)
    sparkle(canvas, CX + 168, CY + 128, 8.0, 0.45)

    return canvas


# --------------------------------------------------------------------------- #
#  Tile: rounded dark square + scaled emblem
# --------------------------------------------------------------------------- #
def build_tile() -> Image.Image:
    """RGBA canvas (S x S): rounded-square charcoal tile with the emblem on top."""
    # background: diagonal light from top-left + radial vignette
    bg = colorize(radial(S), [(0.0, BG_LIT), (0.38, (24, 21, 16)), (0.62, BG_BASE), (0.86, (11, 10, 8)), (1.0, BG_DEEP)])
    diag = ImageChops.multiply(dgrad(), dgrad()).point(lambda v: 255 - int(v * 0.35))
    bg = ImageChops.multiply(bg, Image.merge("RGB", [diag, diag, diag])).point(lambda v: min(255, int(v * 1.30)))
    canvas = bg.convert("RGBA")

    # soft top sheen on the tile
    sheen = Image.new("L", (S, S), 0)
    sheen.paste(vgrad().point(lambda v: max(0, 120 - v)), (0, 0))
    paste(canvas, (255, 236, 190), sheen, 0.07)

    # emblem layer, scaled and centred
    emb = build_emblem()
    es = int(round(S * EMBLEM_SCALE))
    emb_small = emb.resize((es, es), Image.LANCZOS)
    off = (S - es) // 2
    layer = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    layer.paste(emb_small, (off, off))

    # soft contact shadow under the medallion
    sh = layer.split()[3].filter(ImageFilter.GaussianBlur(P(7))).point(lambda v: int(v * 0.75))
    shadow = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    shadow.putalpha(ImageChops.offset(sh, 0, P(4)))
    canvas.alpha_composite(shadow)
    canvas.alpha_composite(layer)

    # inner rim light along the top-left of the rounded tile
    rim = rounded_mask(CORNER_R, inset=1.6)
    inner = rounded_mask(CORNER_R, inset=5.0)
    rim_ring = ImageChops.subtract(rim, inner)
    grad_mask = ImageChops.multiply(rim_ring, hgrad().point(lambda v: 255 - v))
    paste(canvas, (255, 232, 176), grad_mask.filter(ImageFilter.GaussianBlur(P(0.6))), 0.22)

    # transparent outside the rounded square
    canvas.putalpha(rounded_mask(CORNER_R))
    return canvas


# --------------------------------------------------------------------------- #
#  ICO writer (BMP frames for small sizes, PNG frames for >= 64)
# --------------------------------------------------------------------------- #
def _bmp_frame(im: Image.Image) -> bytes:
    """32-bit BGRA DIB (bottom-up) + 1-bpp AND mask (all zero: alpha is used)."""
    w, h = im.size
    px = im.load()
    xor = bytearray()
    for y in range(h - 1, -1, -1):
        row = bytearray()
        for x in range(w):
            r, g, b, a = px[x, y]
            row += bytes((b, g, r, a))
        xor += row
    and_row = ((w + 31) // 32) * 4
    andm = bytes(and_row * h)
    hdr = struct.pack("<IiiHHIIiiII", 40, w, h * 2, 1, 32, 0, len(xor) + len(andm), 0, 0, 0, 0)
    return hdr + bytes(xor) + andm


def write_ico(path: Path, frames) -> None:
    entries = []
    for size, im in frames:
        if size >= 64:
            buf = io.BytesIO()
            im.save(buf, format="PNG", optimize=True)
            entries.append((size, buf.getvalue()))
        else:
            entries.append((size, _bmp_frame(im)))
    header = struct.pack("<HHH", 0, 1, len(entries))
    offset = 6 + 16 * len(entries)
    out = [header]
    for size, data in entries:
        w = 0 if size >= 256 else size
        out.append(struct.pack("<BBBBHHII", w, w, 0, 0, 1, 32, len(data), offset))
        offset += len(data)
    out.extend(data for _size, data in entries)
    path.write_bytes(b"".join(out))


def resized(canvas: Image.Image, size: int) -> Image.Image:
    """Downsample the supersampled tile to `size` and sharpen small variants."""
    im = canvas.resize((size, size), Image.LANCZOS)
    if size <= 48:
        rgb = im.convert("RGB").filter(ImageFilter.UnsharpMask(radius=0.7, percent=85, threshold=1))
        out = rgb.convert("RGBA")
        out.putalpha(im.split()[3])
        return out
    return im


def main() -> None:
    t0 = time.time()
    canvas = build_tile()

    png_path = HERE / "icon.png"
    ico_path = HERE / "icon.ico"
    png256_path = HERE / "icon_256.png"

    resized(canvas, BASE).save(png_path, format="PNG", optimize=True)
    frames = [(sz, resized(canvas, sz)) for sz in ICO_SIZES]
    write_ico(ico_path, frames)
    resized(canvas, 256).save(png256_path, format="PNG", optimize=True)

    print("wrote %s  (%dx%d, %d bytes)" % (png_path, BASE, BASE, png_path.stat().st_size))
    print("wrote %s  (%dx%d, %d bytes)" % (png256_path, 256, 256, png256_path.stat().st_size))
    print("wrote %s  (sizes: %s, %d bytes)" % (
        ico_path, ", ".join("%dx%d" % (s, s) for s in ICO_SIZES), ico_path.stat().st_size))
    print("done in %.2fs" % (time.time() - t0))


if __name__ == "__main__":
    main()
