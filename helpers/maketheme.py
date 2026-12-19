#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Cmacle and contributors
"""Build cwt11.msstyles: Wine's Light theme restyled to look like Windows 11.

Wine's own light.msstyles (LGPL, read from the installed Wine at build time, never
redistributed) supplies the part layout. This script rewrites its system colours, fonts and
metrics to the Windows 10/11 defaults and redraws the bitmaps of the controls apps use most
so they match how Windows 11 draws comctl32 v6 controls:
  - push buttons and drop-down lists: Windows 11 style (white, grey border, 4 px rounding,
    light blue on hover, accent border when default)
  - check boxes, radio buttons, edits, scroll bars, tabs, headers, trackbars, progress bars,
    tooltips: the Windows 10 aero look, which Windows 11 keeps for these classic controls

usage: maketheme.py OUT.msstyles
"""
import re
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import msstyles  # noqa: E402

S = 4  # supersampling factor

# ------------------------------------------------------------------ palette
ACCENT = (0, 120, 215)        # Windows 10/11 default accent (#0078D7 / COLOR_HIGHLIGHT)
ACCENT11 = (0, 103, 192)      # Windows 11 light accent used on controls (#0067C0)
DARK = (51, 51, 51)
PRESS = (0, 84, 153)
DIS = (204, 204, 204)
WHITE = (255, 255, 255)

# Real GetSysColor() values of Windows 10/11 (light, default theme), except where noted.
SYSCOLORS = {
    "Scrollbar": "200 200 200", "Background": "0 0 0", "ActiveCaption": "153 180 209",
    "InactiveCaption": "191 205 219", "Menu": "240 240 240", "Window": "255 255 255",
    "WindowFrame": "100 100 100", "MenuText": "0 0 0", "WindowText": "0 0 0", "CaptionText": "0 0 0",
    "ActiveBorder": "180 180 180", "InactiveBorder": "244 247 252", "AppWorkSpace": "171 171 171",
    "Highlight": "0 120 215", "HighlightText": "255 255 255", "BtnFace": "240 240 240",
    "BtnShadow": "160 160 160", "GrayText": "109 109 109", "BtnText": "0 0 0",
    "InactiveCaptionText": "0 0 0", "BtnHighlight": "255 255 255", "DkShadow3d": "105 105 105",
    "Light3d": "227 227 227", "InfoText": "0 0 0", "InfoBk": "255 255 225",
    "ButtonAlternateFace": "0 0 0", "HotTracking": "0 102 204", "GradientActiveCaption": "185 209 234",
    "GradientInactiveCaption": "215 228 242", "MenuHilight": "0 120 215", "MenuBar": "240 240 240",
}
FONT = "Segoe UI"
METRICS = {
    "CaptionFont": f"{FONT}, 9", "SmallCaptionFont": f"{FONT}, 9", "MenuFont": f"{FONT}, 9",
    "StatusFont": f"{FONT}, 9", "MsgBoxFont": f"{FONT}, 9", "IconTitleFont": f"{FONT}, 9",
    "CaptionBarHeight": "22", "CaptionBarWidth": "36", "SMCaptionBarHeight": "22",
    "SMCaptionBarWidth": "22", "ScrollbarWidth": "17", "ScrollbarHeight": "17",
    "MenuBarHeight": "19", "MenuBarWidth": "19", "PaddedBorderWidth": "4", "SizingBorderWidth": "1",
}


# ------------------------------------------------------------------ drawing helpers
def canvas(w, h):
    im = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
    return im, ImageDraw.Draw(im)


def finish(im, w, h):
    return np.array(im.resize((w, h), Image.LANCZOS))


def rrect(d, x0, y0, x1, y1, r, fill=None, border=None, bw=1.0):
    """Rounded rect in output-pixel units (x1/y1 exclusive), border drawn inside."""
    s = S
    if border is not None:
        d.rounded_rectangle([x0 * s, y0 * s, x1 * s - 1, y1 * s - 1], radius=r * s, fill=border)
        i = bw
        d.rounded_rectangle([(x0 + i) * s, (y0 + i) * s, (x1 - i) * s - 1, (y1 - i) * s - 1],
                            radius=max(0, r - i) * s, fill=fill if fill is not None else (0, 0, 0, 0))
    elif fill is not None:
        d.rounded_rectangle([x0 * s, y0 * s, x1 * s - 1, y1 * s - 1], radius=r * s, fill=fill)


def line(d, pts, color, width):
    d.line([(x * S, y * S) for x, y in pts], fill=color, width=max(1, int(width * S)), joint="curve")


def poly(d, pts, color):
    d.polygon([(x * S, y * S) for x, y in pts], fill=color)


def strip(tiles):
    return np.concatenate(tiles, axis=0)


def tiles_for(theme, name, count):
    a = theme.bmp(name)
    return a.shape[1], a.shape[0] // count


# ------------------------------------------------------------------ parts
BUTTON_STATES = [  # Windows 11 comctl32 push button: fill, border, border width
    (( 253, 253, 253), (208, 208, 208), 1),   # normal
    (( 224, 238, 249), (0, 120, 212), 1),      # hot
    (( 204, 228, 247), (0, 84, 153), 1),       # pressed
    (( 245, 245, 245), (229, 229, 229), 1),    # disabled
    (( 253, 253, 253), ACCENT11, 2),           # defaulted
    (( 253, 253, 253), ACCENT11, 2),           # defaulted animating
]


def button_like(w, h, states, radius=4):
    out = []
    for fill, border, bw in states:
        im, d = canvas(w, h)
        if fill is None and border is None:
            out.append(finish(im, w, h))
            continue
        rrect(d, 0, 0, w, h, radius, fill=fill, border=border, bw=bw)
        out.append(finish(im, w, h))
    return strip(out)


def checkbox(size):
    k = size / 13.0
    boxes = [(DARK, WHITE), (ACCENT, WHITE), (PRESS, (204, 228, 247)), (DIS, WHITE)]
    marks = [DARK, ACCENT, PRESS, DIS]
    out = []
    for kind in ("unchecked", "checked", "mixed", "implicit", "excluded"):
        for (border, fill), mark in zip(boxes, marks):
            im, d = canvas(size, size)
            rrect(d, 0, 0, size, size, 0, fill=fill, border=border, bw=max(1, round(k)))
            if kind == "checked":
                line(d, [(3 * k, 6.6 * k), (5.4 * k, 9.2 * k), (10.2 * k, 3.6 * k)], mark, 1.6 * k)
            elif kind == "mixed":
                rrect(d, 3 * k, 3 * k, size - 3 * k, size - 3 * k, 0, fill=mark)
            elif kind == "excluded":
                line(d, [(3.5 * k, 3.5 * k), (9.5 * k, 9.5 * k)], mark, 1.4 * k)
                line(d, [(9.5 * k, 3.5 * k), (3.5 * k, 9.5 * k)], mark, 1.4 * k)
            out.append(finish(im, size, size))
    return strip(out)


def radio(size):
    k = size / 13.0
    boxes = [(DARK, WHITE), (ACCENT, WHITE), (PRESS, (204, 228, 247)), (DIS, WHITE)]
    marks = [DARK, ACCENT, PRESS, DIS]
    out = []
    for checked in (False, True):
        for (border, fill), mark in zip(boxes, marks):
            im, d = canvas(size, size)
            d.ellipse([0, 0, size * S - 1, size * S - 1], fill=border)
            b = max(1, round(k)) * S
            d.ellipse([b, b, size * S - 1 - b, size * S - 1 - b], fill=fill)
            if checked:
                r = 3.5 * k * S
                c = size * S / 2
                d.ellipse([c - r, c - r, c + r, c + r], fill=mark)
            out.append(finish(im, size, size))
    return strip(out)


def border_states(w, h, colors, fill=WHITE):
    out = []
    for c in colors:
        im, d = canvas(w, h)
        rrect(d, 0, 0, w, h, 0, fill=fill, border=c, bw=1)
        out.append(finish(im, w, h))
    return strip(out)


def chevron_down(w, h, colors, cw=None):
    out = []
    for c in colors:
        im, d = canvas(w, h)
        if c is not None:
            cw2 = cw or min(w - 2, 8)
            x0, yc = (w - cw2) / 2, h / 2
            line(d, [(x0, yc - cw2 / 4), (x0 + cw2 / 2, yc + cw2 / 4), (x0 + cw2, yc - cw2 / 4)], c, 1.0)
        out.append(finish(im, w, h))
    return strip(out)


def triangle(d, w, h, direction, color, size):
    cx, cy = w / 2, h / 2
    a, b = size / 2, size / 4
    if direction == "up":
        pts = [(cx - a, cy + b), (cx + a, cy + b), (cx, cy - b)]
    elif direction == "down":
        pts = [(cx - a, cy - b), (cx + a, cy - b), (cx, cy + b)]
    elif direction == "left":
        pts = [(cx + b, cy - a), (cx + b, cy + a), (cx - b, cy)]
    else:
        pts = [(cx - b, cy - a), (cx - b, cy + a), (cx + b, cy)]
    poly(d, pts, color)


def scroll_arrows_bg(w, h):
    # 20 states: up/down/left/right x (normal, hot, pressed, disabled), then 4 "hover"
    cols = [(240, 240, 240), (218, 218, 218), (96, 96, 96), (240, 240, 240)]
    out = []
    for _ in range(4):
        for c in cols:
            out.append(np.full((h, w, 4), (*c, 255), np.uint8))
    for _ in range(4):
        out.append(np.full((h, w, 4), (240, 240, 240, 255), np.uint8))
    return strip(out)


def scroll_glyphs(w, h):
    cols = [(96, 96, 96), (0, 0, 0), (255, 255, 255), (191, 191, 191)]
    out = []
    dirs = ["up", "down", "left", "right"]
    for dname in dirs:
        for c in cols:
            im, d = canvas(w, h)
            triangle(d, w, h, dname, c, w * 0.55)
            out.append(finish(im, w, h))
    for dname in dirs:
        im, d = canvas(w, h)
        triangle(d, w, h, dname, (96, 96, 96), w * 0.55)
        out.append(finish(im, w, h))
    return strip(out)


def scroll_thumb(w, h, vertical):
    cols = [(205, 205, 205), (166, 166, 166), (96, 96, 96), (240, 240, 240), (205, 205, 205)]
    out = []
    for c in cols:
        a = np.full((h, w, 4), (240, 240, 240, 255), np.uint8)
        if vertical:
            a[:, 1:w - 1] = (*c, 255)
        else:
            a[1:h - 1, :] = (*c, 255)
        out.append(a)
    return strip(out)


def flat(w, h, count, color):
    return np.full((h * count, w, 4), (*color, 255), np.uint8)


def tab_items(w, h):
    states = [((240, 240, 240), (217, 217, 217)), ((216, 234, 249), (126, 180, 234)),
              (WHITE, (217, 217, 217)), ((240, 240, 240), (217, 217, 217)), (WHITE, (217, 217, 217))]
    out = []
    for fill, border in states:
        a = np.zeros((h, w, 4), np.uint8)
        a[:, :] = (*fill, 255)
        a[0, :] = (*border, 255)
        a[:, 0] = (*border, 255)
        a[:, w - 1] = (*border, 255)
        out.append(a)
    return strip(out)


def header_items(w, h):
    base = [(WHITE, (229, 229, 229)), ((217, 235, 249), (188, 220, 244)), ((188, 220, 244), (188, 220, 244))]
    out = []
    for _ in range(4):
        for fill, sep in base:
            a = np.zeros((h, w, 4), np.uint8)
            a[:, :] = (*fill, 255)
            a[:, w - 1] = (*sep, 255)
            out.append(a)
    return strip(out)


def trackbar_thumb(w, h, shape):
    # states: normal, hot, pressed, focused, disabled
    cols = [(0, 122, 217), (23, 23, 23), (204, 204, 204), (0, 122, 217), (204, 204, 204)]
    out = []
    for c in cols:
        im, d = canvas(w, h)
        if shape == "rect":
            rrect(d, 0, 0, w, h, 0, fill=c)
        else:
            p = w / 2
            if shape == "down":
                pts = [(0, 0), (w, 0), (w, h - p), (w / 2, h), (0, h - p)]
            elif shape == "up":
                pts = [(w / 2, 0), (w, p), (w, h), (0, h), (0, p)]
            elif shape == "left":
                p = h / 2
                pts = [(0, h / 2), (p, 0), (w, 0), (w, h), (p, h)]
            else:
                p = h / 2
                pts = [(0, 0), (w - p, 0), (w, h / 2), (w - p, h), (0, h)]
            poly(d, pts, c)
        out.append(finish(im, w, h))
    return strip(out)


# ------------------------------------------------------------------ ini editing
def set_key(ini, section, key, value):
    pat = re.compile(r"(^\[" + re.escape(section) + r"\]\s*$)(.*?)(?=^\[|\Z)", re.S | re.M | re.I)
    m = pat.search(ini)
    if not m:
        return ini + f"\n[{section}]\n{key} = {value}\n"
    body = m.group(2)
    kp = re.compile(r"^" + re.escape(key) + r"\s*=.*$", re.M | re.I)
    if kp.search(body):
        body = kp.sub(f"{key} = {value}", body)
    else:
        body = body.rstrip("\n") + f"\n{key} = {value}\n"
    return ini[:m.start(2)] + body + ini[m.end(2):]


def build(out):
    th = msstyles.read(msstyles.system_light_theme())
    ini = th.ini.replace("\r\n", "\n")
    for k, v in {**SYSCOLORS, **METRICS}.items():
        ini = set_key(ini, "SysMetrics", k, v)
    ini = set_key(ini, "SysMetrics", "FlatMenus", "true")
    for k, v in {"EdgeLightColor": "227 227 227", "EdgeHighLightColor": "255 255 255",
                 "EdgeShadowColor": "160 160 160", "EdgeDkShadowColor": "105 105 105",
                 "EdgeFillColor": "240 240 240"}.items():
        ini = set_key(ini, "Globals", k, v)

    # push buttons (Windows 11)
    w, h = 22, 23
    th.set_bmp("blue_button.bmp", button_like(w, h, BUTTON_STATES))
    ini = set_key(ini, "Button.Pushbutton", "SizingMargins", "5, 5, 5, 5")
    ini = set_key(ini, "Button.Pushbutton", "Transparent", "True")
    ini = set_key(ini, "Button.Pushbutton(Pressed)", "TextColor", "0 0 0")
    ini = set_key(ini, "Button.Pushbutton(Disabled)", "TextColor", "160 160 160")

    # drop-down list (CBS_DROPDOWNLIST) looks like a Windows 11 button
    w, h = tiles_for(th, "blue_combobox_readonly.bmp", 4)
    th.set_bmp("blue_combobox_readonly.bmp", button_like(w, h, BUTTON_STATES[:4], radius=3))
    ini = set_key(ini, "ComboBox.ReadOnly", "SizingMargins", "3, 3, 3, 3")
    for name in ("blue_combobox_dropdownbutton.bmp", "blue_combobox_dropdownbutton_left.bmp",
                 "blue_combobox_dropdownbutton_right.bmp"):
        w, h = tiles_for(th, name, 4)
        th.set_bmp(name, button_like(w, h, [(None, None, 0), ((229, 241, 251), (0, 120, 215), 1),
                                            ((204, 228, 247), (0, 84, 153), 1), (None, None, 0)], radius=0))
    for key in list(th.bitmaps):
        if re.match(r"BLUE_COMBOBOX_DROPDOWNBUTTON(_LEFT|_RIGHT)?_GLYPH_\d+PX_BMP", key):
            w, h = th.bitmaps[key][0].shape[1], th.bitmaps[key][0].shape[0] // 4
            th.bitmaps[key] = [chevron_down(w, h, [(96, 96, 96), (0, 0, 0), (0, 0, 0), (191, 191, 191)]), 32]

    # edit and combo borders: normal, hot, focused, disabled
    edit_cols = [(122, 122, 122), (23, 23, 23), ACCENT, DIS]
    for name in ("blue_edit_border_noscroll.bmp", "blue_edit_border_hscroll.bmp", "blue_edit_border_vscroll.bmp",
                 "blue_edit_border_hvscroll.bmp", "blue_combobox_border.bmp"):
        w, h = tiles_for(th, name, 4)
        th.set_bmp(name, border_states(w, h, edit_cols))

    # check boxes and radio buttons, every DPI size
    for key in list(th.bitmaps):
        m = re.match(r"BLUE_CHECKBOX_(\d+)PX_BMP", key)
        if m:
            th.bitmaps[key] = [checkbox(int(m.group(1))), 32]
        m = re.match(r"BLUE_RADIOBUTTON_(\d+)PX_BMP", key)
        if m:
            th.bitmaps[key] = [radio(int(m.group(1))), 32]

    # group box
    w, h = th.bmp("blue_groupbox.bmp").shape[1], th.bmp("blue_groupbox.bmp").shape[0]
    a = np.zeros((h, w, 4), np.uint8)
    a[0, :] = a[-1, :] = a[:, 0] = a[:, -1] = (220, 220, 220, 255)
    th.set_bmp("blue_groupbox.bmp", a)

    # progress bar (green Windows 10/11 bar)
    ini = set_key(ini, "Progress", "FillColor", "230 230 230")
    ini = set_key(ini, "Progress", "BorderColor", "188 188 188")
    ini = set_key(ini, "Progress.Bar", "FillColor", "230 230 230")
    for part in ("Progress.Fill", "Progress.FillVert", "Progress.Chunk", "Progress.ChunkVert"):
        ini = set_key(ini, part, "FillColor", "6 176 37")
    ini = set_key(ini, "Progress.BarVert", "FillColor", "230 230 230")
    ini = set_key(ini, "Progress.Fill(Error)", "FillColor", "218 38 38")
    ini = set_key(ini, "Progress.Fill(Paused)", "FillColor", "218 203 38")

    # scroll bars
    w, h = tiles_for(th, "blue_scrollbar_arrows.bmp", 20)
    th.set_bmp("blue_scrollbar_arrows.bmp", scroll_arrows_bg(w, h))
    for key in list(th.bitmaps):
        if re.match(r"BLUE_SCROLLBAR_ARROW_GLYPHS_\d+PX_BMP", key):
            a = th.bitmaps[key][0]
            th.bitmaps[key] = [scroll_glyphs(a.shape[1], a.shape[0] // 20), 32]
        if re.match(r"BLUE_SCROLLBAR_GRIPPER_", key):
            th.bitmaps[key] = [np.zeros_like(th.bitmaps[key][0]), 32]
    w, h = tiles_for(th, "blue_scrollbar_thumb_vertical.bmp", 5)
    th.set_bmp("blue_scrollbar_thumb_vertical.bmp", scroll_thumb(w, h, True))
    ini = set_key(ini, "ScrollBar.ThumbBtnVert", "SizingMargins", "2, 2, 2, 2")
    w, h = tiles_for(th, "blue_scrollbar_thumb_horizontal.bmp", 5)
    th.set_bmp("blue_scrollbar_thumb_horizontal.bmp", scroll_thumb(w, h, False))
    ini = set_key(ini, "ScrollBar.ThumbBtnHorz", "SizingMargins", "2, 2, 2, 2")
    for name in ("blue_scrollbar_lower_track_vertical.bmp", "blue_scrollbar_upper_track_vertical.bmp",
                 "blue_scrollbar_lower_track_horizontal.bmp", "blue_scrollbar_upper_track_horizontal.bmp"):
        w, h = tiles_for(th, name, 5)
        th.set_bmp(name, flat(w, h, 5, (240, 240, 240)), 24)

    # tabs
    for name in ("blue_tab_item.bmp", "blue_tab_item_left.bmp", "blue_tab_item_right.bmp"):
        w, h = tiles_for(th, name, 5)
        th.set_bmp(name, tab_items(w, h), 24)
    w, h = th.bmp("blue_tab_pane_edge.bmp").shape[1], th.bmp("blue_tab_pane_edge.bmp").shape[0]
    a = np.full((h, w, 4), 255, np.uint8)
    a[0, :] = a[-1, :] = a[:, 0] = a[:, -1] = (217, 217, 217, 255)
    th.set_bmp("blue_tab_pane_edge.bmp", a, 24)
    a = th.bmp("blue_tab_background.bmp")
    th.set_bmp("blue_tab_background.bmp", np.full_like(a, 255), 24)

    # list view header
    w, h = tiles_for(th, "blue_header_item.bmp", 12)
    th.set_bmp("blue_header_item.bmp", header_items(w, h), 24)
    a = th.bmp("blue_header.bmp")
    th.set_bmp("blue_header.bmp", np.full_like(a, 255), 24)

    # trackbar
    a = th.bmp("blue_trackbar_slider_track.bmp")
    t = np.full_like(a, 255)
    t[:, :] = (231, 234, 234, 255)
    t[0, :] = t[-1, :] = t[:, 0] = t[:, -1] = (214, 214, 214, 255)
    th.set_bmp("blue_trackbar_slider_track.bmp", t, 24)
    for key in list(th.bitmaps):
        m = re.match(r"BLUE_TRACKBAR_THUMB_(DOWN|UP|LEFT|RIGHT)_\d+PX_BMP", key)
        if m:
            a = th.bitmaps[key][0]
            th.bitmaps[key] = [trackbar_thumb(a.shape[1], a.shape[0] // 5, m.group(1).lower()), 32]
    for name in ("blue_trackbar_thumb_horizontal.bmp", "blue_trackbar_thumb_vertical.bmp"):
        w, h = tiles_for(th, name, 5)
        th.set_bmp(name, trackbar_thumb(w, h, "rect"), 32)

    # tooltip
    w, h = th.bmp("blue_tooltip_standard.bmp").shape[1], th.bmp("blue_tooltip_standard.bmp").shape[0]
    th.set_bmp("blue_tooltip_standard.bmp", border_states(w, h, [(118, 118, 118)]), 32)
    ini = set_key(ini, "Tooltip.Standard", "TextColor", "87 87 87")
    ini = set_key(ini, "Tooltip.Standard", "Font", f"{FONT}, -12")

    # menu bar background: Windows 10/11 draw it white in themed apps
    a = th.bmp("blue_menu_bar_background.bmp")
    th.set_bmp("blue_menu_bar_background.bmp", np.full_like(a, 255), 24)

    th.ini = ini
    th.save(out, display_name="cwt Windows 11")


if __name__ == "__main__":
    build(sys.argv[1])
    print(f"ok: {sys.argv[1]}")
