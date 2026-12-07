# Configuration

The framework reads one file, `nwntf.json`, in the repository root. It is not committed; start from
`nwntf.example.json`, then check it:

```
python tools/doctor.py
```

The single source for every key, the test profile, the monitor choice, the supported compilers and the runner options
is [skills/nwn-test/references/config.md](../skills/nwn-test/references/config.md).

In short:

- `nwn_root`, `nwn_home`: the game install (the folder with `bin/win32/nwmain.exe`) and the game home folder (the one
  with `hak/`, `tlk/`, `modules/`; `-LinkHak` / `-Tlk` hard-link from it, so `profiles_dir` should be on its volume).
- `script_compiler`: neverwinter.nim `nwn_script_comp` (or the optional `mg`); see [SETUP.md](SETUP.md#script-compiler).
- `test_monitor`: `primary` or a display name such as `\\.\DISPLAY2` (the key is required). On the primary monitor
  the user's real mouse over the test window also reaches the game; a second monitor gives cleaner runs.
- `qualified_exe_sha256`: game builds admitted for real input; empty = input injection refused.
- `profiles_dir`, `runs_dir`: test profiles and run folders, relative to the folder of `nwntf.json`; not a drive
  root, not inside each other or the game folders. Every key except `server` is required.
