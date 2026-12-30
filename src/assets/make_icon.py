# -*- coding: utf-8 -*-
"""
make_icon.py -- procedural app icon for the PoE2 Optimizer (Pillow only).

Generates an ORIGINAL emblem (no game logo or copyrighted art is copied):
  * dark charcoal medallion (#12100d) with a soft vignette
  * ornate bronze / gold ring with a subtle bevel and studs
  * inner dark-red glow disc
  * a bold gold roman "II" with serifs, a small flame ornament above it
    and a rune-like diamond + tick ornament below it

Outputs (next to this script):
  icon.png   512x512 RGBA (saved as RGB, opaque)
  icon.ico   multi-size: 16, 24, 32, 48, 64, 128, 256

Usage:
  python tools/poe2_optimizer/assets/make_icon.py

Everything is drawn at 4x supersampling and downsampled with LANCZOS so the
16 px variant stays crisp. Deterministic: same input -> same bytes.
"""
from __future__ import annotations

import functools
import math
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
ICO_SIZES = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]


def P(v: float) -> int:
    """Scale a coordinate from the 512-space into the supersampled canvas."""
    return int(round(v * SS))


# --------------------------------------------------------------------------- #
#  Palette
# --------------------------------------------------------------------------- #
BG_LIT = (28, 25, 19)
BG_BASE = (18, 16, 13)        # #12100d
BG_DEEP = (8, 7, 6)

GOLD_HI = (250, 228, 156)
GOLD_LT = (232, 197, 108)
GOLD = (200, 162, 74)         # #c8a24a
GOLD_DK = (120, 94, 44)
BRONZE_DARK = (74, 59, 34)    # #4a3b22
EDGE_DARK = (20, 14, 8)

RED_HOT = (190, 66, 36)
RED_MID = (128, 34, 22)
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
FLAME_TIP, FLAME_BASE, FLAME_HW = 95.0, 158.0, 24.0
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
    shapes.append(("hole", flame_points(CX, FLAME_TIP + 31, FLAME_BASE - 1, FLAME_HW * 0.44, 0.88)))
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
        d.rectangle([P(left + 5), P(TOP + SERIF_H + 5), P(left + 11), P(BOT - SERIF_H - 5)], fill=215)
        d.rectangle([P(bx - SERIF_W / 2 + 5), P(TOP + 4), P(bx + SERIF_W / 2 - 5), P(TOP + 8)], fill=175)
        d.rectangle([P(bx - SERIF_W / 2 + 5), P(BOT - SERIF_H + 4), P(bx + SERIF_W / 2 - 5), P(BOT - SERIF_H + 8)], fill=120)
    return m.filter(ImageFilter.GaussianBlur(P(1.1)))


def studs():
    """(cx, cy, radius, is_big) studs on the ring: 4 big cardinals + 8 small."""
    out = []
    for k in range(12):
        ang = math.radians(-90 + k * 30)
        big = (k % 3 == 0)
        out.append((CX + STUD_R * math.cos(ang), CY + STUD_R * math.sin(ang), 9.5 if big else 6.0, big))
    return out


# --------------------------------------------------------------------------- #
#  Build
# --------------------------------------------------------------------------- #
def build() -> Image.Image:
    # ---- 1. charcoal background with vignette ---------------------------- #
    canvas = colorize(radial(S), [(0.0, BG_LIT), (0.42, BG_BASE), (0.74, (13, 11, 9)), (1.0, BG_DEEP)]).convert("RGBA")

    # ---- 2. inner crimson glow disc -------------------------------------- #
    gx, gy = CX, CY - 4
    disc_rgb = place(
        colorize(radial(P(2 * R_DISC)), [
            (0.00, RED_HOT), (0.15, (160, 47, 28)), (0.32, RED_MID), (0.56, RED_LOW),
            (0.80, RED_DEEP), (1.00, RED_EDGE)]),
        (gx, gy), R_DISC)
    paste(canvas, disc_rgb, ellipse_mask(gx, gy, R_DISC), 1.0)

    # ember glow behind the flame
    gr = 86.0
    ember = radial(P(2 * gr)).point(lambda v: int((255 - v) * 0.34))
    full = Image.new("L", (S, S), 0)
    full.paste(ember, (P(CX - gr), P(126 - gr)))
    paste(canvas, (240, 112, 52), full)

    # subtle radial rays of light on the disc (kept very faint)
    rays = Image.new("L", (S, S), 0)
    rd = ImageDraw.Draw(rays)
    for k in range(16):
        ang = math.radians(k * 22.5 + 11.25)
        if k % 2 == 0:
            continue
        p0 = (P(CX + 40 * math.cos(ang)), P(CY + 40 * math.sin(ang)))
        p1 = (P(CX + 184 * math.cos(ang)), P(CY + 184 * math.sin(ang)))
        rd.line([p0, p1], fill=255, width=P(7))
    rays = rays.filter(ImageFilter.GaussianBlur(P(5)))
    rays = ImageChops.multiply(rays, ellipse_mask(gx, gy, R_DISC - 2))
    paste(canvas, (255, 150, 80), rays, 0.075)

    # ---- 3. thin inner gold accent ring ---------------------------------- #
    paste(canvas, ring_grad([(0.0, (242, 210, 122)), (0.5, (166, 132, 64)), (1.0, (78, 60, 32))]),
          annulus_mask(CX, CY, R_ACCENT[0], R_ACCENT[1]), 0.92)

    # ---- 4. gold glyph group: shadow -> dark halo -> gold -> speculars --- #
    shapes = glyph_shapes()
    glyph_mask = draw_shapes(shapes)

    s_near = ImageChops.offset(glyph_mask, 0, P(9)).filter(ImageFilter.GaussianBlur(P(7))).point(lambda v: int(v * 0.80))
    s_far = ImageChops.offset(glyph_mask, 0, P(5)).filter(ImageFilter.GaussianBlur(P(22))).point(lambda v: int(v * 0.55))
    paste(canvas, (4, 2, 2), ImageChops.add(s_near, s_far, scale=1.0, offset=0))

    halo = draw_shapes(shapes, outline=4.2).filter(ImageFilter.GaussianBlur(P(0.7)))
    paste(canvas, EDGE_DARK, halo, 0.88)

    gold = colorize(vgrad(), [
        (0.00, GOLD_HI), (0.22, (252, 233, 165)), (0.42, GOLD_LT), (0.62, GOLD),
        (0.82, (146, 114, 54)), (1.00, (104, 80, 38))])
    paste(canvas, gold, glyph_mask, 1.0)

    paste(canvas, (255, 247, 218), specular_mask(shapes), 0.60)

    # ---- 5. ornate bronze / gold ring with bevel ------------------------- #
    paste(canvas, ring_grad([
        (0.00, (252, 232, 162)), (0.10, (240, 208, 118)), (0.30, GOLD), (0.52, (154, 124, 60)),
        (0.78, BRONZE_DARK), (1.00, (46, 36, 20))]),
        annulus_mask(CX, CY, R_RING_OUT, R_RING_IN), 1.0)

    # outer rim highlight (light comes from top-left)
    paste(canvas, ring_grad([(0.0, (255, 243, 194)), (0.35, (235, 202, 114)), (0.7, (168, 136, 68)), (1.0, (110, 86, 42))]),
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

    # outer thin ring
    paste(canvas, ring_grad([(0.0, (244, 212, 124)), (0.42, (176, 142, 68)), (0.8, (92, 72, 38)), (1.0, (60, 46, 26))]),
          annulus_mask(CX, CY, R_OUTER[0], R_OUTER[1]), 0.94)

    # ---- 6. studs on the ring -------------------------------------------- #
    edge_m = Image.new("L", (S, S), 0)
    fill_m = Image.new("L", (S, S), 0)
    big_hl = Image.new("L", (S, S), 0)
    de, df, dh = ImageDraw.Draw(edge_m), ImageDraw.Draw(fill_m), ImageDraw.Draw(big_hl)
    for sx, sy, sr, big in studs():
        de.polygon([(P(x), P(y)) for x, y in diamond(sx, sy, sr + 2.2)], fill=255)
        df.polygon([(P(x), P(y)) for x, y in diamond(sx, sy, sr)], fill=255)
        if big:
            dh.polygon([(P(x), P(y)) for x, y in diamond(sx - sr * 0.22, sy - sr * 0.24, sr * 0.42)], fill=255)
    paste(canvas, EDGE_DARK, edge_m.filter(ImageFilter.GaussianBlur(P(0.5))), 0.90)
    paste(canvas, ring_grad([(0.0, (255, 238, 172)), (0.45, (230, 194, 104)), (0.8, (160, 128, 62)), (1.0, (108, 86, 42))]), fill_m, 1.0)
    paste(canvas, (255, 249, 224), big_hl.filter(ImageFilter.GaussianBlur(P(0.5))), 0.80)

    return canvas


def main() -> None:
    t0 = time.time()
    canvas = build()
    final = canvas.convert("RGB").resize((BASE, BASE), Image.LANCZOS)

    png_path = HERE / "icon.png"
    ico_path = HERE / "icon.ico"
    final.save(png_path, format="PNG", optimize=True)
    final.save(ico_path, format="ICO", sizes=ICO_SIZES)

    print("wrote %s  (%dx%d, %d bytes)" % (png_path, BASE, BASE, png_path.stat().st_size))
    print("wrote %s  (sizes: %s, %d bytes)" % (
        ico_path, ", ".join("%dx%d" % s for s in ICO_SIZES), ico_path.stat().st_size))
    print("done in %.2fs" % (time.time() - t0))


if __name__ == "__main__":
    main()
