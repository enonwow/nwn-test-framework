# Writing a smoke bot

## Start from the example

`examples/smoke-minimal/smoke_bot.nss` is complete:

```
#include "lib_selftest"

void main()
{
    object oPC = GetEnteringObject();
    SetLocalString(GetModule(), "ST_PREFIX", "SMOKE");
    StCheck("entering_is_pc", GetIsPC(oPC));
    StCheck("module_name_set", GetModuleName() != "", GetModuleName());
    StCheck("area_exists", GetIsObjectValid(GetFirstArea()));
    StDone();
}
```

Expected log lines: `SMOKE PASS entering_is_pc`, `SMOKE PASS module_name_set | <name>`, `SMOKE PASS area_exists`,
`SMOKE SUMMARY 3 checks, 0 FAIL`. Run it once unchanged against the target module: if it fails, the problem is the
setup, not your checks.

## Layout

- The bot is the `--entry` script; it runs as `OBJECT_SELF` = the module, after the module's own client-enter handler.
- First line of `main`: `SetLocalString(GetModule(), "ST_PREFIX", "<PREFIX>")`. Pick a short unique word in capitals.
- Steps that need time (the PC to arrive in an area, a heartbeat to run, a window to open) go into functions called
  with `DelayCommand`. `DelayCommand` needs a void call, so wrap checks in `void` functions.
- Every path ends in `StDone()`, called last on the timeline (after the longest delay).
- Helper scripts can be passed as more `--bot` files; only one is the `--entry`.

```
void Later(object oPC)
{
    StCheck("pc_in_area", GetIsObjectValid(GetArea(oPC)), GetTag(GetArea(oPC)));
    StDone();
}

void main()
{
    SetLocalString(GetModule(), "ST_PREFIX", "MYMOD");
    object oPC = GetEnteringObject();
    StCheck("entering_is_pc", GetIsPC(oPC));
    DelayCommand(3.0, Later(oPC));
}
```

## Good smoke checks

Read facts the module must have; each check names what it read in `sInfo`.

- The module loaded: `GetModuleName()`, a module variable the module's load script sets.
- The entry script ran: a local variable or object the module's client-enter handler creates.
- Key objects exist: `GetObjectByTag("<tag>")` for the NPCs, waypoints, doors, placeables the request names.
- Key areas exist: `GetObjectByTag("<area tag>")`; the PC reached the start area after a delay.
- Key scripts run without errors: `ExecuteScript("<script>", oTarget)` and then check the effect it must leave.
- The log has no engine errors: `log_errors.py` on every log of the run folder (not a bot check).

## Not a smoke check

- Checks that cannot fail (`StCheck("ok", TRUE)`): they inflate the count and prove nothing.
- Checks that copy the code under test (computing the expected value the same way as the module).
- Changing module data to make a check pass, or skipping a step because it is slow.
- Visual judgement: that is the `nwn-test-window` skill (shots you open yourself).
- Long gameplay sequences: keep the smoke bot short; write a separate system test bot for a feature.

## Text and TLK

When a check compares player-visible text, use `StCheckText` / `StCheckTlk` so the expected text comes from the TLK the
client loaded, not from a literal copied from the code. Run with `-Tlk <name>` and `-Language <code>` as the module needs.

## Timing and limits

- At least 1 s between pixel codes (`StShot`, `StDone`).
- No first code within 120 s (or an explicit `-Timeout`) ends the run; the default `-Timeout` is 300 s.
- At most 42 shots per run.
