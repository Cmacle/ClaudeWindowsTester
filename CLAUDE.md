# CLAUDE.md — ClaudeWindowsTester

This repo is a tool **for you**: `cwt` runs Win32 .exe files under Wine on a headless X server,
so you can see and drive Windows UI from a Linux sandbox. The full guide is
`docs/CLAUDE_GUIDE.md`. Read it before you test an app.

Sessions default to a Windows 11 look. Apps get Windows 11 colours, fonts and metrics plus a
Windows 11-style theme. Screenshots add a DWM-like layer (title bar, rounded corners, shadows,
taskbar, wallpaper) painted in place, so coordinates don't change. `shot --raw` shows what Wine
drew; `start --look classic` turns it all off.

Minimum loop:

```sh
./cwt setup                                   # once per sandbox, about 50 s, idempotent
x86_64-w64-mingw32-g++ -O2 -std=c++17 -municode -mwindows -static app.cpp -o /tmp/app.exe
cwt start --size 1280x800
cwt launch /tmp/app.exe                       # prints the window's frame and client rects
cwt shot /tmp/s.png --window "Title"          # then Read /tmp/s.png to look at it
cwt click X Y --window "Title"                # X Y = client-area coordinates
cwt stop
```

Rules:
- Every command prints `ok: ...` on success or `cwt: error: ...` (exit 1) with the reason and,
  where useful, the list of visible windows or the app's log tail.
- Use `cwt seq` (one process) for anything timing-sensitive. Separate `cwt` calls add about
  100 ms each.
- Wine-only rendering artifacts (theme, slight font metric differences) are not app bugs. See
  the "Wine vs real Windows" table in the guide before you "fix" anything.

When changing this repo itself: `cwt` is one Python file using only the stdlib (the helpers it
imports use numpy/Pillow). The helpers are in `helpers/`. The guide's "How it works" section
maps each one: winlist, theme generator, taskbar, hook DLL, dwmapi shim, compositor, fonts. Run
`cwt selftest` after any change and check `examples/controls.cpp` under both looks. Keep the
docs public-safe (no personal or private-project details), and never commit Wine's or
Microsoft's theme files, fonts or logos.

The repo root is a Claude Code marketplace (`.claude-plugin/marketplace.json`). The plugin it
lists is `plugins/cwt-ui-tester/` (`plugins/cwt-ui-tester/.claude-plugin/plugin.json`, `plugins/cwt-ui-tester/skills/desktop-ui-testing/SKILL.md`).
Keep `plugins/cwt-ui-tester/` to Markdown, JSON and PNG only, with commands inside fenced code blocks: Anthropic's
directory refuses scripts, programs and CLAUDE.md files from unverified organizations. When
commands or setup steps change, update that SKILL.md, bump `version` in plugin.json, and run
`npx -y @anthropic-ai/claude-code plugin validate plugins/cwt-ui-tester --profile directory` and
`npx -y @anthropic-ai/claude-code plugin validate .`. Submit the `plugins/cwt-ui-tester` folder.

Maintainers: `scripts/collect_traffic.py` accumulates GitHub traffic (clones/views, which
GitHub keeps for only 14 days) into CSVs on the `traffic-stats` branch. A weekly scheduled run
does this; it needs push access to the repo.
