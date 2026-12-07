# Configuration

## nwntf.json

One file in the repo root, not committed. Start from `nwntf.example.json`. Check it with `python tools/config.py`
(prints the resolved JSON, exit 2 names the bad key) or `python tools/doctor.py`. Every key is required.

| Key | Type | Meaning |
|---|---|---|
| `nwn_root` | path | Game install folder; the runner starts `<nwn_root>/bin/win32/nwmain.exe` |
| `nwn_home` | path | The user's game home folder; `-LinkHak` and `-Tlk` hard-link files from its `hak/` and `tlk/` (read only) |
| `script_compiler` | path or command | NWScript compiler used by `make_test_mod.py` (see Compilers) |
| `test_monitor` | string | `primary` or a display device name such as `\\.\DISPLAY2` (in JSON: `"\\\\.\\DISPLAY2"`) |
| `qualified_exe_sha256` | list of 64-hex strings | Game builds admitted for real input (`-Clicks sdl`); may be empty |
| `profiles_dir` | path | Where test profiles live; relative = against the folder of `nwntf.json` |
| `runs_dir` | path | Where run folders go; relative = against the folder of `nwntf.json` |
| `server` | object, optional | The user's own game server for `run.ps1 -Server`; keys in `../../nwn-test-server/references/server-block.md` |

Example (`nwntf.example.json`):

```
{
  "nwn_root": "C:/Games/Neverwinter Nights",
  "nwn_home": "C:/Games/NWN-home",
  "script_compiler": "C:/Tools/neverwinter/nwn_script_comp.exe",
  "test_monitor": "primary",
  "qualified_exe_sha256": [],
  "profiles_dir": "profiles",
  "runs_dir": "runs"
}
```

## Profile

`-Profile <name>` is a folder name under `profiles_dir`, never a path. It is the client's `-userdirectory`, so the
test never reads or writes the user's own game home. On first use it gets `settings.tml` from `runner/profile-template`.
Each run patches window size, position, UI scale and language, copies the module to `modules/<Module>.mod`, copies
`-Hak` files (removed after the run), hard-links `-LinkHak` / `-Tlk` names from `nwn_home`, and clears `logs/`.
Every run also empties `database/`, `localvault/`, `servervault/`, `saves/`, `currentgame/`, `temp/`, `tempclient/` and
`dmvault/` (log line `profile state cleared: ...`): campaign DBs and characters never carry over, so a bot cannot pass
on an earlier run's data, and a persistence test across two runs is not possible. Kept: `settings.tml`, `nwn.ini`,
`nwnplayer.ini`, `cryptographic_secret`, caches, `override/`, `development/`. A state folder that is a link stops the run.
The UI scale found before the run is written back afterwards.
One run per profile at a time: a lock file `.nwntf.lock` in the profile; use two profiles for two parallel runs.

## Monitor

The default is `primary`. When the test window is on the primary monitor, the user's real mouse moving over it also
reaches the game, and a click into it makes it the foreground window (with `-Clicks sdl` that stops the run with
`FAIL input_touched_user`). A second monitor, or leaving the test window alone during the run, gives cleaner runs.
`doctor.py` warns when `test_monitor` is the primary display. The window is placed at the monitor's work area + 20 px
unless `-X` / `-Y` are given.

## Compilers

`make_test_mod.py` picks the mode from the compiler file name:

- neverwinter.nim `nwn_script_comp`: called as `-c -d <out> --root <nwn_root> --userdirectory <nwn_home> <files>`;
  every script of the module is unpacked next to the added ones so includes resolve.
- `mg` (file stem `mg`): `mg --json compile <out.mod>` with `NWN_ROOT` / `NWN_HOME` set; only the added scripts must
  compile, a module script that fails keeps its old `.ncs`.

Only scripts with `void main` or `int StartingConditional` are compiled; the include files are added as source.

## Runner options

```
powershell -ExecutionPolicy Bypass -File runner/run.ps1 -Profile <name> -Module <name> -Mod <file.mod> [-Hak a.hak,b.hak]
  [-LinkHak name,..] [-Tlk name,..] [-Language en] [-Out <dir>] [-Scale 1.3] [-Width 1280 -Height 960] [-X px -Y px]
  [-Timeout 300] [-Clicks dry|sdl] [-Server] [-SdlPlan plan.json] [-ShotPattern '<regex with (?<code>\d+)>'] [-Diag [-Every 15]]
```

| Option | Default | Meaning |
|---|---|---|
| `-Module` | required | Module name the client loads (`+TestNewModule <name>`); a plain name (letters, digits, `_ . -`) |
| `-Mod` | required | The test copy from `make_test_mod.py` |
| `-Hak` / `-LinkHak` / `-Tlk` | none | HAK files to copy; HAK and TLK names to hard-link from `nwn_home` |
| `-Language` | unchanged | Language override written into the profile's `settings.tml` |
| `-Out` | `<runs_dir>/<module>_<profile>_ui<scale>_<w>x<h>` | Run folder, emptied at start |
| `-Scale` | `1.0` | UI scale of the client, a dot decimal such as `1.0` or `1.3` |
| `-Width`, `-Height` | 1280, 960 | Windowed client size |
| `-Timeout` | 300 | Seconds before the runner gives up; when passed, also the wait for the first code (else 120) |
| `-Clicks` | none | `dry` or `sdl` (see the `nwn-test-input` skill) |
| `-Server` | off | Run on the server of the `server` block with `+connect` (skill `nwn-test-server`) |
| `-Diag` | off | Periodic frames, full bursts, film; `-Every`, `-Frames`, `-Record` tune them |

The runner calls its Python helpers with `$env:NWNTF_PYTHON` when set (the MCP server sets it to its own interpreter),
else `python` from PATH; that Python needs psutil and Pillow (`doctor.py` checks it).
