# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Cmacle and contributors
"""Read and write XP-format .msstyles theme DLLs (the format Wine's uxtheme loads).

read(path) -> Theme with .ini (str), .bitmaps {NAME: (rgba ndarray, bpp)} and the other
resources kept as raw bytes. Theme.save(path) rebuilds the DLL with MinGW windres + gcc.
Bitmap resource names are the INI file names upper-cased with '.' -> '_'
(blue_button.bmp -> BLUE_BUTTON_BMP), which is how uxtheme looks them up.
"""
import os
import shutil
import struct
import subprocess
import tempfile
from pathlib import Path

import numpy as np
import pefile

TYPE_IDS = {"RT_BITMAP": 2, "RT_STRING": 6, "RT_VERSION": 16}


def read_dib(data):
    hs, w, h, _planes, bpp, comp = struct.unpack_from("<IiiHHI", data, 0)
    ncol = struct.unpack_from("<I", data, 32)[0]
    off = hs + (ncol or (1 << bpp if bpp <= 8 else 0)) * 4
    if comp == 3 and hs == 40:
        off += 12
    flip, h = h > 0, abs(h)
    if bpp == 32:
        a = np.frombuffer(data, np.uint8, w * h * 4, off).reshape(h, w, 4)[:, :, [2, 1, 0, 3]]
    elif bpp == 24:
        stride = (w * 3 + 3) // 4 * 4
        raw = np.frombuffer(data, np.uint8, stride * h, off).reshape(h, stride)[:, :w * 3]
        raw = raw.reshape(h, w, 3)[:, :, ::-1]
        a = np.dstack([raw, np.full((h, w), 255, np.uint8)])
    else:
        raise ValueError(f"unsupported bpp {bpp}")
    return (a[::-1] if flip else a).copy(), bpp


def write_dib(rgba, bpp=32):
    rgba = np.ascontiguousarray(rgba, dtype=np.uint8)
    h, w, _ = rgba.shape
    if bpp == 32:
        px = rgba[::-1][:, :, [2, 1, 0, 3]].tobytes()
    else:
        stride = (w * 3 + 3) // 4 * 4
        rows = rgba[::-1][:, :, [2, 1, 0]].reshape(h, w * 3)
        px = b"".join(r.tobytes() + b"\0" * (stride - w * 3) for r in rows)
    return struct.pack("<IiiHHIIiiII", 40, w, h, 1, bpp, 0, len(px), 2835, 2835, 0, 0) + px


class Theme:
    def __init__(self):
        self.ini = ""
        self.ini_name = "BLUE_INI"
        self.bitmaps = {}   # NAME -> [rgba, bpp]
        self.raw = []       # (type, name, lang, bytes) for everything else

    def bmp(self, name):
        return self.bitmaps[name.upper().replace(".", "_")][0]

    def set_bmp(self, name, rgba, bpp=32):
        self.bitmaps[name.upper().replace(".", "_")] = [rgba, bpp]

    def save(self, out, display_name="cwt"):
        work = Path(tempfile.mkdtemp(prefix="msstyles-"))
        try:
            lines = []

            def add(typ, name, lang, data):
                fn = work / f"r{len(lines)}.bin"
                fn.write_bytes(data)
                t = TYPE_IDS.get(typ, typ)
                lines.append(f"LANGUAGE {lang & 0x3ff}, {lang >> 10}\n{name} {t} \"{fn.name}\"")

            for typ, name, lang, data in self.raw:
                if typ == "TEXTFILE" and name == "THEMES_INI":
                    data = (f"[documentation]\r\nDisplayName = {display_name}\r\n"
                            f"ToolTip = {display_name}\r\n").encode("utf-16-le")
                add(typ, name, lang, data)
            add("TEXTFILE", self.ini_name, 0, self.ini.replace("\r\n", "\n").replace("\n", "\r\n").encode("utf-16-le"))
            for name, (rgba, bpp) in self.bitmaps.items():
                add("RT_BITMAP", name, 0, write_dib(rgba, bpp))
            (work / "theme.rc").write_text("\n".join(lines) + "\n")
            subprocess.run(["x86_64-w64-mingw32-windres", "theme.rc", "-O", "coff", "-o", "theme.o"],
                           cwd=work, check=True)
            subprocess.run(["x86_64-w64-mingw32-gcc", "-shared", "-nostdlib", "-Wl,-e,0",
                            "-o", "theme.dll", "theme.o"], cwd=work, check=True)
            Path(out).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(work / "theme.dll", out)
        finally:
            shutil.rmtree(work, ignore_errors=True)


def read(path):
    pe = pefile.PE(str(path))
    th = Theme()
    for t in pe.DIRECTORY_ENTRY_RESOURCE.entries:
        tn = str(t.name) if t.name else pefile.RESOURCE_TYPE.get(t.id, t.id)
        for n in t.directory.entries:
            nm = str(n.name) if n.name else n.id
            for lang in n.directory.entries:
                d = lang.data.struct
                data = pe.get_data(d.OffsetToData, d.Size)
                if tn == "RT_BITMAP":
                    th.bitmaps[nm] = list(read_dib(data))
                elif tn == "TEXTFILE" and nm != "THEMES_INI":
                    th.ini_name = nm
                    th.ini = data.decode("utf-16-le").lstrip("\ufeff")
                else:
                    th.raw.append((tn, nm, lang.id, data))
    return th


def system_light_theme():
    for p in ("/usr/lib/x86_64-linux-gnu/wine/x86_64-windows/light.msstyles",
              "/usr/lib/wine/x86_64-windows/light.msstyles",
              "/usr/lib/i386-linux-gnu/wine/i386-windows/light.msstyles"):
        if os.path.exists(p):
            return p
    raise FileNotFoundError("Wine light.msstyles not found")
