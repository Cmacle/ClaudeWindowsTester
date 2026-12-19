# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Cmacle and contributors
"""Registry settings that give a Wine prefix Windows 11's system colours, fonts and metrics.

reg_text(theme_path) returns a .reg file (UTF-16, for `wine regedit /S`) that:
  - sets HKCU\\Control Panel\\Colors to the real Windows 10/11 GetSysColor() defaults
  - sets HKCU\\Control Panel\\Desktop\\WindowMetrics so AdjustWindowRect and
    GetSystemMetrics match Windows 11 at 96 dpi (frame 8 px, caption 23 px, menu 20 px,
    Segoe UI 9 pt fonts)
  - activates the cwt11 visual style
"""
import struct

COLORS = {
    "ActiveBorder": "180 180 180", "ActiveTitle": "153 180 209", "AppWorkSpace": "171 171 171",
    "Background": "0 0 0", "ButtonAlternateFace": "0 0 0", "ButtonDkShadow": "105 105 105",
    "ButtonFace": "240 240 240", "ButtonHilight": "255 255 255", "ButtonLight": "227 227 227",
    "ButtonShadow": "160 160 160", "ButtonText": "0 0 0", "GradientActiveTitle": "185 209 234",
    "GradientInactiveTitle": "215 228 242", "GrayText": "109 109 109", "Hilight": "0 120 215",
    "HilightText": "255 255 255", "HotTrackingColor": "0 102 204", "InactiveBorder": "244 247 252",
    "InactiveTitle": "191 205 219", "InactiveTitleText": "0 0 0", "InfoText": "0 0 0",
    "InfoWindow": "255 255 225", "Menu": "240 240 240", "MenuBar": "240 240 240",
    "MenuHilight": "0 120 215", "MenuText": "0 0 0", "Scrollbar": "200 200 200",
    "TitleText": "0 0 0", "Window": "255 255 255", "WindowFrame": "100 100 100", "WindowText": "0 0 0",
}


def twips(px):
    return str(-15 * px)


# Pixel values at 96 dpi. Wine: SM_CYCAPTION = CaptionHeight + 1, SM_CYMENU = MenuHeight + 1.
# CaptionWidth is 46 so Wine's caption-button hit areas line up with the 46 px Windows 11
# buttons cwt draws in screenshots (real Windows reports SM_CXSIZE = 36 but DWM draws 46).
METRICS = {
    "BorderWidth": twips(1), "PaddedBorderWidth": twips(4), "CaptionHeight": twips(22),
    "CaptionWidth": twips(46), "SmCaptionHeight": twips(22), "SmCaptionWidth": twips(22),
    "MenuHeight": twips(19), "MenuWidth": twips(19), "ScrollHeight": twips(17), "ScrollWidth": twips(17),
}
FONTS = ["CaptionFont", "SmCaptionFont", "MenuFont", "StatusFont", "MessageFont", "IconFont"]


def logfont(face="Segoe UI", height=-12, weight=400):
    name = face.encode("utf-16-le").ljust(64, b"\0")
    return struct.pack("<lllllBBBBBBBB", height, 0, 0, 0, weight, 0, 0, 0, 1, 0, 0, 0, 0) + name


def hexbin(b):
    return "hex:" + ",".join(f"{x:02x}" for x in b)


def reg_text(theme_dll=r"C:\windows\resources\themes\cwt11\cwt11.msstyles"):
    L = ["Windows Registry Editor Version 5.00", "", r"[HKEY_CURRENT_USER\Control Panel\Colors]"]
    L += [f'"{k}"="{v}"' for k, v in COLORS.items()]
    L += ["", r"[HKEY_CURRENT_USER\Control Panel\Desktop\WindowMetrics]"]
    L += [f'"{k}"="{v}"' for k, v in METRICS.items()]
    L += [f'"{k}"={hexbin(logfont())}' for k in FONTS]
    L += ["", r"[HKEY_CURRENT_USER\Software\Microsoft\Windows\CurrentVersion\ThemeManager]",
          '"ThemeActive"="1"', '"DllName"="' + theme_dll.replace("\\", "\\\\") + '"',
          '"ColorName"="Blue"', '"SizeName"="NormalSize"', '"LoadedBefore"="1"',
          '"NonClientMetrics"=-', '"IconTitleFont"=-',
          "", r"[HKEY_CURRENT_USER\Software\Wine\DllOverrides]", '"dwmapi"="native,builtin"',
          "", r"[HKEY_CURRENT_USER\Control Panel\Desktop]",
          '"FontSmoothing"="2"', '"FontSmoothingType"=dword:00000002',
          '"FontSmoothingGamma"=dword:00000578', '"FontSmoothingOrientation"=dword:00000001']
    return "\r\n".join(L) + "\r\n"


def reg_text_classic():
    """Undo: go back to Wine's own Light theme and Wine default metrics."""
    L = ["Windows Registry Editor Version 5.00", "",
         r"[-HKEY_CURRENT_USER\Control Panel\Desktop\WindowMetrics]",
         r"[-HKEY_CURRENT_USER\Control Panel\Colors]",
         "", r"[HKEY_CURRENT_USER\Software\Microsoft\Windows\CurrentVersion\ThemeManager]",
         '"ThemeActive"="1"',
         '"DllName"="C:\\\\windows\\\\resources\\\\themes\\\\light\\\\light.msstyles"',
         '"LoadedBefore"=-', '"NonClientMetrics"=-',
         "", r"[HKEY_CURRENT_USER\Software\Wine\DllOverrides]", '"dwmapi"="builtin"']
    return "\r\n".join(L) + "\r\n"
