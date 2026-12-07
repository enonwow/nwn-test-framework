# Architecture

nwn-test-framework runs tests of Neverwinter Nights: Enhanced Edition modules in a real game client. An AI agent writes
a bot script, the framework builds a test copy of the module, starts its own client on an isolated profile, and judges
the log and the screenshots. The user's mouse, keyboard and window focus are never used as an input channel.

## Layers

| Layer | What | Depends on |
|---|---|---|
| 4. Agent entry | Skills (how to write a test) and the MCP server (how to run one) | layer 3 or the layer 2 command lines |
| 3. Clients of the framework | MCP server, capability suite, review gates | the public interface of layer 2 only |
| 2. Framework | Runner, Bot API, Module Builder, Environment, Results, Checks | layer 1 |
| 1. Game access | Capture and Input Injector, used only by the Runner | the game client |

The MCP server sits above the framework: it holds no test logic and calls the same command lines an agent would.
It is the preferred way to run a test; the command lines stay as the contract underneath and as the fallback.

## Components and contracts

| Component | Where | Contract |
|---|---|---|
| MCP server | `mcp_server/nwntf_mcp.py` | Tools `doctor`, `build_test_module`, `run_start`, `run_status`, `run_frames`, `run_frame`, `capabilities` over stdio; see [MCP.md](MCP.md). Wraps command lines only. |
| Skills | `skills/` | Agent instructions. Entry: `skills/nwn-test/SKILL.md`. They name the MCP tool and the command line of every step. |
| Capability suite | `suites/capability/` | Bots and one run that prove what real input can drive; generates `skills/nwn-test/references/capabilities.md`. |
| Review | `tools/analysis_check.py`, `tools/review_check.py` | Gates for `ANALYSIS.md` and the independent `REVIEW.md` of a run's frames. |
| Bot API | `nss/` (`lib_selftest` + `st_core`, `st_shot`, `st_click`, `st_text`) | NWScript included by the bot. Writes `<PREFIX> PASS\|FAIL <name> \| info`, `SUMMARY`, `shot <name> code <N>` and `click ...` lines to the client log; shows pixel codes; queues input requests in the campaign DB `st_click`. |
| Module Builder | `tools/make_test_mod.py` (`erf.py`, `gff.py`) | In: source module, bot scripts, entry resref. Out: a test copy with `nss/*.nss`, the bots and the generated `st_boot` as `Mod_OnClientEntr` (original handler first, then the bot); `st_boot` logs the build id (also in `<out>.id`). The source is never modified (SHA-256 checked). |
| Environment | `nwntf.json`, `tools/config.py`, `tools/doctor.py`, `runner/lib/profile.ps1` | Config keys, monitor, game exe; one isolated profile per run with a lock file. `doctor.py` is read only; `qualify.py` admits a game build for input after one passing `-Clicks sdl` run. |
| Runner | `runner/run.ps1` | The only component that starts and stops the game client. Puts the client in a kill-on-close job (it dies with the runner), places the window, reads pixel codes, calls Capture and the Input Injector, copies logs; its exit code is the verdict (bot checks, frames, input requests, log errors), last line of `runner.log`. |
| Capture | `runner/lib/signal.ps1`, `runner/lib/win32.ps1` | PrintWindow of the client area: `sig_<code>.png`, bursts, periodic frames, film via ffmpeg. No input APIs. |
| Input Injector | `input/` (`sdl_input.py`, `own_child.py`, `own_virtual_sdl.py`, `sdl_*.py`) | The only component that touches game input: SDL events into the queue of the runner's own client, after identity, policy, monitor, size and exe-hash guards; it reads `nwntf.json` itself and admits only a client whose real command line has `-userdirectory` under `profiles_dir` and whose exe sha256 is qualified. Called once per bot request (or `-SdlPlan` step) with the JSON batches of that request on stdin; answers one JSON line per batch. |
| Server mode | `runner/lib/server.ps1`, the `server` block | `run.ps1 -Server`: status / start (wait for `ready_regex`) / deploy the test copy as `module_name`, `+connect <address>`, join (only the build id of `-Mod`), then the usual run; stops only a server this run started. One run per server address. Saves the slice of each server log written during the run as `nwserverLog<i>.txt` (1 = the bot log) and the command outputs as `server_<what>.log`. |
| Results | `runner/lib/postcheck.ps1`, `tools/result_from_log.py` | The runner's verdict in `result.txt` (line 1 `RESULT PASS\|FAIL fails= prefix= module_sha256= build=`, then every FAIL line) and `runner.log` (last line `RUNNER EXIT 0\|1`); the bot's tally in `bot_result.txt`. Codes: [fail-codes.md](../skills/nwn-test/references/fail-codes.md). |
| Checks | `tools/log_errors.py`, `tools/shots_check.py`, `tools/click_marks.py` | Engine and script errors in logs; every shot line has its frame; click points drawn on shots. |

Gates for the repository itself: `tools/size_check.py`, `tools/secret_scan.py`, `tests/` (unit tests, offline). In-game
fault injection: `tests/faults/run_all.ps1 -Module <src.mod> [-Case a,b] [-Out <dir>]` runs each case of
`tests/faults/cases.json` (a bot that must fail in a stated way) and checks the runner's exit code and its
`result.txt` lines; it starts the game (two cases stop before the client).

## Limits

What is proven, what is untested (Docker, VM, display scale above 100%, a single monitor) and the run rules
(profiles, run folder, persistence): [LIMITS.md](LIMITS.md).

## Dependency rules

- Only the Runner starts or stops the game client. Tools and skills never start `nwmain`.
- Only the Input Injector touches game input, and only for the client the Runner started on that run's profile.
- The Runner reads the user's cursor and foreground window for its log and the `input_touched_user` check; once after
  start, when the new client took the foreground, it hands the foreground back to the window that had it.
- Tools are called by command line; each prints its usage with `--help` and reports with a fixed line prefix and an exit
  code (0 pass, 1 fail, 2 usage).
- The bot talks to the Runner only through the log, the pixel code and the `st_click` campaign database.
- Skills, the MCP server and the capability suite depend on the public interface only: tool command lines, runner
  parameters, the Bot API, file names. None of them imports framework code.

## Flow of one run

```mermaid
flowchart LR
  A[Agent with skills] -->|writes| B[Bot .nss]
  A -->|tools| X[MCP server]
  X -->|command lines| C
  X -->|command lines| R
  X -->|command lines| T
  T -->|VERDICT, frames| X
  B --> C[make_test_mod.py]
  M[Source module] --> C
  C -->|test copy .mod| R[run.ps1 Runner]
  E[nwntf.json + profile] --> R
  R -->|starts, places, closes| G[Own game client]
  G -->|pixel code| R
  R -->|PrintWindow| S[Shots sig_N.png]
  G -->|st_click requests| R
  R -->|JSON batches per request| I[Input Injector]
  I -->|SDL_PushEvent| G
  G -->|client and engine logs| L[Run folder]
  S --> L
  L --> T[result_from_log / log_errors / shots_check / click_marks]
  T -->|PASS or FAIL lines| A
```

