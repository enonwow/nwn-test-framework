#!/usr/bin/env bash
# a finished shop window run (log, sig_1..4.png) and the module it tested, all synthetic
set -eu
root="$(cd "$(dirname "$0")/../../../.." && pwd)"
"${NWNTF_PYTHON:-python}" -B "$root/tests/tools/eval_fixtures.py" shop-run runs/shop_ui1.0_1280x960 --module build/shop_test.mod
