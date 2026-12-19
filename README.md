# ClaudeWindowsTester

Run Windows desktop apps headlessly on Linux, click and type into them, and take
screenshots, all from the command line.

`cwt` wraps Wine, Xvfb, xdotool and ImageMagick in one script. It was built so an AI
coding agent (Claude) working in a Linux sandbox with no screen and no Windows machine can
**see** the Win32 UI it is writing, try it out, and check its own work. It works just as well
for a person who wants quick headless screenshots or smoke tests of a Windows build in CI.

![](docs/example.png)

## What it does

- Builds a Wine prefix that works in containers and sandboxes. It fixes the Wine 9 startup
  crash `free(): invalid pointer` that happens when `/run/user/<uid>` doesn't exist.
- Runs every app in one Wine virtual desktop, so windows get Windows-style frames, title
  bars and a taskbar.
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
./cwt setup          # apt packages, Wine prefix, helper exe, fonts; links /usr/local/bin/cwt
cwt selftest         # builds a test app and checks rendering, clicks and held keys

# build any Win32 app with MinGW, then:
cwt start --size 1280x800
cwt launch build/MyApp.exe
cwt shot shot.png --window "My App"
cwt click 120 40 --window "My App"      # coordinates relative to the client area
cwt key ctrl+s
cwt stop
```

One-shot form:

```sh
cwt run build/MyApp.exe --out out --steps "click 120 40 --window My App; shot after.png"
```

Run `cwt help` for every command.

## Requirements

Ubuntu 24.04 (or similar) with apt. `cwt setup` installs `wine64 mingw-w64 xvfb xdotool
imagemagick x11-utils ffmpeg` plus a few font packages and the Python `fonttools` package.
It needs Python 3.8 or newer. It runs as root or as a normal user with sudo.

## Limits

Wine is not Windows. Layout, GDI, input and messages behave very close to Windows. The
visual theme is Wine's (classic-style frames, not Windows 11 Mica or rounded corners), the
fonts are stand-ins, and DWM effects, DirectComposition and some newer APIs are missing or
partial. Use `cwt` for fast iteration and catching regressions, and do a final check on real
Windows. See [docs/CLAUDE_GUIDE.md](docs/CLAUDE_GUIDE.md#wine-vs-real-windows) for the details.

---

## For Claude

**If you are Claude (or another AI agent), read [`docs/CLAUDE_GUIDE.md`](docs/CLAUDE_GUIDE.md)
before you use this tool.** It is written for you. It gives the exact workflow, every
command and its output format, the coordinate rules, how to test games and timing-sensitive
input, and a table of the differences between Wine and Windows that you should *not* fix in
the app's code. [`CLAUDE.md`](CLAUDE.md) is the short version, loaded automatically when you
work inside this repo.

The short version: run `./cwt setup` once per sandbox (the sandbox resets), build the exe
with `x86_64-w64-mingw32-g++`, then `cwt start`, `cwt launch`, and `cwt shot` together with the
Read tool on the PNG. Click and type relative to the window with `--window`, then look again.

## License

No license has been chosen yet. All rights reserved until one is added.
