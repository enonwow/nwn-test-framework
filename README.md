# nwn-test-framework

Automated tests for Neverwinter Nights: Enhanced Edition modules, written and run by AI agents. A test starts its own
game client on an isolated profile, a bot script inside a test copy of the module performs the steps, and the runner
collects `PASS` / `FAIL` lines, screenshots and an exit code that is the verdict. Input goes into the test client's
own event queue; the user's mouse and keyboard are never used. License: [MIT](LICENSE).

## Requirements

- Windows 10 or 11 with Windows PowerShell 5.1; Python 3.10 or newer, 64-bit
- Neverwinter Nights: Enhanced Edition, a current 8193.3x build with NUI; proven builds: the header of
  [capabilities.md](skills/nwn-test/references/capabilities.md); details in [docs/SETUP.md](docs/SETUP.md)
- A NWScript compiler: `nwn_script_comp` from neverwinter.nim
- Modules that need NWNX, a database or a server: your own server ([skills/nwn-test-server](skills/nwn-test-server/SKILL.md))

## Install: pick one path

Plugin path (Claude Code: skills and MCP server):

1. `git clone https://github.com/<owner>/nwn-test-framework`, then in the clone `python -m pip install -r requirements.txt`
2. Set the user environment variable `NWNTF_HOME` to the clone and restart Claude Code
3. `/plugin marketplace add <owner>/nwn-test-framework`, then `/plugin install nwn-test-framework@nwn-test-framework`

Manual path (any agent; MCP optional):

1. Clone and `python -m pip install -r requirements.txt` as above
2. Optional: `claude mcp add nwntf -- python <clone>/mcp_server/nwntf_mcp.py` (other clients: [docs/MCP.md](docs/MCP.md))
3. Agents start at [skills/nwn-test/SKILL.md](skills/nwn-test/SKILL.md), people at [docs/INDEX.md](docs/INDEX.md)

The plugin's copy and the clone can drift: update both together ([docs/SETUP.md](docs/SETUP.md)). Antivirus may flag
the input injector: [sdl-guards.md](skills/nwn-test-input/references/sdl-guards.md#antivirus).

## First run (PowerShell, in the clone)

```
copy nwntf.example.json nwntf.json   # then set nwn_root, nwn_home, script_compiler: docs/CONFIGURATION.md
python tools/doctor.py               # repeat until no DOCTOR FAIL line
$src = "<nwn_root>\data\mod\Contest Of Champions 0492.mod"   # any stock module; the path may have spaces
python tools/qualify.py --module $src   # starts the game once; needed for real input and server mode
python tools/make_test_mod.py --module $src --bot examples/smoke-minimal/smoke_bot.nss --entry smoke_bot --out runs/mods/smoke.mod
powershell -ExecutionPolicy Bypass -File runner/run.ps1 -Profile smoke -Module smoke -Mod runs/mods/smoke.mod
$LASTEXITCODE                         # 0 = PASS; the FAIL lines above and runs\smoke_smoke_ui1.0_1280x960\result.txt say why
```

Then open every `.png` of the run folder. `-Module` is a plain name without spaces. A run folder left by an older
runner (no `.nwntf-run` marker) is refused, never emptied: add `-Out runs/<new name>`. The same steps through MCP and
the report format: [skills/nwn-test-smoke](skills/nwn-test-smoke/SKILL.md).

## MCP or command line

The MCP tools cover doctor, build, run, status with the verdict, frames and the capability matrix. Qualifying a build,
click marks (`tools/click_marks.py`), `-ShotPattern` and the review gates (`analysis_check.py`, `review_check.py`) are
command line only. What `result.txt` and the FAIL codes mean: [fail-codes.md](skills/nwn-test/references/fail-codes.md).

## Layout and gates

`mcp_server/` MCP server; `skills/` agent skills; `docs/` for people; `runner/`, `nss/`, `input/` the framework;
`tools/` command line tools (`--help` each); `examples/` tests to copy; `suites/capability/` what input can drive;
`tests/` tests of the framework. Before a push: `python tools/size_check.py`, `python tools/secret_scan.py`,
`python -m unittest discover tests`. Skill evals (paid sessions): [docs/EVALS.md](docs/EVALS.md).
