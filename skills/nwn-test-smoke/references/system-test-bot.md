# A system test bot: one system of a module

A system test drives one feature of the module (a shop, a crafting system, a quest step, a database write) the way a
player would, and checks the result in game data. It is a longer bot than a smoke bot, with the same build, run and
judge steps. A smoke bot of the same module must reach `RESULT PASS` first.

## Plan before code

1. Read the system's scripts: its entry points (conversation, OnUsed, NUI event, chat command, item activation),
   the data it changes (local variables, items, gold, journal, campaign or NWNX database) and its error paths.
2. List the player's steps and, for each, the effect you will read back. One check per effect, named after it.
3. Decide what needs which skill: windows and their look `nwn-test-window`; real clicks or typing `nwn-test-input`;
   NWNX, an external database or a persistent world `nwn-test-server`.

## Drive it like the player

- Start where the player starts (the entering PC, the start area) and reach the system the way the player does:
  `AssignCommand(oPC, ActionInteractObject(...))`, `ActionStartConversation`, `ExecuteScript("<the system's script>",
  <the object it runs on>)` with the same caller, or a `StClick` request for a NUI control.
- Never call internals the player cannot reach, and never set the result variable yourself: the check must be able
  to fail.
- Try the system where the player will (several places, not only one chosen so it passes); a refusal in a normal
  place is a finding.
- Each step runs after a `DelayCommand`; read the effect after the next delay, then `StShot` the state if it shows.

## Check the result, then the side effects

- The state the system must leave: gold, items (`GetItemPossessedBy`), variables, journal entries, objects created.
- What must not change: other players' or objects' data, the item count when a purchase is refused.
- Errors: `log_errors.py` on every log of the run folder; a module script error is a finding.
- Text the player sees: `StCheckText` / `StCheckTlk` against the TLK the client loaded (`-Tlk`, `-Language`).

## Limits

- One run starts with empty campaign databases and vaults: a test cannot rely on data from an earlier run.
- At most 42 shots; at least 1 s between pixel codes; `StDone()` last on every path.
- A system that needs NWNX or an external database does not run single-player: `nwn-test-server`.

Functions: `../../nwn-test/references/bot-api.md`. Bot layout and timing: [writing-a-smoke-bot.md](writing-a-smoke-bot.md).
