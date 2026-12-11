#!/bin/bash
# v14: run the existing v13 regression tests (WSL/Linux, isolated worker). Usage: bash evaluation/run_regression.sh
cd "$(dirname "$0")/.."
PY=${PY:-$HOME/srvenv/bin/python}
status=0
for t in check_approval check_ai check_outputs check_line; do
  echo "== $t"
  "$PY" "evaluation/$t.py" 2>&1 | grep -v DeprecationWarning | tail -${TAIL:-4} || status=1
  [ "${PIPESTATUS[0]}" = 0 ] || { echo "FAILED: $t"; status=1; }
done
exit $status
