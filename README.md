# nwn-test-framework

Automated tests for Neverwinter Nights: Enhanced Edition modules, written and run by AI agents.
A test starts its own game client on an isolated profile, a bot script inside a copy of the module
performs the steps, and the runner collects `PASS` / `FAIL` lines, screenshots and an exit code.
Mouse and keyboard input goes into the client's own event queue; the user's mouse and keyboard
are never used (if the client takes the foreground at start, it is handed back once).

## Start here

Agents: [skills/nwn-test/SKILL.md](skills/nwn-test/SKILL.md). People: [docs/INDEX.md](docs/INDEX.md).
First command: `python tools/doctor.py`.

## Install the skills

```
/plugin marketplace add <owner>/nwn-test-framework
/plugin install nwn-test-framework@nwn-test-framework
```

The plugin gives the agent the skills. The tools run from a clone of this repository: clone it and fill in `nwntf.json` there.

Agents that are not Claude Code (or prefer tools to commands) use the [MCP server](docs/MCP.md).

Real input is pushed into the test client's own event queue by writing into that process (the game the runner
started, never another one). Antivirus software may flag this; see `skills/nwn-test-input/references/sdl-guards.md`.

## Requirements

- Windows 10 or 11, Windows PowerShell 5.1, Python 3
- Neverwinter Nights: Enhanced Edition (the client is the only game component needed)
- A NWScript compiler (neverwinter.nim tools)

## Layout

| Folder | Content |
|---|---|
| `skills/` | Agent skills: the entry point for agents |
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
