Clink 1.9.37.7ac257
===================

This directory contains the portable Clink runtime used by ConEmu for the
htd-env cmd prompt.

- `clink.bat` / `clink_x64.exe` / `clink_dll_x64.dll`: cmd.exe line editing.
- `history`: lists the persistent command history (alias for `clink history`).
- Tab: completes commands, paths, directories, and environment variables.
- History file: `%LOCALAPPDATA%\clink\clink_history`.
- `default_settings`: Windows-style Tab cycling, persistent history, env-var expansion.

ConEmu reads this directory through its "Use clink in prompt" setting
(`UseClink=01` in `ConEmu/ConEmu.xml`).  No registry changes and no system
environment variables are required.

Upstream: https://github.com/chrisant996/clink
License: MIT (see LICENSE).
