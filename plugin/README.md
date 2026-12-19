# cwt UI Tester (Claude Code plugin)

Adds the `desktop-ui-testing` skill. With it, Claude uses
[cwt](https://github.com/Cmacle/ClaudeWindowsTester) to run a Windows (Win32) desktop app's .exe
under Wine on a headless Linux display with a Windows 11-style look, so it can take
screenshots, click and type, and check its own work.

This plugin contains only instructions. **You install cwt yourself**, once per Linux machine,
container or sandbox, using the steps below. The skill never downloads or installs anything.

Made by Cmacle. Not affiliated with or endorsed by Microsoft, the Wine project or Anthropic.

## Install cwt 1.0.0

Requirements: Ubuntu 24.04 or similar with apt, Python 3.8+, git, and sudo or root.

1. Get the pinned version and check it. The commit ID below is a SHA-1 hash of every file in
   that version, so a matching ID means you have exactly the reviewed code:

   ```sh
   git clone https://github.com/Cmacle/ClaudeWindowsTester ~/cwt-repo
   cd ~/cwt-repo
   git checkout --detach 74dd1c759e3916c317725084e8e38e8dc66ef5ab
   test "$(git rev-parse HEAD)" = "74dd1c759e3916c317725084e8e38e8dc66ef5ab" && echo "cwt 1.0.0 verified"
   ```

2. Run setup. It installs these packages from your system's apt repositories: `wine64
   mingw-w64 xvfb xdotool imagemagick x11-utils ffmpeg fonts-open-sans fonts-liberation
   fonts-crosextra-carlito fonts-crosextra-caladea fonts-dejavu-core`, and these from PyPI:
   `fonttools pefile numpy pillow`. It then creates a Wine prefix in `~/.cwt` and links
   `/usr/local/bin/cwt`. It takes about 50 s the first time.

   ```sh
   ./cwt setup
   cwt selftest      # should end with: selftest: OK
   ```

Then ask Claude to work on your Windows app; the skill takes it from there.

## Install the plugin

```
/plugin marketplace add Cmacle/ClaudeWindowsTester
/plugin install cwt-ui-tester@cwt
```

License: GPL-3.0-or-later (see LICENSE at the repository root).
