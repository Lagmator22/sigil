#!/usr/bin/env bash
# SIGIL throughput micro-benchmark.
#
# Measures raw dispatch throughput (micro-ops/second) of the signed
# direct-threaded interpreter on a hot integer loop. This is a rough datapoint
# for "how fast is the no-JIT path", NOT a rigorous evaluation -- the real
# comparison (vs QEMU TCI as the no-JIT baseline and QEMU TCG as the JIT upper
# bound, on the same Apple Silicon hardware) is future work per paper/PLAN_v2.md.
#
# One x86 instruction lifts to ~1 SIGIL micro-op here, so micro-ops/s is roughly
# emulated-x86-instructions/s. Compare against native (~1e10 ops/s) and a JIT
# (near-native): a threaded interpreter is expected to sit well below both.
set -u
cd "$(dirname "$0")/.." || exit 1
PY=.venv/bin/python
B=bench

[ -x interp/sigil ] || make -C interp >/dev/null 2>&1 || { echo "interp build failed"; exit 1; }

# lift sum_squares (a tight imul/add/inc/cmp/jcc loop) from the committed kernels
$PY analyzer/lift.py "$B/kernels.bin" "0x$(x86_64-w64-mingw32-nm --numeric-sort "$B/kernels.o" | grep -E ' _?sum_squares$' | head -1 | awk '{print $1}')" --name sum_squares > "$B/sum_squares.stp" 2>/dev/null \
  || { echo "lift failed (run bench/run_difftest.sh once to build kernels.o/.bin)"; exit 1; }

echo "== SIGIL throughput (direct-threaded interpreter) =="
for n in 1000000 10000000 50000000; do
  printf "  sum_squares(%-9s)  " "$n"
  interp/sigil --stats "$B/sum_squares.stp" "$n" 2>&1 >/dev/null | sed 's/^sigil: //'
done

# same kernel through the offline optimizer (fused superinstructions): fewer
# dispatches for identical work, so compare WALL TIME, not micro-ops/s.
$PY optimizer/superblock.py "$B/sum_squares.stp" > "$B/sum_squares.opt.stp" 2>/dev/null
echo "== SIGIL throughput (fused superinstructions, offline-optimized) =="
for n in 1000000 10000000 50000000; do
  printf "  sum_squares(%-9s)  " "$n"
  interp/sigil --stats "$B/sum_squares.opt.stp" "$n" 2>&1 >/dev/null | sed 's/^sigil: //'
done
echo "  (rough datapoint; rigorous QEMU TCI/TCG baselines are future work)"
