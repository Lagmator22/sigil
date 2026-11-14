# SIGIL Plan v3 — The hybrid experiment

Date: 2026-11-14. Builds on `PLAN_v2.md`. v2 said "an LLM can never be on the hot
path, so the target is the fastest legal interpreter, not beating a JIT". v3 keeps the
first half and tests the second: with all model work done offline, can a
verifier-gated hybrid of an LLM and a normal compiler match or beat a JIT-class
translator while creating no executable memory at run time?

Research notes behind this plan are in the session scratchpad (`research/01`–`05`) and
are consolidated in the final report. Claims below marked (reported) come from
abstract-level surveys and a fact-check pass over primary sources; they have not been
checked against PDFs line by line.

---

## 1. What the literature has and has not shown

| Work | What it does | What it leaves open |
|---|---|---|
| Guaranteed Guess / CRT (2024–25) | LLM x86→ARM assembly; "1.73x faster than Rosetta 2" on an M2 Pro (reported) | Same experiment reported in both papers; x86 binaries built at `-O0`; programs unnamed; tests-only correctness; 45% accuracy at `-O2`; explicitly no compiler-based baseline |
| LLMSbt (EuroSys'26, reported) | GPT-4 translates x86-64 snippets to AArch64, angr+Z3 per snippet; 1.03–1.86x slowdown vs native on 23 programs | Assembly-to-assembly, no optimiser over the result; no Rosetta or Apple evaluation; LLM failure rate not reported; no run-time fallback |
| Elevator (2026 preprint, reported) | Deterministic static x86-64→AArch64 from LLVM-compiled tiles; 4.88x slowdown on SPECint2006 vs Box64 1.58x | No cross-instruction optimisation; no LLM |
| LPO, LLM-VeriOpt, LLM-Vectorizer | LLM proposes IR rewrites, Alive2 checks | Source/IR level, not lifted binaries; only 38% of plausible vectorisations verify |
| Decompile-Diverge (2026, reported) | 4.9% (up to 13%) of test-passing LLM decompilations diverge under fuzzing | Decompilation, not translation; fuzzing, not proof |
| DiOShonored (2026 repo) | Static recompilation of a 32-bit x86 PC game to C for iPhone, ~50 fps | No LLM, no measurements against a translator |

Gaps the surveys did not find filled:

1. No comparison of LLM translation against a **deterministic lifter whose output is
   run through a full optimiser**, on the same x86 bytes, against Rosetta 2.
2. No measurement of how many LLM binary translations **pass tests but fail an
   equivalence check**.
3. No **mixed system** (verified native functions + interpreter fallback) with speed
   reported as a function of coverage.
4. No LLM-translation work targeting the **no-JIT / signed-code** constraint.
5. No LLM **refinement of a deterministic lift**, gated by equivalence against that lift.
6. No use of **decision models** (Jev, Gemini Decision 1 — closed-set answers with
   probabilities, reported 150–250 ms per call) inside a lifter or to route
   verification work. These models cannot emit code, so routing is the only role open
   to them.
7. No LLM-driven **superinstruction selection** for an interpreter.

## 2. Two deployment scenarios (keep them separate)

- **Per-title port.** A publisher translates its own game ahead of time and ships
  ordinary signed ARM64. App Store guideline 2.5.2 restricts downloaded code, not
  embedded code (reported; no Apple statement or precedent found). Here native code is
  allowed, so the question is quality and correctness of ahead-of-time translation.
- **General emulator.** The app runs EXEs the user supplies. Only a fixed signed
  interpreter over data is legal. Here the question is how much of the
  interpreter-to-JIT gap offline work can close.

## 3. Hypotheses

- **H1.** A deterministic lift to C compiled by clang `-O2` is already at or above
  Rosetta 2 speed on compute kernels, because whole-function optimisation removes
  flag computation and register shuffling that a one-pass translator keeps.
- **H2.** A verified LLM lift adds measurable speed over H1's baseline only where it
  recovers structure the lifter cannot: function signatures across calls, idioms,
  indirect-branch structure.
- **H3.** Tests-only verification accepts a non-trivial fraction of wrong LLM lifts
  that a bounded equivalence check rejects.
- **H4.** In a mixed system, speed as a function of natively-translated coverage is
  sharply non-linear (Amdahl): the interpreter fallback dominates until hot coverage
  is nearly complete.
- **H5.** A cheap closed-set decision step can predict which functions are worth an
  LLM lift and proof attempt, cutting offline cost with little loss of speed.
- **H6.** For the general emulator, model-chosen superinstructions do not beat
  profile-mined ones by much.

Any of these failing is a result. H1 true and H2 mostly false would mean published
"LLM beats Rosetta" numbers measure ahead-of-time compilation, not the LLM.

## 4. Experiment

One x86-64 Mach-O binary of ~20 kernels (integer, memory, recursion, a bytecode VM with
a jump table, scalar double), built `-O2` without auto-vectorisation. The same bytes
are executed by Rosetta 2 and lifted by SIGIL.

| Engine | Scenario | Notes |
|---|---|---|
| `native` | ceiling | same source, arm64, same flags |
| `rosetta` | JIT-class bar; also the correctness oracle | `arch -x86_64` |
| `interp` | general emulator | SIGIL threaded interpreter |
| `interp+opt` | general emulator | offline fusion / superinstructions |
| `aot` | per-title | lifted IR → C using the interpreter's own semantics → clang `-O2` |
| `llm` | per-title | LLM-written C per function, verifier-gated |
| `hybrid` | per-title | per function: verified LLM if faster, else `aot`, else `interp` |

LLM proposers: Claude Haiku, Claude Sonnet, local `gemma4:e2b` (on-device size class).
Decision-model arm: Gemini Decision 1 if a key is available, otherwise the same
proposers constrained to closed-set answers, labelled as proxies.

Verification ladder for every LLM proposal, each rung recorded separately:
compile → differential test against `aot` on boundary + random inputs (return value
and buffer hash) → bounded equivalence check against the `aot` C. `aot` itself is
validated against Rosetta.

Measurements: per-kernel time (in-process, repeated, median and spread) and ratio to
native and to Rosetta; lift coverage; LLM attempts, repairs and outcome at each rung;
offline cost; coverage-versus-speed curve for the mixed system.

## 5. Out of scope, stated up front

Packed SIMD, x87, threads and x86 memory ordering (TSO), self-modifying code,
Windows API and graphics translation, DRM. Kernels are not games; results bound what
the CPU-translation layer can do and say nothing about a full game port.
