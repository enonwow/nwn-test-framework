# doctor: every line

`python tools/doctor.py` (MCP tool `doctor`) prints one `DOCTOR PASS|FAIL|WARN <item>: <detail>` line per item, then
`DOCTOR PASS|FAIL pass=<n> warn=<n> fail=<n>`; exit 1 on any FAIL. WARN does not block. It is read only: it starts no
game and runs no server command.

| Item | FAIL / WARN means | Fix |
|---|---|---|
| `config` | FAIL: `nwntf.json` missing, not JSON, or a key missing / empty / invalid | copy `nwntf.example.json`, fill it ([config.md](config.md)) |
| `game_exe` | FAIL: `nwn_root` does not hold `bin/win32/nwmain.exe`; the line names the usual install folders found on this machine | point `nwn_root` at the game install |
| `exe_qualified` | WARN: this build is not in `qualified_exe_sha256`; `-Clicks sdl` and `-Server` are refused | `python tools/qualify.py --module <any stock .mod>` (skill `nwn-test-input`); never add a sha by hand |
| `nwn_home` | FAIL: not a folder; the line names the usual Documents folders found | the game home folder (the one with `hak/`, `tlk/`, `modules/`) |
| `profiles_dir` | WARN: not on the volume of `nwn_home`, so `-LinkHak` / `-Tlk` cannot hard-link | move `profiles_dir` to that volume, or copy HAKs with `-Hak` |
| `server.qualified` | WARN: a `server` block exists but the build is not qualified: every `-Server` run stops with `input injection refused` | qualify first (single-player, any stock module) |
| `script_compiler` | FAIL: not found, or prints nothing to `--help` | path of `nwn_script_comp.exe` or `mg` ([config.md](config.md#compilers)) |
| `python` | FAIL: not Python 3.10 or newer, or 32-bit | install a 64-bit Python 3.10+ and run the tools with it |
| `PIL`, `psutil` | WARN: Pillow or psutil missing for this Python | `python -m pip install -r requirements.txt` |
| `mcp` | WARN: the `mcp` package is not importable: the command lines work, the MCP server does not start | `python -m pip install -r requirements.txt` |
| `path_python` | the interpreter the runner calls: `NWNTF_PYTHON`, else `python` on PATH. FAIL: none found. WARN: it lacks psutil or Pillow, or is too old | fix PATH, or set `NWNTF_PYTHON` |
| `powershell` | FAIL: Windows PowerShell 5.1 not found | the runner needs it |
| `ffmpeg` | WARN: not on PATH | only films (code 22 with `-Diag`) need it |
| `test_monitor` | FAIL: displays cannot be listed, or the name is not attached. WARN: it is the primary display, its display scale is not 100% (untested), or it is smaller than 1280x960 | a listed display name; `-Width` / `-Height` for a small one |
| `server.<key>` | only with a `server` block: FAIL: a command not found, a folder or file missing (`server.cdkey` shows only `set` / `not found`, never the path); WARN: a log not readable yet, `start` without `status` | [server-block.md](../../nwn-test-server/references/server-block.md) |

Fix every FAIL before a run. Do not edit `nwntf.json` keys the user owns (game paths, monitor) without asking.
