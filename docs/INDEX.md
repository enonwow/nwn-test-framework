# Index

## For people

- [SETUP.md](SETUP.md): requirements, game build, script compiler, the two install paths, plugin and clone drift
- [LIMITS.md](LIMITS.md): what is proven, what is untested (Docker, VM, display scale, a single monitor), run rules
- [EVALS.md](EVALS.md): skill evals and which need the game
- [ARCHITECTURE.md](ARCHITECTURE.md): components, contracts, dependency rules, flow of one run
- [CONFIGURATION.md](CONFIGURATION.md): `nwntf.json` in short
- [MCP.md](MCP.md): the MCP server, its tools and how to register it
- [examples/smoke-minimal](../examples/smoke-minimal/README.md): the smallest complete test
- [examples/nui-window](../examples/nui-window/README.md): a NUI window driven by requested input
- [suites/capability](../suites/capability/README.md): the capability suite that writes the matrix
- `tests/`: unit tests of the framework (`python -m unittest discover tests`, offline); `tests/faults/run_all.ps1
  -Module <src.mod> [-Case a,b] [-Out <dir>]`: in-game fault injection, each case of `tests/faults/cases.json` must fail the way it says

## Skills (for agents)

| Skill | Use it for |
|---|---|
| [nwn-test](../skills/nwn-test/SKILL.md) | Entry point: setup check, which skill next, report format |
| [nwn-test-smoke](../skills/nwn-test-smoke/SKILL.md) | From a module to a PASS: bot, build, run, judge |
| [nwn-test-window](../skills/nwn-test-window/SKILL.md) | NUI windows: one shot per state, window checks, UI scale |
| [nwn-test-input](../skills/nwn-test-input/SKILL.md) | Real clicks, hover, drag, wheel, typing and keys into the own client |
| [nwn-test-review](../skills/nwn-test-review/SKILL.md) | Open every frame, ANALYSIS.md + analysis_check, independent reviewer + review_check |
| [nwn-test-server](../skills/nwn-test-server/SKILL.md) | Run on the user's own server (NWNX, database; WSL proven, Docker and VM untested) with `run.ps1 -Server` |

## References

| Reference | Content |
|---|---|
| [doctor.md](../skills/nwn-test/references/doctor.md) | Every `doctor` line and its fix |
| [bot-api.md](../skills/nwn-test/references/bot-api.md) | Every bot library function and its log line |
| [pixel-protocol.md](../skills/nwn-test/references/pixel-protocol.md) | Signal codes, colours, run folder files |
| [config.md](../skills/nwn-test/references/config.md) | Config keys, profile, monitor, compilers, runner options |
| [troubleshooting.md](../skills/nwn-test/references/troubleshooting.md) | Symptom, cause, fix |
| [fail-codes.md](../skills/nwn-test/references/fail-codes.md) | `result.txt`, `runner.log`, every FAIL code, zero shots, `-Baseline` |
| [capabilities.md](../skills/nwn-test/references/capabilities.md) | What the framework is proven to drive (generated) |
| [writing-a-smoke-bot.md](../skills/nwn-test-smoke/references/writing-a-smoke-bot.md) | Bot layout, good smoke checks |
| [system-test-bot.md](../skills/nwn-test-smoke/references/system-test-bot.md) | A bot for one system of a module |
| [nui-windows.md](../skills/nwn-test-window/references/nui-windows.md) | Driving NUI windows from the bot |
| [screenshots.md](../skills/nwn-test-window/references/screenshots.md) | Shot files and what to look for |
| [input-actions.md](../skills/nwn-test-input/references/input-actions.md) | Request forms, coordinates, keys, timing |
| [sdl-guards.md](../skills/nwn-test-input/references/sdl-guards.md) | Injector guards, error codes, antivirus |
| [server-block.md](../skills/nwn-test-server/references/server-block.md) | The `server` block keys, WSL and (untested) Docker examples |
| [server-scripts.md](../skills/nwn-test-server/references/server-scripts.md) | Start, status and stop scripts, database, vaults |
| [server-run.md](../skills/nwn-test-server/references/server-run.md) | Order of a server run, joining, run folder files |
