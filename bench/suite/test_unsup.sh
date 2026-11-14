#!/usr/bin/env bash
# Negative test: an unmodelled instruction must become an explicit UNSUP that aborts
# the interpreter with a message (exit 2) -- and ONLY when it is actually executed.
set -u
cd "$(dirname "$0")" || exit 1
PY=../../.venv/bin/python; D=out/unsup; mkdir -p $D
clang -arch x86_64 -O1 -fno-builtin -c unsup_test/kernel.c -o $D/k.o || exit 1
clang -arch x86_64 -O1 -DSUITE_REGISTRY_FILE='"unsup_test/registry.h"' -c suite_main.c -o $D/m.o || exit 1
clang -arch x86_64 $D/k.o $D/m.o -o $D/unsup_x86 || exit 1
$PY ../../analyzer/lift_x64.py $D/unsup_x86 -o $D/unsup.sg3 --stats-json $D/stats.json 2>$D/lift.log || exit 1
grep -q "popcnt" $D/lift.log || { echo "FAIL: lifter did not report popcnt as UNSUP"; exit 1; }
ok=$(out/suite_sigil --prog $D/unsup.sg3 unsup 0 7) || { echo "FAIL: n=0 path should run"; exit 1; }
want=$(arch -x86_64 $D/unsup_x86 unsup 0 7)
[ "$ok" = "$want" ] || { echo "FAIL: n=0 mismatch ($ok vs $want)"; exit 1; }
msg=$(out/suite_sigil --prog $D/unsup.sg3 unsup 5 7 2>&1); rc=$?
[ $rc -eq 2 ] && echo "$msg" | grep -q "UNSUP executed" || { echo "FAIL: expected exit 2 + UNSUP message, got rc=$rc: $msg"; exit 1; }
echo "PASS: unmodelled instruction aborts at execution only ($msg)"
