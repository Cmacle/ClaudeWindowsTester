# ClaudeWindowsTester

Run Windows desktop apps headlessly on Linux, see them the way Windows 11 shows them, click
and type into them, and take screenshots, all from the command line.

`cwt` wraps Wine, Xvfb, xdotool and ImageMagick in one script. It was built so an AI
coding agent (Claude) working in a Linux sandbox with no screen and no Windows machine can
**see** the Win32 UI it is writing, try it out, and check its own work. It works just as well
for a person who wants quick headless screenshots or smoke tests of a Windows build in CI.

![](docs/example.png)

## What it does

- Builds a Wine prefix that works in containers and sandboxes. It fixes the Wine 9 startup
  crash `free(): invalid pointer` that happens when `/run/user/<uid>` doesn't exist.
- Makes the desktop look and behave like **Windows 11**:
  - a generated visual style gives comctl32 controls the Windows 11/10 look (rounded white
    buttons, accent default button, green progress bar, Windows 10 checkboxes and scroll bars)
  - apps get Windows 11's system colours, Segoe UI fonts and window metrics
    (`AdjustWindowRect` -8/-31/+8/+8)
  - a centred taskbar reserves the work area, and maximized windows get Windows' geometry
  - screenshots are composited like DWM does: light title bar with 46 px caption buttons,
    rounded corners, shadows, wallpaper, Windows 11 menus
  - it honours `DwmSetWindowAttribute`: dark title bars, caption, border and text colours,
    corner preference, Mica tint

  All of it is done in place, so screenshot pixels stay at their Win32 screen coordinates.
  `--look classic` gives plain Wine instead.
- Lists windows with their real Win32 frame and client rectangles (a small helper exe calls
  `EnumWindows`), so you can click and screenshot relative to a window's client area.
- Provides mouse, keyboard, drag, scroll and text input, plus `seq`, which runs a timed input
  script in one process for games and other timing-sensitive apps. Held keys show up in
  `GetAsyncKeyState`, and raw input works too.
- Captures screenshots of the whole screen, one window, or its client area, plus frame
  sequences with contact sheets, MP4 recordings, pixel probes and image diffs.
- Installs stand-in **Segoe UI** fonts (Open Sans outlines plus DejaVu symbols) and
  metric-compatible substitutes for Arial, Times New Roman, Courier New, Calibri and Cambria.
  Without them, Unicode symbols such as ↗ ● ▾ ☐ render as empty boxes under Wine even though
  real Windows draws them.

## Quick start (Ubuntu 24.04)

```sh
git clone https://github.com/Cmacle/ClaudeWindowsTester
cd ClaudeWindowsTester
./cwt setup          # apt/pip packages, Wine prefix, theme, helpers (about 50 s); links /usr/local/bin/cwt
cwt selftest         # builds a test app and checks rendering, clicks and held keys

# build any Win32 app with MinGW, then:
cwt start --size 1280x800
cwt launch build/MyApp.exe
cwt shot shot.png --window "My App"
cwt click 120 40 --window "My App"      # coordinates relative to the client area
cwt key ctrl+s
cwt stop
```

### As a Claude Code plugin

The repository is also a Claude Code plugin marketplace. The plugin adds a
`desktop-ui-testing` skill that Claude loads when it works on Windows desktop UI:

```
/plugin marketplace add Cmacle/ClaudeWindowsTester
/plugin install cwt-ui-tester@cwt
```

(On Claude Code 2.1.275 or later, one step: `/plugin install cwt-ui-tester --marketplace Cmacle/claudewindowstester`.)
The plugin lives in `plugins/cwt-ui-tester/` and contains only the skill (Markdown, JSON and an icon). It
doesn't install cwt; you install a pinned, verified version yourself first, following
[plugins/cwt-ui-tester/README.md](plugins/cwt-ui-tester/README.md).

One-shot form:

```sh
cwt run build/MyApp.exe --out out --steps "click 120 40 --window My App; shot after.png"
```

Run `cwt help` for every command.

## Requirements

Ubuntu 24.04 (or similar) with apt and Wine 9. `cwt setup` installs `wine64 mingw-w64 xvfb
xdotool imagemagick x11-utils ffmpeg`, a few font packages, and the Python packages `fonttools
pefile numpy pillow`. It needs Python 3.8 or newer. It runs as root or as a normal user with sudo.

## Limits

Wine is not Windows. Layout, GDI, input and messages behave very close to Windows, and the
Windows 11 look gets most visuals close. But the fonts are stand-ins (Open Sans for Segoe UI,
greyscale antialiasing), the window frame layer exists only in screenshots, and
DirectComposition, `DwmExtendFrameIntoClientArea` and some newer APIs are missing or partial.
Use `cwt` for fast iteration and catching regressions, and do a final check on real Windows.
See [docs/CLAUDE_GUIDE.md](docs/CLAUDE_GUIDE.md#wine-vs-real-windows) for the details.

The Windows 11 theme is generated at setup time from Wine's own Light theme (LGPL), which is
never stored in this repo. The wallpaper is original procedural art, and the taskbar's start
button is a neutral grid icon, not a Microsoft logo.

---

## For Claude

**If you are Claude (or another AI agent), read [`docs/CLAUDE_GUIDE.md`](docs/CLAUDE_GUIDE.md)
before you use this tool.** It is written for you. It gives the exact workflow, every
command and its output format, the coordinate rules, what the Windows 11 look changes inside
the app and what only exists in screenshots, how to test games and timing-sensitive input, and
a table of the differences between Wine and Windows that you should *not* fix in the app's
code. [`CLAUDE.md`](CLAUDE.md) is the short version, loaded automatically when you
work inside this repo.

The short version: run `./cwt setup` once per sandbox (the sandbox resets), build the exe
with `x86_64-w64-mingw32-g++`, then `cwt start`, `cwt launch`, and `cwt shot` together with the
Read tool on the PNG. Click and type relative to the window with `--window`, then look again.

## Help make it accurate

cwt's Windows 11 look was tuned without access to real Windows, so side-by-side comparisons
are the most useful contribution. If you can run Windows 11, capture `examples/controls.exe`
there and under cwt, and open a **Rendering difference** issue or a pull request with both
screenshots. [CONTRIBUTING.md](CONTRIBUTING.md) has the exact steps and says where each part of
the look lives in the code. Fixes from AI agents are welcome too; please say so in the pull
request and include the `cwt selftest` output.

## License

Copyright (C) 2026 Cmacle and contributors.

cwt is free software: you can redistribute it and/or modify it under the terms of the
[GNU General Public License](LICENSE) as published by the Free Software Foundation, either
version 3 of the License, or (at your option) any later version. It is distributed in the
hope that it will be useful, but WITHOUT ANY WARRANTY; see the license for details.

Not included and not covered: Wine and its Light theme (LGPL), from which `cwt setup` builds
the Windows 11 theme on your machine, and the Open Sans, DejaVu and Liberation fonts it
installs or derives from (each under its own free font license). If you redistribute the
generated `cwt11.msstyles` or the Segoe UI stand-in fonts, their original licenses apply.

Windows, Windows 11 and Segoe UI are trademarks of Microsoft. This project is not affiliated
with or endorsed by Microsoft, Anthropic or the Wine project.
