# cwt guide for Claude

You are in a Linux sandbox with no display and no Windows. `cwt` gives you a Windows 11-style
desktop you can see (screenshots you open with the Read tool) and drive (xdotool input). Use it
every time you write or change Win32 UI code. Don't hand UI work back unverified: launch it, look
at it, click it, and look again.

Contents: [Setup](#setup) · [The loop](#the-loop) · [The Windows 11 look](#the-windows-11-look) ·
[Coordinates](#coordinates) · [Commands](#commands) · [Games and timing](#games-and-timing) ·
[Checking results](#checking-results) · [Debugging](#debugging) ·
[Wine vs real Windows](#wine-vs-real-windows) · [Troubleshooting](#troubleshooting) ·
[How it works](#how-it-works-for-changing-cwt)

---

## Setup

```sh
git clone https://github.com/Cmacle/ClaudeWindowsTester ~/cwt-repo   # or use the session's clone
~/cwt-repo/cwt setup
```

- Run `setup` at the start of **every new sandbox**. The packages and `~/.cwt` don't survive a
  reset. It is idempotent: about 50 s the first time, and a few seconds once done.
- It installs the apt packages and the Python packages (`fonttools pefile numpy pillow`), creates
  the Wine prefix at `~/.cwt/prefix`, and builds the helpers: `winlist.exe`, the Segoe UI
  stand-in fonts, the Windows 11 theme (`cwt11.msstyles`), the taskbar, the hook DLL and the
  dwmapi shim. It also links `/usr/local/bin/cwt`.
- Then confirm with `cwt selftest`. It should end with `selftest: OK` and five PASS lines.
- If apt or pip is unreachable, report that to the user. There is no offline fallback.

Building the app (MinGW cross-compiler, installed by setup):

```sh
x86_64-w64-mingw32-windres app.rc -O coff -o /tmp/app.res        # if the app has resources
x86_64-w64-mingw32-g++ -O2 -std=c++17 -municode -mwindows -static \
    main.cpp /tmp/app.res -o /tmp/app.exe -lwinmm -ldwmapi -lgdi32 -lcomctl32
```

Use `-static` so the exe doesn't need MinGW runtime DLLs. Write build outputs to `/tmp` or a
gitignored folder, never into the user's repo. If the app uses common controls, give it the
comctl32 v6 manifest (see `examples/controls.rc` + `controls.manifest`), as real apps do;
without it, controls are drawn unthemed, on Windows too.

## The loop

```sh
cwt start --size 1280x800          # about 7 s. Default 1024x768. One session at a time.
cwt launch /tmp/app.exe            # waits for the first new window, prints its rects
cwt shot /tmp/a.png --window App   # then Read /tmp/a.png
cwt click 200 40 --window App      # interact
cwt shot /tmp/b.png --window App   # look again
cwt stop                           # when finished (also kills apps)
```

- `cwt launch` output: `window 0x… 'Title' at X,Y WxH (client CX,CY CWxCH)` then `ok: launched …`.
- Relaunch after a rebuild: `cwt close x --force` (kills the apps cwt launched; the desktop and
  taskbar keep running), then `cwt launch` again. You don't need to restart the session.
- One-shot alternative for scripted checks:
  `cwt run /tmp/app.exe --out /tmp/o --steps "click 10 10 --window App; shot s.png --window App"`.
  It writes `/tmp/o/final.png`, `/tmp/o/app.log` and any `shot` outputs (relative names go into
  `--out`). It starts and stops its own session only if none is running.
- Screenshots you look at: prefer `--window SEL --client` crops over full screen, because they
  give more detail per pixel. For tiny details use `--region X,Y,W,H --scale 200`. The scale is
  nearest-neighbour, so pixels stay sharp. Don't use `--scale` below 100 on screenshots you need
  to read, because nearest-neighbour shrinking breaks up text.

## The Windows 11 look

`cwt start` defaults to `--look win11`. What you see in screenshots then matches how a Win32 app
looks on Windows 11 (light mode, default accent), and the app sees Windows 11's values.

What the **app** gets (it's real, inside Wine):
- Windows 10/11 `GetSysColor` defaults (BtnFace `#F0F0F0`, Highlight `#0078D7`, …), Segoe UI
  9 pt (-12 px) system fonts, and Windows 11 metrics: `AdjustWindowRect(WS_OVERLAPPEDWINDOW)` =
  -8/-31/+8/+8 (with a menu: top -51), `SM_CYCAPTION` 23, `SM_CYMENU` 20, scroll bars 17.
- The `cwt11` visual style for comctl32 v6 controls. Push buttons and drop-down lists look like
  Windows 11 (white, grey border, 4 px rounding, light blue on hover, accent border when
  default). Checkboxes, radios, edits, scroll bars, tabs, headers, trackbar, green progress bar
  and tooltips use the Windows 10 look, which Windows 11 keeps for classic controls.
- A 48 px taskbar (72 px at 144 dpi) with a work area above it. Maximizing gives Windows'
  geometry: x,y = -8,-8, width = screen + 16, client exactly fills the work area.
- `DwmSetWindowAttribute` is recorded, and `DwmGetWindowAttribute(DWMWA_EXTENDED_FRAME_BOUNDS)`
  returns the visible frame, as on Windows 11. `DwmIsCompositionEnabled` is TRUE.

What **screenshots** add (the DWM layer, which Windows 11 also draws outside the app):
- A light title bar with a 16 px icon, Segoe UI title and 46 px caption buttons. Hovering shows
  grey (red for Close) if the mouse is there. There's also a 1 px border, 8 px rounded corners and
  a soft shadow in the invisible 7 px resize border, square when maximized.
- Honoured DWM attributes: `DWMWA_USE_IMMERSIVE_DARK_MODE` (dark title bar),
  `DWMWA_CAPTION_COLOR`, `DWMWA_TEXT_COLOR`, `DWMWA_BORDER_COLOR` (including `DWMWA_COLOR_NONE`),
  `DWMWA_WINDOW_CORNER_PREFERENCE`, and `DWMWA_SYSTEMBACKDROP_TYPE` (Mica/acrylic tint the caption
  slightly with the wallpaper).
- Popup menus with Windows 11 colours (`#F9F9F9`, light grey highlight with dark text), rounded
  corners and a shadow, and the same highlight in menu bars.
- The wallpaper (original abstract art in the Windows 11 style) and the taskbar.

Client areas, everything the app draws itself, are copied unchanged. Every pixel stays at its
Win32 screen coordinate.

Options:
- `cwt shot … --raw` (also `frames --raw`, `pixel --raw`) shows what Wine itself drew, with no
  DWM layer. Use it when you suspect the compositor.
- `cwt start --look classic` uses Wine's own Light theme, metrics and taskbar, without
  compositing, the way cwt worked before.
- `record` (ffmpeg) always captures raw frames. Use `frames --sheet` to see the composited look
  over time.

## Coordinates

- Everything is in **Win32 physical pixels** (96 dpi unless you set `--dpi`).
- The virtual desktop fills the X screen at 0,0, so **screen coordinates = Win32 screen
  coordinates = pixel coordinates in a full-screen shot**. The DWM layer only repaints in place.
- With `--window SEL`, the coordinates for `click/move/drag/scroll/pixel/seq` are relative to the
  window's **client area** (the same as `WM_LBUTTONDOWN` lParam). Add `--frame` to make them
  relative to the outer window rect. The outer rect includes the 8 px invisible border, as
  `GetWindowRect` does on Windows.
- So a point you see at (x, y) in a `--client` screenshot is `cwt click x y --window SEL`. In a
  frame screenshot (`--window` without `--client`) it is `cwt click x y --window SEL --frame`.
- Caption buttons: the buttons drawn at the top right line up with Wine's hit areas, because cwt
  sets `SM_CXSIZE` to 46. Clicking a drawn button works. Note that this makes `SM_CXSIZE` 46,
  where real Windows reports 36.
- Menu bar: Wine's own menu bar sits 4 px higher than where it's drawn. Click the vertical middle
  of a menu-bar item.
- `cwt windows` lists `frame=X,Y,WxH client=X,Y,WxH` in screen coordinates. `*` marks the
  foreground window. The taskbar is never listed.
- SEL matches a title substring (case-insensitive), `class:ClassName`, or `hwnd:0x…`. When several
  windows match, it picks the foreground one first, then the largest. A failed match prints all
  visible titles.

## Commands

All commands print `ok: …` on success. On failure they print `cwt: error: …` to stderr and exit
1. `cwt help` lists everything.

| Command | Purpose / notes |
|---|---|
| `setup` | Install and prepare (see above) |
| `start [--size WxH] [--dpi N] [--look win11\|classic] [--no-desktop] [--no-font-fix]` | Start a session. `--dpi 144` = 150 % scaling (an app sees `GetDpiForSystem()==144`; the frames and taskbar scale too). `--no-desktop` gives a bare X window per top-level window, with no frames, taskbar or compositing. Rarely useful. |
| `launch EXE [ARGS] [--cwd D] [--wait-window SEL] [--timeout S] [--debug CH] [--settle S]` | Start an exe. The cwd defaults to the exe's folder. It fails with the log tail if the process exits or no window appears. `--wait-window` waits for a specific title (splash screens). |
| `windows [--all] [--json]` | List top-level windows. `--json` fields: hwnd, pid, x, y, w, h, cx, cy, cw, ch, foreground, style, exstyle, owner, zoomed, iconic, visible, dwm (recorded DWM attributes), class, title. |
| `shot OUT [--window SEL] [--client] [--region X,Y,W,H] [--scale PCT] [--raw]` | Screenshot (composited; about 1 s). With no OUT it saves to `~/.cwt/shots/`. |
| `frames DIR [--count N] [--interval S] [--window SEL] [--client] [--sheet] [--raw]` | Frame sequence, captured on time and composited afterwards. `--sheet` writes `DIR/sheet.png`, a labelled contact sheet at most 1600 px wide. Read the sheet, not every frame. |
| `record OUT.mp4 [--seconds S] [--fps N]` | Raw video for the user. You can't watch it yourself, so use `frames --sheet` to look. |
| `click X Y [--window SEL] [--frame] [--right/--middle] [--double] [--settle S]` | Move, then click. It waits 0.3 s afterwards (`--settle`) so the repaint lands. |
| `move X Y`, `drag X1 Y1 X2 Y2 [--steps N]`, `scroll N [X Y]` | Mouse. `scroll` N>0 is down. |
| `key K [K…] [--window SEL]` | Taps, using xdotool key names: `Return Escape Tab BackSpace Delete space Up Down Left Right Home End Prior Next F1..F12 ctrl+s alt+F4 shift+Tab super`, letters `a`, digits `1`. |
| `type TEXT [--window SEL]` | Text into the focused control (`WM_CHAR`). |
| `hold K[,K…] SECS`, `keydown K`, `keyup K` | Held keys, visible to `GetAsyncKeyState` and raw input. |
| `seq 'STEP; …' [--window SEL]` | Timed input in one process. See below. |
| `focus SEL` | Activates a window by clicking its title bar. `key/type/hold/seq --window` do this for you. |
| `wait S`, `wait-window SEL [--timeout S] [--gone]` | Synchronise. Use `wait-window` for dialogs. |
| `pixel X Y [--window SEL] [--frame] [--raw]` | Prints `X,Y #RRGGBB`, sampled from the composited screen like `shot`. |
| `compare A B [DIFF] [--fuzz PCT]` | Prints `differing_pixels=N`. Exit 0 only if identical. |
| `logs [N] [--tail L]` | The app's stdout/stderr (plus Wine messages if you used `--debug`). |
| `close SEL` / `close x --force` | alt+F4 the window, or kill all apps cwt launched. |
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
  `--client` frames skip compositing (client pixels are never changed), so they are the fastest.

## Checking results

- Looking at screenshots is the main check. Read the PNG and describe what you see against what
  the code should draw: layout, clipping, overlap, text cut off, wrong colours, missing elements.
- Use `pixel` for cheap yes/no checks inside scripts, such as "did the button turn green". Colours
  are exact for GDI fills. Antialiased text and edges vary.
- Regression check: save a baseline shot, change the code, take the same shot, then run
  `cwt compare base.png new.png diff.png --fuzz 2`. Read `diff.png`, where changed pixels are red.
  Use `--client` shots for this, so clock and hover changes outside the app don't count.
- Test resizing by dragging the bottom-right frame corner. For a window with frame size WxH:
  `cwt drag W-3 H-3 W+97 H+97 --window App --frame` makes it 100 px bigger in each direction.
  To maximize, double-click the title bar: `cwt click 100 15 --window App --frame --double`. A
  maximized window reports frame -8,-8 and a client that fills the work area, as on Windows 11.
  Then take a shot to check the layout reflows.
- Dark title bar or custom caption colour: call `DwmSetWindowAttribute` as you would for Windows
  11 and check the screenshot. `cwt windows --json` shows the recorded values under `dwm`
  (20 = dark mode, 33 = corners, 34/35/36 = border/caption/text COLORREF, 38 = backdrop).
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
- If a screenshot looks odd around frames or menus, compare with `cwt shot --raw` to see whether
  the DWM layer or the app caused it.
- Unit-test logic separately with plain `g++`, which is faster than going through Wine. Use cwt
  for what needs pixels or messages.

## Wine vs real Windows

These differences come from the emulator. **Don't change the app to "fix" them.** Mention them
to the user only if relevant.

| You see under cwt (win11 look) | On real Windows 11 |
|---|---|
| "Segoe UI" text is Open Sans (slightly wider, similar height) | Real Segoe UI. Text may be a few % narrower, so check tight fits with some margin. |
| Arial, Times New Roman, Courier New, Calibri, Cambria are Liberation/Carlito/Caladea | Same metrics, different glyph details |
| Consolas and Cascadia are Liberation Mono | Different look, similar width |
| Text is greyscale-antialiased | ClearType (coloured subpixel edges) |
| The title bar, border, corners and shadow exist only in screenshots (the DWM layer); `--raw` shows Wine's classic frame | DWM draws them the same way |
| An app that paints its own non-client area (`WM_NCPAINT`) or draws a custom title bar into a caption-styled window: the DWM layer paints over that strip | Shows the app's drawing. Use `--raw` for such apps. |
| `DwmExtendFrameIntoClientArea` (glass/Mica inside the client) has no effect | Extends the frame |
| Popup menus: Wine's item layout; accelerator underlines always shown; the system menu has an extra "About Wine" item | Windows 11 menu layout, underlines only after Alt |
| Classic controls outside the theme (listview checkboxes, standalone scroll bar track) keep Wine's look | Windows 11 look |
| `SM_CXSIZE` is 46 (to match the drawn caption buttons) | 36 |
| A plain STATIC on a tab page has a grey background unless the app calls `EnableThemeDialogTexture` | Same (not a Wine difference) |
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
| `X Error … BadWindow` when an app or the taskbar starts | Wine's virtual desktop is broken. Two known causes: (1) restarting `wineserver` while Xvfb keeps running; cwt never does this, so don't run `wineserver -k` by hand during a session; (2) a registry *key* `HKCU\Software\Wine\Explorer\Desktops\cwt` next to the value of the same name. Fix: `cwt stop`, delete that key if present, `cwt start`. |
| `no session running` | Run `cwt start`. Sandbox processes die a few minutes after your turn ends, so start again in a new turn. |
| `no visible window matches` | Read the listed titles. The window may still be loading (`wait-window`), or a different title or class is in use. |
| `taskbar did not start` warning | See `~/.cwt/logs/taskbar.log`. Screenshots still work, but the work area is the full screen. Try `cwt stop; cwt start`. |
| Symbols show as empty boxes | The font fix didn't apply: check `~/.cwt/prefix/drive_c/windows/Fonts/segoeui.ttf` exists, then `rm ~/.cwt/prefix/.cwt-fonts ~/.cwt/prefix/.cwt-registry` and `cwt stop; cwt start`. For fonts other than Segoe UI, add a mapping to `FONT_REPLACEMENTS` in `cwt` or a face to `helpers/makefonts.py`. |
| Controls look like Wine's Light theme in the win11 look | The theme wasn't applied: `rm ~/.cwt/prefix/.cwt-registry`, then `cwt stop; cwt start`. |
| Keys do nothing | The window isn't in the foreground. Use `--window SEL` or `cwt focus SEL`. |
| Clicks land in the wrong place | You mixed frame and client coordinates. See [Coordinates](#coordinates). |
| A session is broken in some odd way | `cwt stop`, then delete `~/.cwt/state.json` if it's still there, and start again. As a last resort, `rm -rf ~/.cwt` and run `cwt setup` (about 50 s). |

## How it works (for changing cwt)

- `cwt` (Python stdlib only) keeps the session state in `~/.cwt/state.json`: display, Xvfb pid,
  size, look, launched apps and log paths.
- `start` builds one `.reg` file: DPI, the virtual desktop (`HKCU\Software\Wine\Explorer\Desktop=cwt`
  plus `Desktops\cwt=WxH`), fonts, and the look (`helpers/win11reg.py`: colours, WindowMetrics,
  ThemeManager, the `dwmapi` native override). When its hash differs from
  `~/.cwt/prefix/.cwt-registry`, it is applied on a throwaway Xvfb and Wine is shut down. Then a
  fresh Xvfb, `wineserver -p` and the taskbar start.
- `helpers/winlist.c` → `~/.cwt/winlist.exe` runs inside the desktop. It prints a `#metrics` line
  (caption/button sizes, frame, DPI), then one line per top-level window, topmost first: rects,
  styles, owner, state, recorded DWM attributes, class and title. With `--icons` it also exports
  16x16 RGBA icons. This is how `--window` resolves and what the compositor uses.
- `helpers/maketheme.py` (+ `msstyles.py`) reads Wine's installed `light.msstyles`, rewrites its
  INI (system colours, fonts, metrics, progress colours…) and redraws the control bitmaps. It
  then rebuilds the DLL with windres into `C:\windows\resources\themes\cwt11\cwt11.msstyles`.
  Wine's theme file is never redistributed; only the generator is in the repo.
- `helpers/taskbar.cpp` → `cwt-taskbar.exe` hides Wine's `Shell_TrayWnd`, reserves the work
  area, draws the taskbar (GDI+), and exports its pixels to `~/.cwt/taskbar.px` on every paint.
  Wine's X stacking can let a maximized window's hidden bottom frame overdraw the bar, so the
  compositor uses those pixels. It also loads `cwt-hook.dll`.
- `helpers/cwthook.c` → `cwt-hook.dll`, a global `WH_CALLWNDPROC` hook. Wine 9 passes hooks a
  copy of message data, so the hook instead subclasses each top-level resizable window once and
  writes Windows' `WM_GETMINMAXINFO` defaults before the app's own procedure. It also sets the
  per-process work area, flat menus and hidden keyboard cues, which Wine keeps per process.
- `helpers/dwmshim.c` → `system32\dwmapi.dll` (native override). It stores
  `DwmSetWindowAttribute` values as window properties `cwt.dwm.<id>` and answers
  `DwmGetWindowAttribute` / `DwmIsCompositionEnabled` like Windows 11. The rest is stubs.
- `helpers/dwm.py` composes screenshots. It works bottom to top over the window list: wallpaper,
  shadow, window pixels (pixels hidden under a higher window's invisible border are extended
  from neighbours), caption band, menu band (Wine's items moved down by `frame - SM_CXFRAME`),
  border, then a rounded-corner paste. Popup menus (`#32768`) are recoloured and rounded.
- `helpers/makefonts.py` builds the Segoe UI stand-ins (Open Sans + DejaVu symbols).
- Build products are cached by mtime and `LOOK_VERSION`. Bump it when the look changes in a way
  the mtime check would miss.
- After editing, run `cwt selftest` (it must print `selftest: OK`) and look at `examples/controls.cpp`
  under both looks.
