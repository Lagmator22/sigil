#!/usr/bin/env bash
#
# SIGIL end-to-end demo runner.
#
# Walks the whole thesis in one command and narrates it:
#   offline lift  x86-64  ->  pure-data .stp  ->  a *signed* direct-threaded
#   interpreter executes it.  NO machine code is generated at runtime.
#
# Every step degrades gracefully: if a sibling deliverable (interpreter,
# difftest harness, optimizer) hasn't landed yet, the step prints a clear
# message and the demo keeps going.  The script is safe to re-run.

set -u  # deliberately NOT `set -e`: we handle failures ourselves and continue.

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"

# Prefer the project venv; fall back to system python3.
if [ -x "$ROOT/.venv/bin/python" ]; then
  PY="$ROOT/.venv/bin/python"
else
  PY="python3"
fi

MAZE="testbin/maze.exe"
MINGW="x86_64-w64-mingw32-gcc"
OBJCOPY="x86_64-w64-mingw32-objcopy"

# Scratch dir for the self-contained lifter/optimizer demo; auto-removed.
WORK="$(mktemp -d "${TMPDIR:-/tmp}/sigil-demo.XXXXXX")"
trap 'rm -rf "$WORK"' EXIT

# ---- pretty helpers -------------------------------------------------------
if [ -t 1 ]; then B=$'\033[1m'; DIM=$'\033[2m'; GRN=$'\033[32m'; YLW=$'\033[33m'; RED=$'\033[31m'; RST=$'\033[0m'
else B=""; DIM=""; GRN=""; YLW=""; RED=""; RST=""; fi

section() { printf '\n%s== %s ==%s\n' "$B" "$1" "$RST"; }
ok()      { printf '%s  [ok]%s   %s\n'   "$GRN" "$RST" "$1"; }
skip()    { printf '%s  [skip]%s %s\n'   "$YLW" "$RST" "$1"; }
info()    { printf '%s        %s%s\n'    "$DIM" "$1" "$RST"; }

have() { command -v "$1" >/dev/null 2>&1; }

# ---- banner ---------------------------------------------------------------
cat <<BANNER
${B}SIGIL${RST}  -- Signed-Gadget Interpretation Layer
${DIM}Research toward fast, App-Store-legal x86-64 binary translation with NO JIT.${RST}

  The thesis, in one line:
    ${B}offline${RST} we lift x86-64 machine code into a ${B}pure-data${RST} threaded-gadget
    program (.stp); at ${B}runtime${RST} a single ${B}signed${RST} direct-threaded interpreter
    walks that data through pre-compiled ARM gadgets.

  Nothing writes executable memory at runtime -> no W^X violation, no JIT
  entitlement -> legal on a locked-down store. This demo exercises the pipeline
  end-to-end on whatever pieces are built so far.
BANNER

# ==========================================================================
# STEP 1 -- Analyzer: how much of a real PE is statically translatable?
# ==========================================================================
section "1/5  Analyzer -- static translatability of $MAZE"
COVERAGE="n/a"
if [ ! -f analyzer/coverage.py ]; then
  skip "analyzer/coverage.py missing"
elif [ ! -f "$MAZE" ]; then
  skip "$MAZE missing (build it with: make -C testbin)"
else
  COV_OUT="$($PY analyzer/coverage.py "$MAZE" 2>&1)"
  printf '%s\n' "$COV_OUT"
  COVERAGE="$(printf '%s\n' "$COV_OUT" | awk -F: '/coverage excluding padding/{gsub(/ /,"",$2); print $2}')"
  [ -n "$COVERAGE" ] && ok "statically discovered: ${B}${COVERAGE}${RST} of non-padding code (ahead-of-time translatable)"
fi

# ==========================================================================
# STEP 2 -- Lifter: compile a tiny integer kernel, lift it to a .stp.
#           Self-contained (needs only mingw + lift.py), so it demonstrates
#           the "sign the interpreter, not the code" step even before the
#           interpreter/bench siblings land -- and yields a .stp to optimize.
# ==========================================================================
section "2/5  Lifter -- x86-64 -> pure-data .stp"
DEMO_STP=""
if [ ! -f analyzer/lift.py ]; then
  skip "analyzer/lift.py missing"
elif ! have "$MINGW" || ! have "$OBJCOPY"; then
  skip "mingw-w64 toolchain not found ($MINGW / $OBJCOPY)"
else
  cat > "$WORK/kernel.c" <<'EOF'
/* Win64 arg in rcx; pure integer arithmetic + a loop and a branch. */
int kernel(int n){
    int acc = 0;
    for (int i = 1; i <= n; i++) {
        if (i % 3 == 0) acc += i * 2;
        else            acc -= i;
    }
    return acc;
}
EOF
  if "$MINGW" -O2 -ffreestanding -fno-stack-protector -c "$WORK/kernel.c" -o "$WORK/kernel.o" 2>"$WORK/cc.err" \
     && "$OBJCOPY" -O binary -j .text "$WORK/kernel.o" "$WORK/kernel.bin" 2>>"$WORK/cc.err"; then
    if $PY analyzer/lift.py "$WORK/kernel.bin" 0 --name kernel > "$WORK/kernel.stp" 2>"$WORK/lift.err"; then
      DEMO_STP="$WORK/kernel.stp"
      info "$(cat "$WORK/lift.err")"
      info "first micro-ops of the lifted .stp (pure data -- op dst src imm target):"
      grep -m5 '^[0-9]' "$DEMO_STP" | sed 's/^/          /'
      ok "lifted a native x86-64 kernel to a threaded-gadget program with no code emission"
    else
      skip "lift.py failed: $(cat "$WORK/lift.err" 2>/dev/null)"
    fi
  else
    skip "kernel compile/objcopy failed (see below)"; sed 's/^/          /' "$WORK/cc.err"
  fi
fi

# ==========================================================================
# STEP 3 -- Interpreter: build the signed direct-threaded VM.
# ==========================================================================
section "3/5  Interpreter -- build the signed direct-threaded VM"
if [ ! -f interp/sigil.cpp ]; then
  skip "interp/sigil.cpp not built yet (interpreter sibling)"
elif [ ! -f interp/Makefile ]; then
  skip "interp/Makefile not built yet (interpreter sibling)"
elif make -C interp 2>"$WORK/interp.err"; then
  if [ -x interp/sigil ]; then
    ok "built interp/sigil -- this binary owns ALL machine code; .stp files are inert data"
    # If we lifted a kernel above, actually run it through the signed VM.
    if [ -n "$DEMO_STP" ]; then
      if OUT="$(interp/sigil "$DEMO_STP" 7 2>/dev/null)"; then
        info "interp/sigil kernel.stp 7  ->  EAX = ${B}${OUT}${RST}   (executed the lifted x86-64 via gadgets)"
      fi
    fi
  else
    skip "make -C interp succeeded but interp/sigil not present"
  fi
else
  skip "make -C interp failed:"; sed 's/^/          /' "$WORK/interp.err"
fi

# ==========================================================================
# STEP 4 -- Difftest: prove lifted x86-64 == native, across kernels.
# ==========================================================================
section "4/5  Differential test -- lifted x86-64 vs native"
if [ ! -f bench/run_difftest.sh ]; then
  skip "bench/run_difftest.sh not built yet (bench sibling)"
elif [ ! -x interp/sigil ]; then
  skip "interp/sigil not built -- cannot run difftest yet"
else
  if bash bench/run_difftest.sh; then
    ok "differential test completed -- lifted programs match native results"
  else
    printf '%s  [fail]%s difftest reported a mismatch (see table above)\n' "$RED" "$RST"
  fi
fi

# ==========================================================================
# STEP 5 -- Optimizer: offline .stp superinstruction / NOP-elimination.
# ==========================================================================
section "5/5  Optimizer -- offline .stp pass (before/after op count)"
# Prefer a .stp produced by the difftest; else use the demo kernel from step 2.
OPT_IN=""
if [ -n "$DEMO_STP" ] && [ -f "$DEMO_STP" ]; then
  OPT_IN="$DEMO_STP"
else
  OPT_IN="$(find bench . -maxdepth 2 -name '*.stp' -not -path './.git/*' 2>/dev/null | head -1)"
fi
count_ops() { grep -c '^[0-9]' "$1" 2>/dev/null || echo 0; }
if [ ! -f optimizer/superblock.py ]; then
  skip "optimizer/superblock.py not built yet (optimizer sibling)"
elif [ -z "$OPT_IN" ] || [ ! -f "$OPT_IN" ]; then
  skip "no .stp available to optimize (run the lifter or difftest first)"
else
  BEFORE="$(count_ops "$OPT_IN")"
  # The optimizer's exact CLI isn't locked; try stdout, then -o, then in-place.
  if $PY optimizer/superblock.py "$OPT_IN" > "$WORK/opt.stp" 2>"$WORK/opt.err" && [ -s "$WORK/opt.stp" ] && grep -q '^[0-9]' "$WORK/opt.stp"; then
    AFTER="$(count_ops "$WORK/opt.stp")"
    ok "optimized $(basename "$OPT_IN"): ${B}${BEFORE}${RST} ops -> ${B}${AFTER}${RST} ops"
  elif $PY optimizer/superblock.py "$OPT_IN" -o "$WORK/opt.stp" 2>>"$WORK/opt.err" && [ -s "$WORK/opt.stp" ]; then
    AFTER="$(count_ops "$WORK/opt.stp")"
    ok "optimized $(basename "$OPT_IN"): ${B}${BEFORE}${RST} ops -> ${B}${AFTER}${RST} ops"
  else
    skip "optimizer present but its CLI didn't match a known form; not run"
    info "$(cat "$WORK/opt.err" 2>/dev/null | head -3)"
  fi
fi

# ==========================================================================
# Closing summary
# ==========================================================================
section "Summary"
cat <<SUMMARY
${B}Proven by this run (for the pieces that were live):${RST}
  - A real Windows PE is ${B}${COVERAGE}${RST} statically translatable ahead of time.
  - Native x86-64 can be lifted to a ${B}pure-data${RST} .stp with zero code emission.
  - A ${B}signed${RST} interpreter executes that data and reproduces native results
    (when interp + difftest are present) -- no runtime code generation anywhere.

${B}NOT yet done (honest status):${RST}
  - Full x86-64 ISA coverage (memory operands, calls, FP/SIMD, syscalls).
  - ARM-native gadget backend + performance numbers vs a real JIT.
  - Indirect-branch / jump-table dispatch at interpret time.
  - The ML "gadget discovery" phase and the AAA-game reality check.

Full plan, phase breakdown, and the GTA/Cyberpunk reality check:
  ${B}paper/PLAN_v2.md${RST}
SUMMARY
