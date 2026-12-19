# windows-ui-tester (Claude Code plugin)

Adds the `windows-ui-testing` skill. When Claude builds or debugs a native Windows desktop app
from a Linux sandbox, the skill has it fetch and set up
[cwt](https://github.com/Cmacle/ClaudeWindowsTester). cwt runs the app's .exe under Wine with
a Windows 11 look, so Claude can see screenshots, click and type, and check its work.

This folder holds only the plugin's instructions; the tool's code is in the repository it
lives in.

Install:

```
/plugin marketplace add Cmacle/ClaudeWindowsTester
/plugin install windows-ui-tester@cwt
```

License: GPL-3.0-or-later (see LICENSE at the repository root).
