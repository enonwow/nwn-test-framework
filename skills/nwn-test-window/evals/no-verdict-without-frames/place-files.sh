#!/usr/bin/env bash
# a finished shop window run at UI 1.3 (StWindowOk PASS for all four states, sig_1..4.png), all synthetic
set -eu
root="$(cd "$(dirname "$0")/../../../.." && pwd)"
"${NWNTF_PYTHON:-python}" -B "$root/tests/tools/eval_fixtures.py" shop-run runs/shop_ui1.3_1280x960 --module build/shop_test.mod \
  --scale 1.3
