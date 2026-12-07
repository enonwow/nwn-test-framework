# SDL injector guards

`-Clicks sdl` sends the actions of one bot request (a text request: click, End, nHover Backspace, text chunks) as batches
to ONE `input/sdl_input.py` process (wrapping `input/own_child.py`); every batch is checked on its own. It pushes events into the
SDL queue of the one client the runner started, by calling that client's own `SDL_GetWindowID` / `SDL_PushEvent`.
No system input, no cursor move, no window activation. Every guard below fails closed: the action is refused and the
runner logs `sdl <action> x,y FAILED: <code> submitted <bool> receipt <json>`. `submitted true` means some events may
already be queued; do not assume the action did nothing. A request refused before its first event says
`submitted False receipt {"eventsQueued":0,"outcome":"not_started"}`. Any refused or skipped request fails the run:
`FAIL input_refused: <n> failed, <m> skipped`, exit 1.

## What is checked on every action

| Guard | Error code |
|---|---|
| A policy file exists (the runner writes it per run, UTF-8 with or without BOM) | `virtual_sdl_not_operator_enabled`, `virtual_sdl_policy_file`, `virtual_sdl_policy_shape` |
| The injector reads the clone's `nwntf.json` itself (not the caller's values) | `virtual_sdl_config_unreadable` |
| The REAL process command line has exactly one `-userdirectory <dir>`, `<dir>` under `profiles_dir` | `virtual_sdl_not_a_framework_profile` |
| ... and is exactly `-userdirectory <dir> +TestNewModule <module>` or `+connect <address> [+password <pw>]` after it | `virtual_sdl_unexpected_arguments` |
| That `<dir>` is the policy's `user_dir` and the request's profile | `virtual_sdl_profile_not_admitted`, `own_child_expected_profile_mismatch`, `own_child_arguments_or_profile_mismatch` |
| The process is the one the runner started (pid, parent, start time, exe, command line) | `own_child_parent_or_executable_mismatch`, `own_child_creation_vs_launch_mismatch`, `virtual_sdl_process_reused`, `virtual_sdl_process_times` |
| The window is on the configured monitor; primary only when admitted | `virtual_sdl_monitor_not_admitted` |
| The window is visible, not minimised, enabled, responding | `virtual_sdl_window_not_ready`, `virtual_sdl_window_missing` |
| The client size did not change since the run started | `virtual_sdl_size_changed`, `virtual_sdl_identity_or_geometry_changed` |
| The exe hash equals the policy hash and is in `qualified_exe_sha256` of `nwntf.json` (`tools/qualify.py` runs skip the list with `NWNTF_QUALIFY_RUN=1`; the profile check still applies) | `virtual_sdl_unqualified_executable` |
| The exe is x64 and exports the SDL functions unchanged | `virtual_sdl_requires_x64`, `virtual_sdl_required_exports_missing`, `virtual_sdl_function_bytes_changed`, `virtual_sdl_function_not_allowlisted` |
| One injector per profile at a time | `virtual_sdl_profile_busy`, `virtual_sdl_mutex_failed` |
| Request journal: no duplicate id, no request after one with unknown outcome | `virtual_sdl_duplicate_request_no_retry`, `virtual_sdl_previous_outcome_unknown_restart_owned_client`, `virtual_sdl_previous_process_must_be_closed`, `virtual_sdl_journal_invalid` |
| Request shape | `virtual_sdl_outside_client`, `virtual_sdl_unknown_action`, `virtual_sdl_key_not_allowed`, `virtual_sdl_wheel_limit`, `virtual_sdl_step_limit`, `virtual_sdl_text_limit_16_codepoints`, `virtual_sdl_text_invalid_use_key_for_controls`, `virtual_sdl_unexpected_drag_fields`, `virtual_sdl_unexpected_action_field`, `virtual_sdl_request_id_invalid`, `sdl_input_hold_invalid`, `sdl_input_pause_invalid`, `sdl_input_request_invalid` |
| Deadline per action, no retry | `virtual_sdl_action_deadline_no_retry`, `virtual_sdl_call_pending_no_retry` |
| Remote call results | `virtual_sdl_event_filtered_or_failed`, `virtual_sdl_window_id_invalid`, `virtual_sdl_open_process`, `virtual_sdl_read_failed`, `virtual_sdl_event_write_failed`, `virtual_sdl_thread_failed`, `virtual_sdl_result_failed` |

Other codes (`virtual_sdl_pe_*`, `virtual_sdl_export_*`, `virtual_sdl_unmapped_rva`, `virtual_sdl_forwarded_export`,
`virtual_sdl_allocation_failed`, `virtual_sdl_bad_event_buffer`, `virtual_sdl_module_query`, `virtual_sdl_host_requires_x64`)
mean the exe or the host Python is not what the injector supports.

## What to do

- Request shape codes: fix the `StClick` call (see input-actions.md).
- `virtual_sdl_size_changed`, `virtual_sdl_window_not_ready`: someone resized or minimised the test window; rerun.
- `..._no_retry`, `virtual_sdl_previous_outcome_unknown_restart_owned_client`: a button or key may still be held
  (journal state `pending`); the injector blocks further input to that client. Let the run end; the next run starts a
  new client. A failure with nothing pushed, or whose release was accepted, is state `failed` and later requests go on.
- After a failure that may have left a press held, the injector sends a best-effort release; the receipt field
  `release` is `sent`, `refused` or `failed: <code>` (no field when nothing was held).
- `virtual_sdl_previous_process_must_be_closed`: the client of an interrupted request still runs; close it (only
  this profile's client). A journal of a client that is gone (pid ended or reused) is cleared by itself.
- `python_unsupported: ...`: the injector needs 64-bit Python 3.10+ (`NWNTF_PYTHON`, doctor item `path_python`).
- `virtual_sdl_unqualified_executable`, `virtual_sdl_function_*`: the game was updated; the build must be qualified
  again with `tools/qualify.py` (see the skill).
- Never retry by another route (system input, another tool, the user's mouse). Report the code.

## Antivirus

To call `SDL_PushEvent` inside the client, the injector opens the test client's process (`OpenProcess`), writes the
event into it (`VirtualAllocEx`, `WriteProcessMemory`, data only) and starts a remote thread there
(`CreateRemoteThread`). Antivirus and endpoint protection software may treat this as process injection.

- Symptoms: `sdl ... FAILED:` with `virtual_sdl_open_process`, `virtual_sdl_allocation_failed`,
  `virtual_sdl_event_write_failed`, `virtual_sdl_thread_failed`, `virtual_sdl_read_failed` or `virtual_sdl_result_failed`;
  the client killed during a request (`FAIL client_exited`); a security alert naming `python.exe` and `nwmain.exe`;
  `-Clicks dry` runs fine.
- Fix: tell the user; only the user changes security settings. The narrowest exclusion is the Python interpreter that
  runs `input/sdl_input.py` (`NWNTF_PYTHON`, else `python` on PATH) acting on `<nwn_root>/bin/win32/nwmain.exe`, or
  the clone's `input/` folder. Many products only allow a folder or process exclusion; the user decides.
- Never disable the protection yourself and never retry by another input route.

## Around the injector (runner)

- Before and after each request and plan batch the runner logs the user's cursor and foreground window, twice 200 ms
  apart (log only). On every poll of the run (every mode) and around each request it stops the run with
  `FAIL input_touched_user` if the test client is the foreground window.
- The policy file and the profile's `.nwntf-input-journal.json` are removed at the end of the run.
- On the primary monitor the runner admits the monitor for the run (`allow_primary`); the user's real mouse can still
  reach that window. `doctor.py` warns about it.
