# Configuration

The framework reads one file, `nwntf.json`, in the repository root. It is not committed; start from
`nwntf.example.json`, then check it:

```
python tools/doctor.py
```

The single source for every key, the test profile, the monitor choice, the supported compilers and the runner options
is [skills/nwn-test/references/config.md](../skills/nwn-test/references/config.md).

In short:

- `nwn_root`, `nwn_home`: the game install and the game home folder (HAK and TLK files are hard-linked from it).
- `script_compiler`: neverwinter.nim `nwn_script_comp` or `mg`.
- `test_monitor`: `primary` (default) or a display name. On the primary monitor the user's real mouse over the test
  window also reaches the game; a second monitor gives cleaner runs.
- `qualified_exe_sha256`: game builds admitted for real input; empty = input injection refused.
- `profiles_dir`, `runs_dir`: test profiles and run folders, relative to the repository root.
