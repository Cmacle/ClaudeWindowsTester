# Contributing to cwt

Thanks for helping. Contributions from people and from AI agents are both welcome.

## The most useful contribution: rendering comparisons

cwt's Windows 11 look was tuned without access to real Windows, so the best way to improve
it is a side-by-side comparison of the same window on real Windows 11 and under cwt.

1. Build the controls gallery (or your own app) with MinGW:

   ```sh
   x86_64-w64-mingw32-windres examples/controls.rc -O coff -o /tmp/controls.res
   x86_64-w64-mingw32-g++ -O2 -static -mwindows examples/controls.cpp /tmp/controls.res \
       -o controls.exe -lcomctl32 -luxtheme -lgdi32
   ```

2. On **Windows 11**, at **100% display scaling**, with the default **light** theme and
   default accent colour, run `controls.exe` and take a screenshot of the window (Win+Shift+S,
   window mode). Note the Windows build from `winver`, for example 23H2 / 22631.4602.
3. Under cwt, capture the same window:

   ```sh
   cwt start --size 1280x800
   cwt launch controls.exe
   cwt shot cwt.png --window "Controls Gallery"
   ```

4. Open a **Rendering difference** issue with both screenshots and a short list of what differs
   (colours, sizes, spacing, corner radius, glyphs, fonts). Exact values help most: a pixel
   colour such as `#F0F0F0`, or "button is 23 px tall on Windows, 24 px under cwt".

Differences that come from Wine itself and can't be fixed in cwt are listed in
[docs/CLAUDE_GUIDE.md](docs/CLAUDE_GUIDE.md#wine-vs-real-windows) (for example, Segoe UI is a
stand-in font). Reports about them are still welcome if you've found a workaround.

## Fixing a difference

Where things live:

| What | Where |
|---|---|
| Control visuals (buttons, checkboxes, scroll bars, tabs, …) | `helpers/maketheme.py` |
| System colours, fonts, window metrics | `helpers/win11reg.py` (and the theme's `[SysMetrics]` in `maketheme.py`) |
| Title bar, caption buttons, borders, corners, shadows, menus, wallpaper | `helpers/dwm.py` |
| Taskbar | `helpers/taskbar.cpp` |
| Maximize geometry and work area | `helpers/cwthook.c` |
| DWM attributes (dark title bar, caption colours, corners) | `helpers/dwmshim.c` + `helpers/dwm.py` |

Before opening a pull request:

- Run `cwt selftest`. It must print `selftest: OK`.
- Look at `examples/controls.cpp` under both looks (`cwt start` and `cwt start --look classic`).
- Include a before/after screenshot of what you changed. If you have one, include the real
  Windows screenshot it now matches.
- If you change commands or setup, update `plugins/cwt-ui-tester/skills/desktop-ui-testing/SKILL.md`
  and bump the plugin's `version`.
- Never commit files from Windows or Wine (themes such as `aero.msstyles`, Segoe UI or other
  Microsoft fonts, Windows icons or logos). cwt generates everything it needs at setup time.
- Keep `plugins/cwt-ui-tester/` to Markdown, JSON and PNG only. Anthropic's plugin directory
  refuses scripts and programs there.

## AI agents

If an AI agent wrote or helped write your change, say so in the pull request and paste the
`cwt selftest` output. Agents can't run real Windows, so their pull requests should fix a
difference that someone has already shown with a real Windows screenshot, or fix a bug they
can reproduce under cwt.

## License

By contributing you agree that your contribution is licensed under the project's license,
GPL-3.0-or-later (see [LICENSE](LICENSE)).
