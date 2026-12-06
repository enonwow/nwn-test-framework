# Architecture

nwn-test-framework runs tests of Neverwinter Nights: Enhanced Edition modules in a real game client. An AI agent writes
a bot script, the framework builds a test copy of the module, starts its own client on an isolated profile, and judges
the log and the screenshots. The user's mouse, keyboard and window focus are never used as an input channel.

## Components and contracts

| Component | Where | Contract |
|---|---|---|
| Skills | `skills/` | Agent instructions. Entry: `skills/nwn-test/SKILL.md`. They call tools by command line only. |
| Bot API | `nss/` (`lib_selftest` + `st_core`, `st_shot`, `st_click`, `st_text`) | NWScript included by the bot. Writes `<PREFIX> PASS\|FAIL <name> \| info`, `SUMMARY`, `shot <name> code <N>` and `click ...` lines to the client log; shows pixel codes; queues input requests in the campaign DB `st_click`. |
| Module Builder | `tools/make_test_mod.py` (`erf.py`, `gff.py`) | In: source module, bot scripts, entry resref. Out: a test copy with `nss/*.nss`, the bots and the generated `st_boot` as `Mod_OnClientEntr` (original handler first, then the bot). The source is never modified (SHA-256 checked). |
| Environment | `nwntf.json`, `tools/config.py`, `tools/doctor.py`, `runner/lib/profile.ps1` | Config keys, monitor, game exe; one isolated profile per run with a lock file. `doctor.py` is read only; `qualify.py` admits a game build for input after one passing `-Clicks sdl` run. |
| Runner | `runner/run.ps1` | The only component that starts and stops the game client. Places the window, reads pixel codes, calls Capture and the Input Injector, copies logs, exits 0 (done signalled, every shot has a frame) or 1. |
| Capture | `runner/lib/signal.ps1`, `runner/lib/win32.ps1` | PrintWindow of the client area: `sig_<code>.png`, bursts, periodic frames, film via ffmpeg. No input APIs. |
| Input Injector | `input/` (`sdl_input.py`, `own_child.py`, `own_virtual_sdl.py`, `sdl_*.py`) | The only component that touches game input: SDL events into the queue of the runner's own client, after identity, policy, monitor, size and exe-hash guards. Called once per action with JSON on stdin; answers one JSON line. |
| Results | `tools/result_from_log.py`, `runner/lib/postcheck.ps1` | `result.txt` and `RESULT PASS\|FAIL` from the bot lines; runner postcheck lines `POSTCHECK`, `FAIL runner_done`, `FAIL input_touched_user`. |
| Checks | `tools/log_errors.py`, `tools/shots_check.py`, `tools/click_marks.py` | Engine and script errors in logs; every shot line has its frame; click points drawn on shots. |

Gates for the repository itself: `tools/size_check.py`, `tools/secret_scan.py`, `tests/`.

## Dependency rules

- Only the Runner starts or stops the game client. Tools and skills never start `nwmain`.
- Only the Input Injector touches game input, and only for the client the Runner started on that run's profile.
- The Runner reads the user's cursor and foreground window for its log and the `input_touched_user` check; once after
  start, when the new client took the foreground, it hands the foreground back to the window that had it.
- Tools are called by command line; each prints its usage with `--help` and reports with a fixed line prefix and an exit
  code (0 pass, 1 fail, 2 usage).
- The bot talks to the Runner only through the log, the pixel code and the `st_click` campaign database.
- Skills depend on the public interface only: tool command lines, runner parameters, the Bot API, file names.

## Flow of one run

```mermaid
flowchart LR
  A[Agent with skills] -->|writes| B[Bot .nss]
  B --> C[make_test_mod.py]
  M[Source module] --> C
  C -->|test copy .mod| R[run.ps1 Runner]
  E[nwntf.json + profile] --> R
  R -->|starts, places, closes| G[Own game client]
  G -->|pixel code| R
  R -->|PrintWindow| S[Shots sig_N.png]
  G -->|st_click requests| R
  R -->|JSON per action| I[Input Injector]
  I -->|SDL_PushEvent| G
  G -->|client and engine logs| L[Run folder]
  S --> L
  L --> T[result_from_log / log_errors / shots_check / click_marks]
  T -->|PASS or FAIL lines| A
```

## Not available yet

Capability suite (`suites/capability`, which generates `skills/nwn-test/references/capabilities.md`) and shot review tools.
