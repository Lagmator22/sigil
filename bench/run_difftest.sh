#!/usr/bin/env bash
# SIGIL differential test.
#
# For each integer kernel: compile it for Win64 (mingw), lift the exact function
# bytes with analyzer/lift.py into a pure-data .stp program, execute that program
# in the signed interpreter, and compare the result against the kernel compiled
# and run NATIVELY on this host. Any mismatch is a real lifter/interpreter bug.
#
# This is the same lift->interpret pipeline used on real Windows binaries, so a
# green run is direct evidence the no-JIT path is semantically correct.
#
# bash 3.2 compatible (no associative arrays) so it runs on stock macOS.
set -u
cd "$(dirname "$0")/.." || exit 1        # repo root
PY=.venv/bin/python
MINGW=x86_64-w64-mingw32
B=bench

KERNELS="sum_squares fib is_prime collatz_steps gcd popcount_loop flags_torture"
inputs_for() {
  case "$1" in
    sum_squares)   echo "0 1 2 5 10 50 100 200" ;;
    fib)           echo "0 1 2 5 10 20 30 40" ;;
    is_prime)      echo "1 2 3 4 5 7 15 16 97 100 7919 7920" ;;
    collatz_steps) echo "1 2 3 6 7 27 97 100 1000" ;;
    gcd)           echo "1 2 6 12 16 24 48 60 100 144" ;;
    popcount_loop) echo "0 1 2 3 7 255 65535 1000000" ;;
    flags_torture) echo "0 1 -1 12345 -12345 2147483646 2147483647 -2147483647 -2147483648" ;;
  esac
}
# offset of a symbol within .text (tolerate an optional leading underscore)
sym_off() { $MINGW-nm --numeric-sort $B/kernels.o | grep -E " _?$1\$" | head -1 | awk '{print $1}'; }

# --optimized: pipe every lifted program through optimizer/superblock.py and
# run THAT. Proves the fused/peepholed artifact is semantically identical too.
OPT=0
for a in "$@"; do [ "$a" = "--optimized" ] && OPT=1; done

if [ $OPT -eq 1 ]; then echo "== SIGIL differential test (optimized .stp) =="
else echo "== SIGIL differential test =="; fi

# 1. interpreter (always rebuild if source is newer)
make -C interp >/dev/null 2>&1 || { echo "  ! interp build failed"; exit 1; }
# 2. Win64 kernels -> raw .text
$MINGW-gcc -O1 -c -fno-asynchronous-unwind-tables -fcf-protection=none -o $B/kernels.o $B/kernels.c || exit 1
$MINGW-objcopy -O binary -j .text $B/kernels.o $B/kernels.bin || exit 1
# 3. native oracle
clang -O1 -o $B/ref $B/ref.c || { echo "  ! native ref build failed"; exit 1; }

total=0; pass=0; fails=""
for k in $KERNELS; do
  off=$(sym_off "$k")
  if [ -z "$off" ]; then echo "  ?? $k: symbol not found in kernels.o"; continue; fi
  $PY analyzer/lift.py $B/kernels.bin "0x$off" --name "$k" > "$B/$k.stp" 2>"$B/$k.lift.log"
  STP="$B/$k.stp"
  if [ $OPT -eq 1 ]; then
    $PY optimizer/superblock.py "$B/$k.stp" > "$B/$k.opt.stp" 2>>"$B/$k.lift.log" \
      || { echo "  ! superblock failed on $k"; exit 1; }
    STP="$B/$k.opt.stp"
  fi
  uns=$(grep -c '^21 ' "$STP" 2>/dev/null)   # grep -c prints 0 when none match
  n=0
  for x in $(inputs_for "$k"); do
    exp=$("$B/ref" "$k" "$x")
    got=$(interp/sigil "$STP" "$x" 2>/dev/null)
    total=$((total + 1)); n=$((n + 1))
    if [ "$got" = "$exp" ]; then pass=$((pass + 1));
    else fails="$fails
    FAIL $k($x): interp=$got native=$exp"; fi
  done
  printf "  %-14s %2d inputs   UNSUP=%s\n" "$k" "$n" "$uns"
done

echo ""
echo "  RESULT: $pass/$total match native"
if [ -n "$fails" ]; then echo "$fails"; exit 1; fi
echo "  ALL PASS"
