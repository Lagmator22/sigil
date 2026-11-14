#!/bin/sh
# Rebuild and re-measure (needs a QUIET machine; ~10-25 min per sweep). Usage: remeasure.sh <sweep-id> [rounds]
cd "$(dirname "$0")/../.." || exit 1
PY=.venv/bin/python; S=experiments/decision_src/scripts
$PY $S/split_kernels.py && $PY $S/build.py && $PY $S/verify.py && $PY $S/meta.py
[ -f experiments/decision_src/results/calib.json ] || $PY $S/measure.py calib
$PY $S/measure.py sweep "${1:-s4}" "${2:-11}"
