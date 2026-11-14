#!/bin/sh
# Re-run the analysis from stored raw data (no API key, no measurement). Primary result + sensitivity analyses.
cd "$(dirname "$0")/../.." || exit 1
PY=.venv/bin/python; S=experiments/decision_src/scripts
$PY $S/gt.py && $PY $S/eval.py > /dev/null
DROP=bitrev_u32 $PY $S/eval.py > /dev/null
STRICT_FP=1 $PY $S/gt.py > /dev/null && STRICT_FP=1 $PY $S/eval.py > /dev/null
SWEEPS=s1,s2,s3 $PY $S/gt.py > /dev/null && SWEEPS=s1,s2,s3 $PY $S/eval.py > /dev/null
echo "tables: experiments/decision_src/results/RESULTS_tables*.md"
