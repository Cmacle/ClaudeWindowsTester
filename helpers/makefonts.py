#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Cmacle and contributors
"""Build stand-in "Segoe UI" fonts for the Wine prefix.

Wine has no Segoe UI, and its font linking does not fill missing glyphs for
substituted faces, so symbols such as U+2197 (arrow), U+25CF (circle) and
U+2610 (ballot box) render as empty boxes even though real Windows would draw
them. This script makes TrueType files named "Segoe UI" from Open Sans (close
metrics) and copies every code point Open Sans lacks from DejaVu Sans.

usage: makefonts.py OUTDIR
"""
import copy
import sys
from pathlib import Path

from fontTools.ttLib import TTFont

OS_DIR = Path("/usr/share/fonts/truetype/open-sans")
DV_DIR = Path("/usr/share/fonts/truetype/dejavu")

# (Open Sans file, DejaVu file, GDI family, GDI subfamily, typographic family, typographic subfamily, out)
FACES = [
    ("OpenSans-Regular.ttf", "DejaVuSans.ttf", "Segoe UI", "Regular", None, None, "segoeui.ttf"),
    ("OpenSans-Bold.ttf", "DejaVuSans-Bold.ttf", "Segoe UI", "Bold", None, None, "segoeuib.ttf"),
    ("OpenSans-Italic.ttf", "DejaVuSans-Oblique.ttf", "Segoe UI", "Italic", None, None, "segoeuii.ttf"),
    ("OpenSans-BoldItalic.ttf", "DejaVuSans-BoldOblique.ttf", "Segoe UI", "Bold Italic", None, None, "segoeuiz.ttf"),
    ("OpenSans-Semibold.ttf", "DejaVuSans-Bold.ttf", "Segoe UI Semibold", "Regular", "Segoe UI", "Semibold", "seguisb.ttf"),
    ("OpenSans-Light.ttf", "DejaVuSans.ttf", "Segoe UI Light", "Regular", "Segoe UI", "Light", "segoeuil.ttf"),
    ("OpenSans-Light.ttf", "DejaVuSans.ttf", "Segoe UI Semilight", "Regular", "Segoe UI", "Semilight", "segoeuisl.ttf"),
    ("OpenSans-ExtraBold.ttf", "DejaVuSans-Bold.ttf", "Segoe UI Black", "Regular", "Segoe UI", "Black", "seguibl.ttf"),
    ("DejaVuSans.ttf", None, "Segoe UI Symbol", "Regular", None, None, "seguisym.ttf"),
    ("DejaVuSans.ttf", None, "Segoe UI Emoji", "Regular", None, None, "seguiemj.ttf"),
]


def find(name):
    for d in (OS_DIR, DV_DIR):
        if (d / name).exists():
            return d / name
    raise FileNotFoundError(name)


def copy_glyph(src, dst, gname, mapping):
    """Copy glyph gname (and composite components) from src into dst; return new name."""
    if gname in mapping:
        return mapping[gname]
    new = "dv_" + gname
    while new in dst["glyf"].glyphs:
        new += "_"
    mapping[gname] = new
    g = copy.deepcopy(src["glyf"][gname])
    if g.isComposite():
        for comp in g.components:
            comp.glyphName = copy_glyph(src, dst, comp.glyphName, mapping)
    order = dst.getGlyphOrder()
    order.append(new)
    dst["glyf"].glyphs[new] = g
    dst["glyf"].glyphOrder = order
    dst["hmtx"].metrics[new] = src["hmtx"].metrics[gname]
    return new


def merge(base, extra):
    have = set()
    for t in base["cmap"].tables:
        have |= set(t.cmap)
    src_map = extra.getBestCmap()
    mapping, added = {}, {}
    for cp, gname in sorted(src_map.items()):
        if cp in have or cp < 0x20:
            continue
        added[cp] = copy_glyph(extra, base, gname, mapping)
    base.setGlyphOrder(base["glyf"].glyphOrder)
    for t in base["cmap"].tables:
        if t.isUnicode():
            for cp, g in added.items():
                if t.format == 4 and cp > 0xFFFF:
                    continue
                t.cmap[cp] = g
    base["maxp"].numGlyphs = len(base.getGlyphOrder())
    if "post" in base:
        base["post"].formatType = 3.0  # don't store glyph names
    if "hdmx" in base:
        del base["hdmx"]
    if "LTSH" in base:
        del base["LTSH"]
    return len(added)


def rename(font, fam, sub, tfam, tsub):
    name = font["name"]
    full = fam if sub == "Regular" else f"{fam} {sub}"
    ps = full.replace(" ", "")
    name.names = [n for n in name.names if n.nameID not in (1, 2, 3, 4, 6, 16, 17, 21, 22)]
    vals = {1: fam, 2: sub, 3: f"cwt:{ps}", 4: full, 6: ps}
    if tfam:
        vals[16], vals[17] = tfam, tsub
    for nid, v in vals.items():
        name.setName(v, nid, 3, 1, 0x409)
        name.setName(v, nid, 1, 0, 0)
    os2 = font["OS/2"]
    bold, italic = "Bold" in sub, "Italic" in sub
    os2.fsSelection = (os2.fsSelection & ~0b1100001) | (0x20 if bold else 0) | (0x01 if italic else 0) | \
        (0x40 if not bold and not italic else 0)
    font["head"].macStyle = (1 if bold else 0) | (2 if italic else 0)


def main():
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    for base_f, extra_f, fam, sub, tfam, tsub, fn in FACES:
        base = TTFont(find(base_f))
        n = merge(base, TTFont(find(extra_f))) if extra_f else 0
        rename(base, fam, sub, tfam, tsub)
        base.save(out / fn)
        print(f"{fn}: {fam} {sub} (+{n} glyphs)")


if __name__ == "__main__":
    main()
