# cwt guide for Claude

You are in a Linux sandbox with no display and no Windows. `cwt` gives you a Windows desktop
you can see (screenshots you open with the Read tool) and drive (xdotool input). Use it every
time you write or change Win32 UI code. Don't hand UI work back unverified: launch it, look at
it, click it, and look again.

Contents: [Setup](#setup) · [The loop](#the-loop) · [Coordinates](#coordinates) ·
[Commands](#commands) · [Games and timing](#games-and-timing) · [Checking results](#checking-results) ·
[Debugging](#debugging) · [Wine vs real Windows](#wine-vs-real-windows) · [Troubleshooting](#troubleshooting)

---

## Setup

```sh
git clone https://github.com/Cmacle/ClaudeWindowsTester ~/cwt-repo   # or use the session's clone
~/cwt-repo/cwt setup
```

- Run `setup` at the start of **every new sandbox**. The packages and `~/.cwt` don't survive a
  reset. It is idempotent: about 1-3 min the first time, and a few seconds once done.
- It installs the apt packages, the Python `fonttools` package, builds `~/.cwt/winlist.exe`,
  creates the Wine prefix at `~/.cwt/prefix`, and links `/usr/local/bin/cwt`.
- Then confirm with `cwt selftest`. It should end with `selftest: OK` and five PASS lines.
- If apt is unreachable, report that to the user. There is no offline fallback.

Building the app (MinGW cross-compiler, installed by setup):

```sh
x86_64-w64-mingw32-windres app.rc -O coff -o /tmp/app.res        # if the app has resources
x86_64-w64-mingw32-g++ -O2 -std=c++17 -municode -mwindows -static \
    main.cpp /tmp/app.res -o /tmp/app.exe -lwinmm -ldwmapi -lgdi32 -lcomctl32
```

Use `-static` so the exe doesn't need MinGW runtime DLLs. Write build outputs to `/tmp` or a
gitignored folder, never into the user's repo.

## The loop

```sh
cwt start --size 1280x800          # Xvfb + wineserver. Default 1024x768. One session at a time.
cwt launch /tmp/app.exe            # waits for the first new window, prints its rects
cwt shot /tmp/a.png --window App   # then Read /tmp/a.png
cwt click 200 40 --window App      # interact
cwt shot /tmp/b.png --window App   # look again
cwt stop                           # when finished (also kills apps)
```

- `cwt launch` output: `window 0x… 'Title' at X,Y WxH (client CX,CY CWxCH)` then `ok: launched …`.
- Relaunch after a rebuild: `cwt close x --force` (kills all apps, keeps the session), then
  `cwt launch` again. You don't need to restart the session.
- One-shot alternative for scripted checks:
  `cwt run /tmp/app.exe --out /tmp/o --steps "click 10 10 --window App; shot s.png --window App"`.
  It writes `/tmp/o/final.png`, `/tmp/o/app.log` and any `shot` outputs (relative names go into
  `--out`). It starts and stops its own session unless one is running or you pass `--keep`.
- Screenshots you look at: prefer `--window SEL --client` crops over full screen, because they
  give more detail per pixel. For tiny details use `--region X,Y,W,H --scale 200`. The scale is
  nearest-neighbour, so pixels stay sharp.

## Coordinates

- Everything is in **Win32 physical pixels** with no scaling (96 dpi unless you set `--dpi`).
- The virtual desktop fills the X screen at 0,0, so **screen coordinates = Win32 screen
  coordinates = screenshot pixel coordinates** of a full-screen shot.
- With `--window SEL`, the coordinates for `click/move/drag/scroll/pixel/seq` are relative to the
  window's **client area** (the same as `WM_LBUTTONDOWN` lParam). Add `--frame` to make them
  relative to the outer window rect.
- So a point you see at (x, y) in a `--client` screenshot is `cwt click x y --window SEL`. In a
  frame screenshot (`--window` without `--client`) it is `cwt click x y --window SEL --frame`.
- `cwt windows` lists `frame=X,Y,WxH client=X,Y,WxH` in screen coordinates. `*` marks the
  foreground window.
- SEL matches a title substring (case-insensitive), `class:ClassName`, or `hwnd:0x…`. When several
  windows match, it picks the foreground one first, then the largest. A failed match prints all
  visible titles.

## Commands

All commands print `ok: …` on success. On failure they print `cwt: error: …` to stderr and exit
1. `cwt help` lists everything.

| Command | Purpose / notes |
|---|---|
| `setup` | Install and prepare (see above) |
| `start [--size WxH] [--dpi N] [--no-desktop] [--no-font-fix]` | Start a session. `--dpi 144` = 150 % scaling (an app sees `GetDpiForSystem()==144`). `--no-desktop` gives a bare X window per top-level window, with no Win32 frames or taskbar. Rarely useful. |
| `launch EXE [ARGS] [--cwd D] [--wait-window SEL] [--timeout S] [--debug CH] [--settle S]` | Start an exe. The cwd defaults to the exe's folder. It fails with the log tail if the process exits or no window appears. `--wait-window` waits for a specific title (splash screens). |
| `windows [--all] [--json]` | List top-level windows. `--json` gives fields hwnd, pid, x, y, w, h, cx, cy, cw, ch, foreground, class, title. |
| `shot OUT [--window SEL] [--client] [--region X,Y,W,H] [--scale PCT]` | Screenshot. With no OUT it saves to `~/.cwt/shots/`. |
| `frames DIR [--count N] [--interval S] [--window SEL] [--client] [--sheet]` | Frame sequence. `--sheet` writes `DIR/sheet.png`, a labelled contact sheet at most 1600 px wide. Read the sheet, not every frame. |
| `record OUT.mp4 [--seconds S] [--fps N]` | Video for the user. You can't watch it yourself, so use `frames --sheet` to look. |
| `click X Y [--window SEL] [--frame] [--right/--middle] [--double] [--settle S]` | Move, then click. It waits 0.3 s afterwards (`--settle`) so the repaint lands. |
| `move X Y`, `drag X1 Y1 X2 Y2 [--steps N]`, `scroll N [X Y]` | Mouse. `scroll` N>0 is down. |
| `key K [K…] [--window SEL]` | Taps, using xdotool key names: `Return Escape Tab BackSpace Delete space Up Down Left Right Home End Prior Next F1..F12 ctrl+s alt+F4 shift+Tab super`, letters `a`, digits `1`. |
| `type TEXT [--window SEL]` | Text into the focused control (`WM_CHAR`). |
| `hold K[,K…] SECS`, `keydown K`, `keyup K` | Held keys, visible to `GetAsyncKeyState` and raw input. |
| `seq 'STEP; …' [--window SEL]` | Timed input in one process. See below. |
| `focus SEL` | Activates a window by clicking its title bar. `key/type/hold/seq --window` do this for you. |
| `wait S`, `wait-window SEL [--timeout S] [--gone]` | Synchronise. Use `wait-window` for dialogs. |
| `pixel X Y [--window SEL]` | Prints `X,Y #RRGGBB` (the screen point and its colour). |
| `compare A B [DIFF] [--fuzz PCT]` | Prints `differing_pixels=N`. Exit 0 only if identical. |
| `logs [N] [--tail L]` | The app's stdout/stderr (plus Wine messages if you used `--debug`). |
| `close SEL` / `close x --force` | alt+F4 the window, or kill all apps. |
| `status`, `stop`, `selftest`, `help` | |

Environment overrides: `CWT_HOME` (default `~/.cwt`), `CWT_PREFIX`, `CWT_WINEDEBUG` (default
`-all`), `CWT_WINE` (path to a different wine binary).

## Games and timing

- Each `cwt` invocation costs about 100 ms (Python startup plus a `winlist.exe` run when
  `--window` is used). Separate `keydown`/`sleep`/`keyup` calls are therefore **not** precise.
- Use `seq`, which compiles to one `xdotool` command line. It is accurate to about ±20 ms:
  ```sh
  cwt seq "down d; sleep 0.6; up d; down a; sleep 0.1; up a; sleep 0.05; click 600 300" --window Game
  ```
  Steps: `down K`, `up K`, `tap K`, `sleep S`, `move X Y`, `click X Y [right]`, `mdown [right]`,
  `mup [right]`, `type TEXT`. With `--window`, X Y are client-relative and the window is focused
  first.
- A `click X Y` step also **moves** the mouse, which raw-input and aim code will see as movement.
  If the app tracks mouse deltas, `move` to the spot first, `sleep` a bit, then use `mdown; mup`.
- `GetAsyncKeyState`, `GetKeyState`, `WM_KEYDOWN/UP` and `WM_INPUT` (raw input,
  `RegisterRawInputDevices`) all receive this input. Held keys autorepeat, just like on Windows,
  so `WM_CHAR` repeats while a key is held.
- Only the **foreground** Wine window gets keyboard input. If keys seem ignored, check that
  `cwt windows` shows `*` on your window.
- To watch an animation or a moving graph, start the input in the background and capture frames
  while it runs:
  ```sh
  (cwt seq "down d; sleep 1.2; up d" --window Game --settle 0 &); sleep 0.2
  cwt frames /tmp/f --count 6 --interval 0.2 --window Game --client --sheet   # Read /tmp/f/sheet.png
  ```

## Checking results

- Looking at screenshots is the main check. Read the PNG and describe what you see against what
  the code should draw: layout, clipping, overlap, text cut off, wrong colours, missing elements.
- Use `pixel` for cheap yes/no checks inside scripts, such as "did the button turn green". Colours
  are exact for GDI fills. Antialiased text and edges vary.
- Regression check: save a baseline shot, change the code, take the same shot, then run
  `cwt compare base.png new.png diff.png --fuzz 2`. Read `diff.png`, where changed pixels are red.
- Test resizing by dragging the bottom-right frame corner. For a window with frame size WxH:
  `cwt drag W-3 H-3 W+97 H+97 --window App --frame` makes it 100 px bigger in each direction
  (verified). To maximize, double-click the title bar:
  `cwt click 100 10 --window App --frame --double`. A maximized frame reports x,y = -4,-4, the
  same as on Windows. Then take a shot to check the layout reflows.
- High DPI: `cwt stop; cwt start --dpi 144`. Check that the app scales its layout and fonts. Wine
  doesn't bitmap-stretch DPI-unaware apps the way Windows does, so a DPI-unaware app just looks
  unscaled.
- Multiple monitors aren't emulated. There is one screen of `--size`.

## Debugging

- `cwt logs` shows the app's stdout/stderr. Output from `printf` and `std::cout` appears there
  even for `-mwindows` builds. `OutputDebugString` appears only with `--debug +debugstr`.
- If the app crashes or shows no window: `cwt launch` prints the log tail. Relaunch with
  `--debug err+all,+seh` for exceptions and missing imports. If an import is missing, check for a
  DLL you didn't link statically, or an API Wine doesn't implement.
- `--debug` takes Wine `WINEDEBUG` channels, for example `+relay` (very noisy), `+msgbox`,
  `+font`, `+gdi`, `+win`.
- Unit-test logic separately with plain `g++`, which is faster than going through Wine. Use cwt
  for what needs pixels or messages.

## Wine vs real Windows

These differences come from the emulator. **Don't change the app to "fix" them.** Mention them
to the user only if relevant.

| You see under cwt | On real Windows |
|---|---|
| Classic-style frames: blue title bar, square corners, Win95-like caption buttons, no shadow | Windows 10/11 frames, rounded corners (11), Mica, shadows |
| Taskbar at the bottom with "Start" | Normal taskbar |
| "Segoe UI" text is Open Sans (slightly wider, similar height) | Real Segoe UI. Text may be a few % narrower, so check tight fits with some margin. |
| Arial, Times New Roman, Courier New, Calibri, Cambria are Liberation/Carlito/Caladea | Same metrics, different glyph details |
| Consolas and Cascadia are Liberation Mono | Different look, similar width |
| Common controls (buttons, edits, listviews) use Wine's classic theme unless the app owner-draws them | Visual styles (`comctl32 v6` manifest) look modern |
| DWM attributes (`DwmSetWindowAttribute` dark title bar, Mica, rounded corners) are accepted but ignored | Applied |
| Emoji are monochrome or missing | Colour emoji |
| Direct2D/DirectWrite: partial support. Direct3D works through Wine's GL/Vulkan path on a software renderer: slow, but it works for simple cases. | Full |

Real app bugs show up the same under Wine: wrong layout maths, clipping, controls overlapping,
painting or invalidation bugs (stale regions, flicker you can catch in `frames`), wrong
hit-testing, focus or keyboard handling, DPI scaling logic, crashes.

If something looks wrong and you're unsure whether Wine or the app is at fault, build a 30-line
repro program that uses the same API. If the repro also looks wrong, it's Wine. Note it and move
on.

## Troubleshooting

| Symptom | Cause / fix |
|---|---|
| `free(): invalid pointer` at Wine start | `/run/user/<uid>` was missing. cwt creates it. If you run wine by hand, `export XDG_RUNTIME_DIR=/run/user/$(id -u)` after `mkdir -p` it. |
| A wine command hangs forever when you capture its output | Wine's background services inherit the pipes. Redirect to a file and use `</dev/null`. cwt already does this internally. |
| `no session running` | Run `cwt start`. Sandbox processes die a few minutes after your turn ends, so start again in a new turn. |
| `no visible window matches` | Read the listed titles. The window may still be loading (`wait-window`), or a different title or class is in use. |
| Symbols show as empty boxes | The font fix didn't apply: check `~/.cwt/prefix/drive_c/windows/Fonts/segoeui.ttf` exists, then `rm ~/.cwt/prefix/.cwt-fonts` and `cwt stop; cwt start`. For fonts other than Segoe UI, add a mapping to `FONT_REPLACEMENTS` in `cwt` or a face to `helpers/makefonts.py`. |
| Keys do nothing | The window isn't in the foreground. Use `--window SEL` or `cwt focus SEL`. |
| Clicks land in the wrong place | You mixed frame and client coordinates. See [Coordinates](#coordinates). |
| A session is broken in some odd way | `cwt stop`, then delete `~/.cwt/state.json` if it's still there, and start again. As a last resort, `rm -rf ~/.cwt` and run `cwt setup`. |

## How it works (for changing cwt)

- `cwt` (Python stdlib only) keeps the session state in `~/.cwt/state.json`: display, Xvfb pid,
  size, launched apps and log paths.
- `start` launches Xvfb on a free display from :42 up, sets `HKCU\Software\Wine\Explorer\Desktop=cwt`
  and `Desktops\cwt=WxH` so every Wine process joins one virtual desktop, sets
  `HKCU\Control Panel\Desktop\LogPixels`, applies the fonts (once per prefix, versioned by
  `FONTS_VERSION`), and starts `wineserver -p` (persistent).
- `helpers/winlist.c` → `~/.cwt/winlist.exe` runs inside the desktop and prints
  `EnumWindows` + `GetWindowRect` + `GetClientRect`/`ClientToScreen` lines. This is how
  `--window` resolves. Running it outside the virtual desktop would see a different Win32
  desktop and no app windows.
- `helpers/makefonts.py` builds the "Segoe UI" family files into `C:\windows\Fonts` of the
  prefix: Open Sans outlines plus every code point it lacks copied from DejaVu Sans. Wine's
  `FontLink\SystemLink` didn't fill missing glyphs for substituted faces in testing, which is why
  merged files are used.
- Input is xdotool on the Xvfb display. Screenshots are ImageMagick `import -window root`, cropped.
- After editing, run `cwt selftest`. It must still print `selftest: OK`.
