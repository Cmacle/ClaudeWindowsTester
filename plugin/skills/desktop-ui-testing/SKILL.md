---
name: desktop-ui-testing
description: Use when building, changing or debugging a native Windows desktop app (Win32, GDI, comctl32 controls, a C/C++ .exe built with MinGW) from a Linux sandbox and you need to see its windows, click or type into them, or check rendering. Runs the .exe under Wine on a headless display with a Windows 11 look and takes screenshots you can read.
---

# Desktop UI testing with cwt

`cwt` (ClaudeWindowsTester by Cmacle, https://github.com/Cmacle/ClaudeWindowsTester, GPL-3.0; not
affiliated with Microsoft or the Wine project) runs Win32
.exe files under Wine on a headless X server so you can see and drive Windows UI from a Linux
sandbox. Sessions look like Windows 11. Apps get Windows 11 colours, fonts, metrics and a
Windows 11-style control theme, and screenshots add the DWM layer: title bar, rounded corners,
shadows, taskbar. Use it every time you write or change Windows UI code. Launch the app, look at
it, click it, and look again before you report back.

## 1. Get the tool (once per sandbox)

This plugin contains only instructions. The tool itself lives in the repository above. If
`cwt` is already on the PATH, or a clone already exists (for example `~/cwt-repo`), use that.
Otherwise, clone it:

```sh
git clone --depth 1 https://github.com/Cmacle/ClaudeWindowsTester ~/cwt-repo
```

If the clone fails and you have a tool for attaching GitHub repositories, attach
`Cmacle/ClaudeWindowsTester` and clone again. If you can't reach GitHub at all, tell the user
that the tool couldn't be fetched rather than guessing at the UI.

Setup installs Wine, MinGW, Xvfb, ImageMagick, xdotool and a few Python packages from the
system package manager and pip. It's idempotent: about 50 s on a fresh sandbox, seconds
afterwards. It also links `/usr/local/bin/cwt`.

```sh
~/cwt-repo/cwt setup
cwt selftest                # must end with: selftest: OK
```

Before you go further, read `docs/CLAUDE_GUIDE.md` in the repository. It has the coordinate
rules, every command, timing-sensitive input, and the Wine-vs-Windows differences you must not
"fix" in app code.

## 2. The loop

```sh
x86_64-w64-mingw32-g++ -O2 -std=c++17 -municode -mwindows -static main.cpp -o /tmp/app.exe
cwt start --size 1280x800
cwt launch /tmp/app.exe                       # prints the window's frame and client rects
cwt shot /tmp/s.png --window "Title"          # then Read /tmp/s.png
cwt click X Y --window "Title"                # X Y relative to the client area
cwt key ctrl+s
cwt type "text" --window "Title"
cwt shot /tmp/s2.png --window "Title" --client
cwt close x --force                           # after a rebuild, then launch again
cwt stop
```

- Every command prints `ok: …` or `cwt: error: …` with the reason, such as the list of visible
  windows or the app's log tail.
- Timing-sensitive input (games, held keys): use `cwt seq` with a step list, as in the example
  after this list. Each separate `cwt` call adds about 100 ms.
- To watch animation, capture frames with `--sheet` (example after this list), then Read
  `DIR/sheet.png`.
- `cwt shot --raw` shows what Wine drew without the Windows 11 layer. `cwt start --look classic`
  switches the look off.
- App output: `cwt logs`. Crashes: relaunch with `--debug err+all,+seh`.

```sh
cwt seq "down d; sleep 0.6; up d; click 600 300" --window "Title"
cwt frames /tmp/f --count 6 --interval 0.2 --window "Title" --client --sheet
```

## 3. Reporting

Describe what the screenshots show against what the code should draw, and send the user the
relevant screenshot. Say that the check ran under Wine with a Windows 11 look, and do a final
check on real Windows for anything font-metric-tight or DirectComposition-based.
