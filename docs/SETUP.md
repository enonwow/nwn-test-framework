# Setup

The README has the short version. This page has the details a fresh machine needs.

## Requirements

| Need | Detail |
|---|---|
| Windows 10 or 11 | Windows PowerShell 5.1 (built in); the runner is a `.ps1` |
| Python 3.10 or newer, 64-bit | `python -c "import sys; print(sys.version, sys.maxsize > 2**32)"` must print `True`. The input injector and the MCP server refuse a 32-bit Python. `doctor` checks it |
| Python packages | `python -m pip install -r requirements.txt` (psutil, Pillow, mcp), with the same `python` that runs the tools, the runner and the MCP server |
| Neverwinter Nights: Enhanced Edition | See "Game build" below |
| A NWScript compiler | See "Script compiler" below |
| Optional | A second monitor for the test window; ffmpeg on PATH (films only); your own server for NWNX or database modules |

## Game build

The bot library uses NUI and functions of newer builds (`NuiGetNthWindow`, `GetPlayerDeviceProperty`, campaign SQL).
NUI exists only in 8193.3x builds; use a current stable 64-bit build. What really decides it: `make_test_mod.py`
compiles the library against your game's own `nwscript.nss`, so a build that lacks a function stops with
`MAKE FAIL compile failed`. Only the build named in the header of
[capabilities.md](../skills/nwn-test/references/capabilities.md) has been run; everything else is unproven.

Stock modules for a first run ship with the game: `<nwn_root>/data/mod/*.mod`, for example
`Contest Of Champions 0492.mod`. The file path may contain spaces; the runner's `-Module` is a different thing: a plain
name (letters, digits, `_ . -`) under which the test copy is loaded.

## Script compiler

`nwn_script_comp.exe` from the neverwinter.nim tools (GitHub `niv/neverwinter.nim`, Releases, the Windows zip). Put
its path into `script_compiler` of `nwntf.json`. The alternative `mg` and how includes are found:
[config.md, Compilers](../skills/nwn-test/references/config.md#compilers).

## Two install paths

1. Claude Code plugin: clone, `python -m pip install -r requirements.txt`, set the user environment variable
   `NWNTF_HOME` to the clone, restart Claude Code, then `/plugin marketplace add <owner>/nwn-test-framework` and
   `/plugin install nwn-test-framework@nwn-test-framework`. The plugin brings the skills and starts the MCP server
   with `python` from PATH: that Python needs the packages, so the `pip install` is not optional.
2. Manual: clone, `python -m pip install -r requirements.txt`, optionally register the MCP server
   ([MCP.md](MCP.md)); agents read `skills/nwn-test/SKILL.md` from the clone.

Both paths need the clone: `nwntf.json`, the profiles, the run folders and every tool live there.

### Plugin copy and clone can drift

The plugin installs its own copy (skills and the MCP server file); the tools, the runner and `nwntf.json` come from
the clone in `NWNTF_HOME`. Update both together (`git pull` in the clone, then update the plugin), or the skills may
describe parameters the clone does not have yet, or the other way round.

## Before the first run

- Fill `nwntf.json` ([CONFIGURATION.md](CONFIGURATION.md)); `python tools/doctor.py` until it has no FAIL.
- One monitor works; the user's mouse over the test window also reaches the game, so leave it alone during a run.
- Antivirus software may flag the input injector (it writes into the test client's process):
  [sdl-guards.md, Antivirus](../skills/nwn-test-input/references/sdl-guards.md#antivirus).
- Real input (`-Clicks sdl`) and server mode need the game build qualified once: `python tools/qualify.py`.
