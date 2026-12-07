# Index

## For people

- [ARCHITECTURE.md](ARCHITECTURE.md): components, contracts, dependency rules, flow of one run
- [CONFIGURATION.md](CONFIGURATION.md): `nwntf.json` in short
- [MCP.md](MCP.md): the MCP server, its tools and how to register it
- [examples/smoke-minimal](../examples/smoke-minimal/README.md): the smallest complete test
- [examples/nui-window](../examples/nui-window/README.md): a NUI window driven by requested input

## Skills (for agents)

| Skill | Use it for |
|---|---|
| [nwn-test](../skills/nwn-test/SKILL.md) | Entry point: setup check, which skill next, report format |
| [nwn-test-smoke](../skills/nwn-test-smoke/SKILL.md) | From a module to a PASS: bot, build, run, judge |
| [nwn-test-window](../skills/nwn-test-window/SKILL.md) | NUI windows: one shot per state, window checks, UI scale |
| [nwn-test-input](../skills/nwn-test-input/SKILL.md) | Real clicks, hover, drag, wheel, typing and keys into the own client |
| [nwn-test-review](../skills/nwn-test-review/SKILL.md) | Open every frame, ANALYSIS.md + analysis_check, independent reviewer + review_check |
| [nwn-test-server](../skills/nwn-test-server/SKILL.md) | Run on the user's own server (NWNX, database, WSL, Docker) with `run.ps1 -Server` |

## References

| Reference | Content |
|---|---|
| [bot-api.md](../skills/nwn-test/references/bot-api.md) | Every bot library function and its log line |
| [pixel-protocol.md](../skills/nwn-test/references/pixel-protocol.md) | Signal codes, colours, run folder files |
| [config.md](../skills/nwn-test/references/config.md) | Config keys, profile, monitor, compilers, runner options |
| [troubleshooting.md](../skills/nwn-test/references/troubleshooting.md) | Symptom, cause, fix |
| [capabilities.md](../skills/nwn-test/references/capabilities.md) | What the framework is proven to drive (generated) |
| [writing-a-smoke-bot.md](../skills/nwn-test-smoke/references/writing-a-smoke-bot.md) | Bot layout, good smoke checks |
| [nui-windows.md](../skills/nwn-test-window/references/nui-windows.md) | Driving NUI windows from the bot |
| [screenshots.md](../skills/nwn-test-window/references/screenshots.md) | Shot files and what to look for |
| [input-actions.md](../skills/nwn-test-input/references/input-actions.md) | Request forms, coordinates, keys, timing |
| [sdl-guards.md](../skills/nwn-test-input/references/sdl-guards.md) | Injector guards and error codes |
| [server-block.md](../skills/nwn-test-server/references/server-block.md) | The `server` block keys, WSL and Docker examples |
