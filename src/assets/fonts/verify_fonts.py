# -*- coding: utf-8 -*-
"""
verify_fonts.py -- Cyrillic + Latin coverage check for the bundled fonts.

Pillow-only. For every TTF next to this script it renders (at 64 px):
  * "Привет Ёжик 123"          (mixed Cyrillic / Latin / digits)
  * "The quick brown fox 123"  (Latin)
  * the full Russian alphabet  (upper + lower, 66 letters incl. Ё/ё)
and checks, glyph by glyph, that the bitmap is non-empty and differs from the
font's .notdef box (rendered via an unmapped private-use codepoint U+E000).

Usage:
  python tools/poe2_optimizer/assets/fonts/verify_fonts.py
Exit code 0 = every font passed.
"""
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")
from PIL import Image, ImageDraw, ImageFont

FONTS_DIR = os.path.dirname(os.path.abspath(__file__))
SIZE = 64
FILES = ["Heading-Bold.ttf", "Heading-Regular.ttf", "Body-Regular.ttf", "Body-Bold.ttf"]
CYR_TEXT = "Привет Ёжик 123"
LAT_TEXT = "The quick brown fox 123"
RU_ALPHA = "АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯабвгдеёжзийклмнопрстуфхцчшщъыьэюя"


def render(font, text):
    img = Image.new("L", (SIZE * max(2, len(text)) + SIZE * 2, SIZE * 2), 0)
    ImageDraw.Draw(img).text((SIZE // 2, SIZE // 2), text, font=font, fill=255)
    return img


def ink_bytes(img):
    return sum(1 for b in img.tobytes() if b > 0)


def main():
    all_ok = True
    for fn in FILES:
        path = os.path.join(FONTS_DIR, fn)
        font = ImageFont.truetype(path, SIZE)
        family, style = font.getname()
        print("%s  (%s %s)" % (fn, family, style))
        notdef = render(font, "\uE000").tobytes()
        font_ok = True
        for label, text in (("CYR", CYR_TEXT), ("LAT", LAT_TEXT), ("RU", RU_ALPHA)):
            img = render(font, text)
            ink = ink_bytes(img)
            missing, notdef_like = [], []
            for ch in sorted(set(text) - {" "}):
                g = render(font, ch)
                if ink_bytes(g) == 0:
                    missing.append(ch)
                elif g.tobytes() == notdef:
                    notdef_like.append(ch)
            ok = ink > 0 and not missing and not notdef_like
            font_ok = font_ok and ok
            print("  %-3s %-26r ink=%6d glyphs=%2d missing=%s notdef_like=%s -> %s" % (
                label, text, ink, len(set(text) - {" "}), missing or "none",
                "".join(notdef_like) or "none", "PASS" if ok else "FAIL"))
        print("  -> %s" % ("PASS" if font_ok else "FAIL"))
        all_ok = all_ok and font_ok
    print("ALL FONTS: %s" % ("PASS" if all_ok else "FAIL"))
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
