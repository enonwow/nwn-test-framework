#!/usr/bin/env bash
# the user's module: a synthetic module (module.ifo + one script); the test run itself needs a real game
set -eu
root="$(cd "$(dirname "$0")/../../../.." && pwd)"
"${NWNTF_PYTHON:-python}" -B "$root/tests/tools/eval_fixtures.py" module modules/demo.mod
