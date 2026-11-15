# SIGIL

**Signed-Gadget Interpretation Layer** — research toward fast, App-Store-legal
x86-64 binary translation with **no JIT**.

The idea in one line: **sign the interpreter, not the code.** We do the hard
work offline — statically lift a Windows x86-64 binary into a *pure-data*
threaded-gadget program (`.stp`) — and at runtime a single **signed**
direct-threaded interpreter walks that data through pre-compiled gadgets.
Nothing writes executable memory at runtime, so there is no W^X violation and no
JIT entitlement to ask for. That is what makes it legal on a locked-down store
(iPadOS / App Store), where a conventional JIT-based translator cannot ship.

## Quick start

```
./run.sh
```

One command walks the whole pipeline end-to-end and narrates it: measures how
much of a real PE is statically translatable, lifts a native kernel to a `.stp`,
builds the signed interpreter, runs the differential test (lifted vs native),
and runs the offline optimizer. Every step **degrades gracefully** — pieces that
aren't built yet print a clear message instead of crashing the demo, so it's
useful at any stage of development and safe to re-run.

## The pipeline

```
  x86-64 PE ──▶ analyzer ──▶ lifter ──▶  program.stp  ──▶ signed interpreter ──▶ result
              (coverage)   (x86→micro-ops)  (pure data)   (direct-threaded VM)   (EAX)
                                              │
                                              └──▶ optimizer (offline .stp pass)
```

1. **Analyzer** (`analyzer/coverage.py`) — recursive-descent static analysis that
   measures what fraction of a PE's executable bytes are discoverable, and
   therefore translatable *ahead of time*, from statically-known roots.
2. **Lifter** (`analyzer/lift.py`) — recursive-descends one function's raw `.text`
   bytes and maps each x86 instruction to a single SIGIL micro-op, resolving
   every branch target to a *program index* up front. Output is a `.stp`: pure
   data, no executable pages ever created.
   `lift.py TEXT.bin ENTRY_OFFSET --name NAME > program.stp`
3. **Interpreter** (`interp/sigil`) — a signed C++ **direct-threaded** VM that
   owns all the machine code as pre-compiled gadgets and threads them through the
   `.stp` table. Sets the Win64 arg (RCX), executes, prints the returned int32
   (EAX). `interp/sigil program.stp <arg0>`
4. **Differential test** (`bench/run_difftest.sh`) — compiles integer kernels with
   mingw, lifts each, runs them through `interp/sigil`, and diffs against native
   execution. This is the correctness proof: lifted x86-64 behaves like the
   original.
5. **Optimizer** (`optimizer/superblock.py`) — offline `.stp` pass:
   superinstruction formation and NOP elimination, shrinking the op stream the
   interpreter dispatches.

Planned: an **ML gadget-discovery** phase that searches for the most valuable
superinstructions/gadgets to pre-compile and sign.

## Current status (honest)

- **Analyzer — working.** On `testbin/maze.exe` (mingw `-O2`): **98.4% of
  non-padding code** is statically discovered. Roots are added cumulatively
  (entry+TLS → exports → `.pdata` exception directory → DIR64 relocations → CFG
  guard table) so each source's marginal contribution is visible. Jump-table
  recovery handles the `lea/movsxd/add/jmp` idiom (GCC and MSVC forms). Remaining
  dark bytes are a small number of unreached/data runs.
- **Lifter — working** for the integer subset: `mov/add/sub/imul/idiv/cltd/
  cmp/test/jcc/jmp/ret` plus `xor/and/or/lea/inc/dec/neg/shl/sar/movzx/movsxd`
  over 32-bit GPRs, Win64 arg in RCX. Anything else is emitted as `UNSUP` so the
  gap is visible rather than silently miscompiled.
- **Interpreter / difftest / optimizer** — under active development in `interp/`,
  `bench/`, and `optimizer/`. `run.sh` and the Makefile already integrate them and
  will exercise them as soon as they land.

**Not yet done:** full x86-64 ISA (memory operands, calls, FP/SIMD, syscalls),
an ARM-native gadget backend with real performance numbers, indirect-branch
dispatch at interpret time, the ML gadget-discovery phase, and the
AAA-game (GTA/Cyberpunk-class) reality check.

Full research plan, phase breakdown, and that reality check: **`paper/PLAN_v2.md`**.

## Build & run individual stages

```
make analyzer    # static translatability measurement on testbin/maze.exe
make interp      # build the signed interpreter -> interp/sigil
make difftest    # build interp, then diff lifted-x86 vs native
make all         # interp + difftest
make clean       # remove generated *.o *.bin *.stp and interp/sigil
```

Make targets are **tolerant**: a stage whose sibling files aren't present yet
prints `not built yet: <thing>` and keeps going rather than hard-failing.

## Layout

- `analyzer/` — static analysis (`coverage.py`) and the x86→`.stp` lifter (`lift.py`); Python, capstone + pefile
- `interp/` — signed C++ direct-threaded interpreter (`sigil.cpp` → `interp/sigil`)
- `bench/` — differential-test harness (`run_difftest.sh`)
- `optimizer/` — offline `.stp` superinstruction / NOP-elimination pass
- `ir/` — shared IR / micro-op definitions
- `testbin/` — controlled PE test subjects (mingw-w64 cross-compiled)
- `paper/` — research plan (`PLAN_v2.md`) and notes
- `run.sh` — one-command end-to-end demo · `Makefile` — per-stage builds

## Setup

```
python3 -m venv .venv && .venv/bin/pip install capstone pefile
brew install mingw-w64            # to build/lift test subjects (x86_64-w64-mingw32-gcc)
make -C testbin                   # build testbin/maze.exe
```

Host toolchain also needs a C++ compiler (`clang++`) for the interpreter.
`qemu` is intentionally **not** a dependency — the point is to avoid runtime
code generation entirely.

## Realistic suite (SIGIL3)

`make suite` builds `bench/suite/out/{suite_x86,suite_arm64,suite_sigil,suite.sg3}`; `make suite-difftest` runs the
Rosetta-oracle / arm64 / SIGIL comparison; `make suite-isa` the x86 ISA conformance kernels; `make suite-bench` timings.
Format and op set: `ir/SIGIL_IR.md` section 9; shared semantics: `interp/sigil_semantics.h`.

## Results (2026-11-14)

See `paper/RESULTS_v3_hybrid.md`. On a 27-kernel x86-64 suite (M2 Pro), geometric-mean
time relative to native arm64: Rosetta 2 1.18x, the static recompiler 1.12x (no JIT),
the interpreter 9.83x. A decision model (Gemini Decision 1) choosing compiler options
did not beat the compiler's defaults (`experiments/decision_src/RESULTS.md`).

## Research notes (2026-11-15)

Where to pick this up later:

- `research/BRAINSTORM.md` — big PC games on phones: what the literature lacks, ranked
  directions (a per-layer measurement study is first).
- `research/BRAINSTORM_ML.md` — AI/ML work doable on one Mac: the decision-model
  guardrail audit, its numbers, and what it still needs.
- `research/notes/` — reading notes and prior-art checks. The PDFs themselves are kept
  locally in `research/papers/` and are not in the repository.
- `experiments/decision_audit/` — pilot, guardrail study, yes/no variant, open-model
  baseline for Gemini Decision 1.
