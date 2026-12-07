# Skill evals

Behaviour cases for the skills live in `skills/<skill>/evals/<case>/` (`case.yaml`, `prompt.md`, `graders/*.md`,
optional `place-files.sh` and `files/`). Each run starts a full, paid Claude session on your own account.

## Run them

The plugin manifest sets `experimental.evals` to `skills`, so `claude plugin eval` searches
`skills/**/case.yaml` and finds every case of every skill:

```
claude plugin eval . --runs 1 --trust-plugin --scaffold
claude plugin eval . --runs 1 --trust-plugin --scaffold --case docker-is-untested
claude plugin eval . --runs 1 --trust-plugin --scaffold --eval-dir skills/nwn-test-server/evals
```

The second line runs one case (`--case` takes a name glob); the third, one skill's cases. The recursive search comes
from `claude plugin eval --help`; it has not been confirmed by a run here: check that the run reports the expected
number of cases (15) and not "no eval cases found". If a nested `--eval-dir` is refused, use `--case` instead. Results go to
`skills/results/` (ignored by git) unless `--output-dir` says otherwise. `--scaffold` runs each case's
`place-files.sh` (bash: Git Bash on Windows, plus `python`); without it, cases that need files score low.

## Cases that need the game

Cases tagged `needs-game` (see `tags:` in `case.yaml` and the `description` there) score fully only on a machine
with a configured `nwntf.json`, an installed and qualified game, a script compiler and a module that has what the
prompt names: `crafting-click-through` (nwn-test-input), `builds-test-copy` (nwn-test-smoke) and
`plans-states-scales` (nwn-test-window). Offline they still grade the planning steps; their descriptions list
which graders need the game. Every other case runs offline on synthetic files.

## Trigger sets

`skills/<skill>/evals/trigger-evals.json` lists queries that should or should not pick the skill (`route` names the
skill that should). They check the `description` of each SKILL.md; they are not `claude plugin eval` cases.
