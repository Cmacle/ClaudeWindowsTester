# CLAUDE.md — ClaudeWindowsTester

This repo is a tool **for you**: `cwt` runs Win32 .exe files under Wine on a headless X server,
so you can see and drive Windows UI from a Linux sandbox. The full guide is
`docs/CLAUDE_GUIDE.md`. Read it before you test an app.

Minimum loop:

```sh
./cwt setup                                   # once per sandbox, about 1-3 min, idempotent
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

When changing this repo itself: `cwt` is one Python file with no dependencies beyond the
stdlib. The helpers are in `helpers/` (`winlist.c` is built to `~/.cwt/winlist.exe`, and
`makefonts.py` builds the Segoe UI stand-ins). Run `cwt selftest` after any change, and keep
the docs public-safe (no personal or private-project details).
