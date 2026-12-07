# nwn-test-framework

Automated tests for Neverwinter Nights: Enhanced Edition modules, written and run by AI agents.
A test starts its own game client on an isolated profile, a bot script inside a copy of the module
performs the steps, and the runner collects `PASS` / `FAIL` lines, screenshots and an exit code.
Mouse and keyboard input goes into the client's own event queue; the user's mouse and keyboard
are never used (if the client takes the foreground at start, it is handed back once).

## Start here

1. Clone this repository and copy `nwntf.example.json` to `nwntf.json` (game folder, script compiler, monitor).
2. Register the [MCP server](docs/MCP.md): it builds test modules, runs the game, gives one verdict per run and
   returns the screenshots. This is the main way to run tests, for any MCP client:

```
pip install -r requirements.txt
claude mcp add nwntf -- python <clone>/mcp_server/nwntf_mcp.py
```

3. Claude Code: the plugin brings the skills (how to write a test bot) and starts the same MCP server by itself.
   Set the environment variable `NWNTF_HOME` to the clone, then (skip the `claude mcp add` above):

```
/plugin marketplace add <owner>/nwn-test-framework
/plugin install nwn-test-framework@nwn-test-framework
```

Agents start at [skills/nwn-test/SKILL.md](skills/nwn-test/SKILL.md), people at [docs/INDEX.md](docs/INDEX.md).
Without MCP every step is also a command (`python tools/doctor.py` first); the skills list both.

Real input is pushed into the test client's own event queue by writing into that process (the game the runner
started, never another one). Antivirus software may flag this; see `skills/nwn-test-input/references/sdl-guards.md`.

## Requirements

- Windows 10 or 11, Windows PowerShell 5.1, Python 3
- Neverwinter Nights: Enhanced Edition (the client is the only game component needed); the module must load in
  single player, so one that needs NWNX, a database or a server will not run (docs/ARCHITECTURE.md, Limits)
- A NWScript compiler (neverwinter.nim tools)
## Layout

| Folder | Content |
|---|---|
| `mcp_server/` | MCP server: the main way to run tests |
| `skills/` | Agent skills: how to write a test |
| `docs/` | Architecture and configuration, for people |
| `runner/`, `nss/`, `input/` | The framework: runner, bot library, input injector |
| `tools/` | Command line tools; each prints its usage with `--help` |
| `examples/` | Small complete tests to copy |
| `suites/capability/` | Proof of what the framework can drive, built only on its public interface |
| `tests/` | Tests of the framework itself |

## Gates before every push

```
python tools/size_check.py
python tools/secret_scan.py
python -m unittest discover tests
```
Skill evals, each run a full Claude session on your own account: `claude plugin eval . --runs 1 --trust-plugin --scaffold`.
