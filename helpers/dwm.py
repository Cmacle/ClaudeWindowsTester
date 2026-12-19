# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Cmacle and contributors
"""Windows 11 DWM emulation for cwt screenshots.

Wine draws window frames itself, in a classic style. Real Windows 11 has DWM draw the
frame: a light title bar with 46 px caption buttons, a 1 px border, 8 px rounded corners and
a soft shadow inside the invisible 7 px resize border, and the desktop wallpaper behind it
all. compose() repaints a raw Xvfb screenshot that way. Every pixel stays where it was, so
screenshot coordinates remain Win32 screen coordinates, and the client areas (everything
the app draws itself) are copied unchanged.

Only screenshots are changed; the running apps see normal Wine windows with Windows 11
metrics (cwt sets AdjustWindowRect to -8/-31/+8/+8, as on Windows 11).
"""
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

WS_CAPTION, WS_SYSMENU, WS_THICKFRAME = 0x00C00000, 0x00080000, 0x00040000
WS_MINIMIZEBOX, WS_MAXIMIZEBOX, WS_CHILD = 0x00020000, 0x00010000, 0x40000000
WS_EX_TOOLWINDOW, WS_EX_DLGMODALFRAME = 0x80, 0x1

RADIUS = 8                # Windows 11 window corner radius at 96 dpi (metrics come from set_metrics)
SS = 4                    # supersampling for glyphs and corners

ACTIVE_BG, INACTIVE_BG = (255, 255, 255), (243, 243, 243)
ACTIVE_TEXT, INACTIVE_TEXT = (0, 0, 0), (150, 150, 150)
CLOSE_HOT = (196, 43, 28)
MENUBAR_BG = (255, 255, 255)
# Wine draws a thick frame as SM_CXFRAME border + caption + menu and leaves the padded border
# unpainted below the menu; Windows puts the whole 8 px frame above the caption. So Wine's menu
# bar sits (frame width - SM_CXFRAME) pixels higher than on Windows; compose() moves it down.
HOT_ALPHA = 0.09

_font_cache = {}


def _font(size=12):
    if size not in _font_cache:
        cands = [Path.home() / ".cwt/prefix/drive_c/windows/Fonts/segoeui.ttf",
                 Path("/usr/share/fonts/truetype/open-sans/OpenSans-Regular.ttf"),
                 Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")]
        for c in cands:
            if c.exists():
                _font_cache[size] = ImageFont.truetype(str(c), size)
                break
        else:
            _font_cache[size] = ImageFont.load_default()
    return _font_cache[size]


# ------------------------------------------------------------------ wallpaper
def wallpaper(w, h, cache_dir=None):
    """An abstract blue 'bloom' in the spirit of the Windows 11 default (original art)."""
    if cache_dir:
        p = Path(cache_dir) / f"wallpaper-{w}x{h}-v1.png"
        if p.exists():
            return np.array(Image.open(p).convert("RGB"))
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    t = np.clip((xx / w) * 0.45 + (1 - yy / h) * 0.55, 0, 1)[..., None]
    c0, c1 = np.array([8, 28, 74], np.float32), np.array([58, 128, 204], np.float32)
    base = c0 * (1 - t) + c1 * t
    img = Image.fromarray(base.astype(np.uint8), "RGB").convert("RGBA")
    cx, cy, R = w * 0.56, h * 0.66, min(w, h) * 0.42
    petals = [(-62, (150, 205, 255), 0.55), (-24, (95, 165, 255), 0.6), (14, (60, 130, 240), 0.6),
              (52, (120, 185, 255), 0.5), (-100, (70, 120, 220), 0.45), (90, (40, 95, 210), 0.5)]
    for ang, col, a in petals:
        layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        pw, ph = R * 0.55, R * 1.05
        d.ellipse([cx - pw / 2, cy - ph, cx + pw / 2, cy], fill=(*col, int(255 * a)))
        layer = layer.rotate(ang, center=(cx, cy), resample=Image.BICUBIC)
        layer = layer.filter(ImageFilter.GaussianBlur(max(2, min(w, h) / 90)))
        img = Image.alpha_composite(img, layer)
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse([cx - R * 0.35, cy - R * 0.3, cx + R * 0.35, cy + R * 0.2],
                                 fill=(200, 230, 255, 110))
    img = Image.alpha_composite(img, glow.filter(ImageFilter.GaussianBlur(min(w, h) / 25)))
    arr = np.array(img.convert("RGB"))
    if cache_dir:
        Path(cache_dir).mkdir(parents=True, exist_ok=True)
        Image.fromarray(arr).save(p)
    return arr


# ------------------------------------------------------------------ helpers
def rounded_mask(w, h, r):
    if w <= 0 or h <= 0:
        return np.zeros((max(h, 0), max(w, 0)), np.float32)
    if r <= 0:
        return np.ones((h, w), np.float32)
    im = Image.new("L", (w * SS, h * SS), 0)
    ImageDraw.Draw(im).rounded_rectangle([0, 0, w * SS - 1, h * SS - 1], radius=r * SS, fill=255)
    return np.asarray(im.resize((w, h), Image.BOX), np.float32) / 255.0


def fill_unknown(img, known, iters=10):
    """Extend known pixels into unknown ones (4-neighbour average), a few pixels deep."""
    img = img.astype(np.float32)
    k = known.copy()
    for _ in range(iters):
        if k.all():
            break
        acc = np.zeros_like(img)
        cnt = np.zeros(k.shape, np.float32)
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            ks = np.roll(k, (dy, dx), (0, 1))
            acc += np.roll(img, (dy, dx), (0, 1)) * ks[..., None]
            cnt += ks
        new = (~k) & (cnt > 0)
        img[new] = acc[new] / cnt[new][:, None]
        k = k | new
    return img


def glyph(kind, size, color, scale=1.0):
    """10x10 Segoe-Fluent-like caption glyph drawn with antialiasing; returns RGBA patch."""
    s = size * SS
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    lw = max(1, int(round(1.0 * SS * scale)))
    o = SS * 0.5
    g = 10 * scale * SS
    x0 = (s - g) / 2
    y0 = (s - g) / 2
    c = (*color, 255)
    if kind == "min":
        y = y0 + g / 2
        d.line([(x0, y), (x0 + g, y)], fill=c, width=lw)
    elif kind == "max":
        d.rounded_rectangle([x0 + o, y0 + o, x0 + g - o, y0 + g - o], radius=SS * 1.2 * scale, outline=c, width=lw)
    elif kind == "restore":
        b = g * 0.8
        d.rounded_rectangle([x0 + o, y0 + g - b + o, x0 + b - o, y0 + g - o], radius=SS * scale, outline=c, width=lw)
        d.line([(x0 + g - b, y0 + o), (x0 + g - o - SS, y0 + o)], fill=c, width=lw)
        d.line([(x0 + g - o, y0 + SS), (x0 + g - o, y0 + b - SS)], fill=c, width=lw)
        d.arc([x0 + g - o - 2 * SS, y0 + o, x0 + g - o, y0 + o + 2 * SS], 270, 360, fill=c, width=lw)
    elif kind == "close":
        d.line([(x0, y0), (x0 + g, y0 + g)], fill=c, width=lw)
        d.line([(x0 + g, y0), (x0, y0 + g)], fill=c, width=lw)
    return np.asarray(im.resize((size, size), Image.LANCZOS), np.float32) / 255.0


def blend(dst, patch_rgba, x, y):
    """Alpha-blend a float RGBA patch (0..1) onto uint8/float RGB dst at x,y (clipped)."""
    ph, pw = patch_rgba.shape[:2]
    H, W = dst.shape[:2]
    x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + pw), min(H, y + ph)
    if x0 >= x1 or y0 >= y1:
        return
    p = patch_rgba[y0 - y:y1 - y, x0 - x:x1 - x]
    a = p[..., 3:4]
    dst[y0:y1, x0:x1] = dst[y0:y1, x0:x1] * (1 - a) + p[..., :3] * 255.0 * a


def fill_rect(dst, x0, y0, x1, y1, color, alpha=1.0):
    H, W = dst.shape[:2]
    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(W, x1), min(H, y1)
    if x0 < x1 and y0 < y1:
        dst[y0:y1, x0:x1] = dst[y0:y1, x0:x1] * (1 - alpha) + np.array(color, np.float32) * alpha


def draw_text(dst, text, x, y, color, max_w, size=12):
    if not text or max_w <= 4:
        return
    font = _font(size)
    while text and font.getlength(text) > max_w:
        text = text[:-2] + "…" if len(text) > 2 else ""
        if text.endswith("……"):
            text = text[:-1]
    if not text:
        return
    asc, desc = font.getmetrics()
    w = int(font.getlength(text)) + 4
    h = asc + desc + 2
    im = Image.new("L", (w, h), 0)
    ImageDraw.Draw(im).text((1, 1), text, font=font, fill=255)
    a = np.asarray(im, np.float32)[..., None] / 255.0
    patch = np.concatenate([np.broadcast_to(np.array(color, np.float32) / 255.0, a.shape[:2] + (3,)), a], 2)
    blend(dst, patch, x - 1, y - 1)


# ------------------------------------------------------------------ classification
def fx_of(w):
    return max(0, w["cx"] - w["x"])


def colorref(v):
    return (v & 0xFF, (v >> 8) & 0xFF, (v >> 16) & 0xFF)


def frame_style(w, wall_avg=None):
    """Caption/text/border colours and corner radius for a window, honouring the
    DwmSetWindowAttribute values recorded by cwt's dwmapi shim."""
    d = w.get("dwm", {})
    active = w["foreground"]
    dark = bool(d.get(20, 0))
    if dark:
        bg = (32, 32, 32) if active else (43, 43, 43)
        text = (255, 255, 255) if active else (160, 160, 160)
        border = ((77, 77, 77), 1.0) if active else ((60, 60, 60), 1.0)
    else:
        bg = ACTIVE_BG if active else INACTIVE_BG
        text = ACTIVE_TEXT if active else INACTIVE_TEXT
        border = None   # translucent dark default
    backdrop = d.get(38, 0)
    if backdrop in (2, 3, 4) and wall_avg is not None and 35 not in d:
        # Mica / acrylic: the caption picks up a little of the wallpaper behind the window
        k = 0.10 if not dark else 0.06
        bg = tuple(int(round(b * (1 - k) + a * k)) for b, a in zip(bg, wall_avg))
    if 35 in d and d[35] not in (0xFFFFFFFF, 0xFFFFFFFE):
        bg = colorref(d[35])
    if 36 in d and d[36] != 0xFFFFFFFF:
        text = colorref(d[36])
    if 34 in d:
        if d[34] == 0xFFFFFFFE:
            border = "none"
        elif d[34] != 0xFFFFFFFF:
            border = (colorref(d[34]), 1.0)
    corner = d.get(33, 0)
    radius = {1: 0, 3: 4}.get(corner, RADIUS)
    return bg, text, border, radius


def is_decorated(w):
    return ((w["style"] & WS_CAPTION) == WS_CAPTION and not (w["style"] & WS_CHILD)
            and not w["iconic"] and w["w"] > 0 and w["h"] > 0)


METRICS = {"cycaption": 23, "cxsize": 46, "cysmcaption": 23, "cxsmsize": 22, "cxframe": 4, "dpi": 96}


def set_metrics(m):
    METRICS.update({k: v for k, v in m.items() if v})


def px(v):
    """Scale a 96-dpi length to the session DPI."""
    return int(round(v * METRICS["dpi"] / 96.0))


def frame_geometry(w):
    """Visible rect, caption band, and buttons for a decorated window (screen coords)."""
    fx = max(0, w["cx"] - w["x"])
    zoomed = w["zoomed"]
    if zoomed:
        vis = (w["cx"], w["y"] + fx, w["cx"] + w["cw"], w["cy"] + w["ch"])
        cap_top = vis[1]
    else:
        b = 1 if fx >= 1 else 0
        vis = (w["cx"] - b, w["y"], w["cx"] + w["cw"] + b, w["cy"] + w["ch"] + b)
        cap_top = vis[1] + b
    tool = bool(w["exstyle"] & WS_EX_TOOLWINDOW)
    cap_bottom = min(w["cy"], w["y"] + fx + (METRICS["cysmcaption"] if tool else METRICS["cycaption"]))
    buttons = []
    if w["style"] & WS_SYSMENU:
        bw = METRICS["cxsmsize"] if tool else METRICS["cxsize"]
        right = w["cx"] + w["cw"]
        buttons.append(("close", right - bw, right, True))
        if not tool and w["style"] & (WS_MINIMIZEBOX | WS_MAXIMIZEBOX):
            right -= bw
            buttons.append(("restore" if zoomed else "max", right - bw, right, bool(w["style"] & WS_MAXIMIZEBOX)))
            right -= bw
            buttons.append(("min", right - bw, right, bool(w["style"] & WS_MINIMIZEBOX)))
    return vis, cap_top, cap_bottom, buttons, zoomed


# ------------------------------------------------------------------ main
def load_taskbar(path):
    """Pixels the cwt taskbar exported on its last paint, as HxWx3 float, or None."""
    try:
        data = Path(path).read_bytes()
        w, h = np.frombuffer(data[:8], np.int32)
        px = np.frombuffer(data[8:8 + w * h * 4], np.uint8).reshape(h, w, 4)
        return px[..., [2, 1, 0]].astype(np.float32)
    except Exception:
        return None


MENU_BG = (249, 249, 249)
MENU_HOT = (234, 234, 234)


def win11_menu(region):
    """Recolour a Wine popup menu like Windows 11: #F9F9F9 background and a light grey
    highlight with dark text instead of white-on-blue."""
    r = region
    gray = np.all(np.abs(r - 240) < 0.5, axis=2)
    r[gray] = MENU_BG
    hl = np.all(np.abs(r - np.array([0, 120, 215], np.float32)) < 1.5, axis=2)
    rows = np.where(hl.sum(1) > 8)[0]
    if rows.size:
        cols = np.where(hl[rows].any(0))[0]
        y0, y1, x0, x1 = rows.min(), rows.max() + 1, cols.min(), cols.max() + 1
        band = r[y0:y1, x0:x1]
        # position of each pixel on the blue->white line (antialiased white text)
        t = np.clip((band[..., 0] / 255.0 + (band[..., 1] - 120) / 135.0) / 2.0, 0, 1)[..., None]
        on_line = np.abs(band[..., 0] / 255.0 - (band[..., 2] - 215) / 40.0) < 0.25
        new = np.array(MENU_HOT, np.float32) * (1 - t) + np.array([0, 0, 0], np.float32) * t
        band[on_line] = new[on_line]
        r[y0:y1, x0:x1] = band
    return r


def compose(raw, windows, icons_dir=None, mouse=None, wall=None, taskbar_px=None):
    """raw: HxWx3 uint8 screenshot. windows: winlist dicts, topmost first (visible only)."""
    H, W = raw.shape[:2]
    out = (wall if wall is not None else np.zeros_like(raw)).astype(np.float32).copy()
    raw_f = raw.astype(np.float32)
    wins = [w for w in windows if w["visible"] and not w["iconic"] and w["w"] > 0 and w["h"] > 0
            and w["class"] not in ("Progman", "Shell_TrayWnd")]
    # full rect union of windows above each window
    above = []
    acc = np.zeros((H, W), bool)
    for w in wins:
        above.append(acc.copy())
        x0, y0 = max(0, w["x"]), max(0, w["y"])
        x1, y1 = min(W, w["x"] + w["w"]), min(H, w["y"] + w["h"])
        if x0 < x1 and y0 < y1:
            acc[y0:y1, x0:x1] = True
    # window under the mouse, for caption-button hover
    hover_hwnd = None
    if mouse:
        for w in wins:
            if w["x"] <= mouse[0] < w["x"] + w["w"] and w["y"] <= mouse[1] < w["y"] + w["h"]:
                hover_hwnd = w["hwnd"]
                break

    for idx in range(len(wins) - 1, -1, -1):
        w = wins[idx]
        cover = above[idx]
        deco = is_decorated(w)
        menu = w["class"] == "#32768"
        if deco:
            vis, cap_top, cap_bottom, buttons, zoomed = frame_geometry(w)
            wa = None
            if wall is not None:
                y0c, y1c = max(0, vis[1]), min(H, vis[3])
                x0c, x1c = max(0, vis[0]), min(W, vis[2])
                if y0c < y1c and x0c < x1c:
                    wa = wall[y0c:y1c:8, x0c:x1c:8].reshape(-1, 3).mean(0)
            cap_bg, cap_text, border_style, rad = frame_style(w, wa)
            radius = 0 if zoomed else px(rad)
        else:
            vis = (w["x"], w["y"], w["x"] + w["w"], w["y"] + w["h"])
            radius = px(RADIUS) if menu else 0
            zoomed = False
        vx0, vy0, vx1, vy1 = vis
        cx0, cy0, cx1, cy1 = max(0, vx0), max(0, vy0), min(W, vx1), min(H, vy1)
        if cx0 >= cx1 or cy0 >= cy1:
            continue
        active = w["foreground"]

        # shadow
        if (deco and not zoomed) or menu:
            layers = ([(8, 16, 0.30), (1, 2.5, 0.14)] if active else [(4, 10, 0.17), (1, 1.5, 0.10)]) \
                if deco else [(3, 6, 0.18), (1, 1.5, 0.08)]
            layers = [(px(o), b * METRICS["dpi"] / 96.0, al) for o, b, al in layers]
            pad = px(48)
            sx0, sy0, sx1, sy1 = vx0 - pad, vy0 - pad, vx1 + pad, vy1 + pad
            for off, blur, alpha in layers:
                m = Image.new("L", (sx1 - sx0, sy1 - sy0), 0)
                ImageDraw.Draw(m).rounded_rectangle([pad, pad + off, pad + (vx1 - vx0) - 1, pad + off + (vy1 - vy0) - 1],
                                                    radius=max(radius, 1), fill=255)
                a = np.asarray(m.filter(ImageFilter.GaussianBlur(blur)), np.float32) / 255.0 * alpha
                tx0, ty0, tx1, ty1 = max(0, sx0), max(0, sy0), min(W, sx1), min(H, sy1)
                if tx0 < tx1 and ty0 < ty1:
                    aa = a[ty0 - sy0:ty1 - sy0, tx0 - sx0:tx1 - sx0, None]
                    out[ty0:ty1, tx0:tx1] *= (1 - aa)

        # window pixels: raw, with pixels hidden under higher windows extended from neighbours
        region = raw_f[cy0:cy1, cx0:cx1].copy()
        if w["class"] == "CwtTaskbar" and taskbar_px is not None and taskbar_px.shape[:2] == (vy1 - vy0, vx1 - vx0):
            region = taskbar_px[cy0 - vy0:cy1 - vy0, cx0 - vx0:cx1 - vx0].copy()
        hid = cover[cy0:cy1, cx0:cx1]
        if hid.any():
            region = fill_unknown(region, ~hid)

        if menu:
            region = win11_menu(region)
        if deco:
            bg = cap_bg
            ty = cap_top - cy0
            by = cap_bottom - cy0
            if by > ty:
                region[max(0, ty):max(0, by), :] = bg
                band_h = cap_bottom - cap_top
                # icon
                ix = vx0 + px(8)
                isz = px(16)
                tool = bool(w["exstyle"] & WS_EX_TOOLWINDOW)
                has_icon = (w["style"] & WS_SYSMENU) and not tool and not (w["exstyle"] & WS_EX_DLGMODALFRAME)
                tx = vx0 + px(10)
                if has_icon and icons_dir:
                    f = Path(icons_dir) / f"{w['hwnd']}.rgba"
                    if f.exists():
                        ic = np.fromfile(f, np.uint8).reshape(16, 16, 4)
                        if isz != 16:
                            ic = np.asarray(Image.fromarray(ic, "RGBA").resize((isz, isz), Image.LANCZOS))
                        ic = ic.astype(np.float32) / 255.0
                        blend(region, ic, ix - cx0, cap_top + (band_h - isz) // 2 - cy0)
                        tx = ix + isz + px(8)
                elif has_icon:
                    tx = vx0 + px(32)
                btn_left = min([b[1] for b in buttons], default=vx1)
                fs = px(12)
                asc, desc = _font(fs).getmetrics()
                draw_text(region, w["title"], tx - cx0, cap_top + (band_h - (asc + desc)) // 2 - cy0,
                          cap_text, btn_left - tx - px(8), size=fs)
                # caption buttons
                for kind, bx0, bx1, enabled in buttons:
                    hot = (enabled and mouse and hover_hwnd == w["hwnd"] and bx0 <= mouse[0] < bx1
                           and cap_top <= mouse[1] < cap_bottom)
                    gcol = cap_text
                    if not enabled:
                        gcol = tuple(int(c * 0.4 + b * 0.6) for c, b in zip(cap_text, bg))
                    if hot and kind == "close":
                        fill_rect(region, bx0 - cx0, ty, bx1 - cx0, by, CLOSE_HOT)
                        gcol = (255, 255, 255)
                    elif hot:
                        lum = sum(bg) / 3
                        fill_rect(region, bx0 - cx0, ty, bx1 - cx0, by, (255, 255, 255) if lum < 128 else (0, 0, 0),
                                  HOT_ALPHA * (1.3 if lum < 128 else 1.0))
                    gs = px(16)
                    g = glyph(kind, gs, gcol, scale=METRICS["dpi"] / 96.0)
                    blend(region, g, (bx0 + bx1) // 2 - gs // 2 - cx0, cap_top + (band_h - gs) // 2 - cy0)
            # menu bar: white band, Wine's items moved to where Windows draws them
            mh = w["cy"] - cap_bottom
            if mh > 0:
                pad = max(0, fx_of(w) - METRICS["cxframe"]) if w["style"] & WS_THICKFRAME else 0
                my0 = cap_bottom - cy0
                region[my0:my0 + mh, :] = MENUBAR_BG
                sy0 = cap_bottom - pad
                src = raw_f[max(0, sy0):max(0, sy0 + mh), cx0:cx1].copy()
                if src.shape[0] == mh:
                    src = win11_menu(src)
                    src[np.all(np.abs(src - np.array(MENU_BG, np.float32)) < 0.5, axis=2)] = 240
                    # keep Wine's item pixels, drop its grey menu background
                    keep = ~np.all(np.abs(src - 240) < 1.5, axis=2)
                    keep &= ~cover[max(0, sy0):max(0, sy0 + mh), cx0:cx1]   # not under a higher window
                    dst = region[my0:my0 + mh]
                    dst[keep] = src[keep]
                    # menu bar spans the client width only (frame border columns stay frame)
            # 1 px border (inside the visible rect)
            if not zoomed:
                bm = rounded_mask(vx1 - vx0, vy1 - vy0, radius)
                inner = np.zeros_like(bm)
                inner[1:-1, 1:-1] = rounded_mask(vx1 - vx0 - 2, vy1 - vy0 - 2, max(0, radius - 1))
                ring = np.clip(bm - inner, 0, 1)[cy0 - vy0:cy1 - vy0, cx0 - vx0:cx1 - vx0, None]
                if border_style == "none":
                    pass
                elif border_style is None:
                    ba = 0.32 if active else 0.20
                    base = np.array(bg, np.float32)
                    region = region * (1 - ring) + base * ring * (1 - ba)
                else:
                    region = region * (1 - ring) + np.array(border_style[0], np.float32) * ring

        # paste with rounded corners
        m = rounded_mask(vx1 - vx0, vy1 - vy0, radius)[cy0 - vy0:cy1 - vy0, cx0 - vx0:cx1 - vx0, None]
        out[cy0:cy1, cx0:cx1] = out[cy0:cy1, cx0:cx1] * (1 - m) + region * m

    return np.clip(out + 0.5, 0, 255).astype(np.uint8)
