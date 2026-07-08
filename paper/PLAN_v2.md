# SIGIL Plan v2 — Reality-Checked Research & Architecture

**Signed-Gadget Interpretation Layer.** No-JIT x86-64 binary translation on iPadOS,
aimed at publishable systems + ML results.

This document supersedes nothing in the Phase 0–4 plan
(`~/.claude/plans/piped-stargazing-bird.md`); it **builds on it**. v1 established the
constraints and the phased roadmap. v2 answers two questions Gurman asked directly —
"can this run GTA / Cyberpunk?" and "could an LLM be faster than a JIT?" — and threads
the honest answers back into the existing milestones. Read v1 first; this is the reality
layer on top.

The one-line thesis you should walk away with: **the honest version of this project is
more impressive than the fantasy version, and it is the version that gets published.**

---

## 0. Where the project actually is today (ground truth)

What exists and works, right now, in the repo:

- **`analyzer/coverage.py`** — a real static-translatability harness. Recursive-descent
  disassembly (Capstone) over a memory-mapped PE, seeded cumulatively from entry+TLS,
  exports, `.pdata` exception unwind info, DIR64 relocation-derived code pointers, and
  the CFG (Control-Flow-Guard) valid-target table. It also recovers the dominant
  rip-relative `lea/movsxd/add/jmp` switch jump-table idiom, and classifies leftover
  gaps as padding vs genuinely-dark bytes. On `testbin/maze.exe` (mingw `-O2`) it
  discovers **90.3% of non-padding code**; the residue is jump-table case bodies and
  indirectly-reached import thunks. This is a *working measurement instrument*, which is
  the entire point of Phase 0.
- **`analyzer/lift.py`** — a lifter from the discovered x86-64 into a **pure-data
  threaded-gadget program** (`.stp`): every instruction becomes one SIGIL micro-op with
  branch targets pre-resolved to program indices, anything outside the supported integer
  subset emitted as an explicit `UNSUP` so gaps are visible, never silently
  miscompiled. This is the "sign the interpreter, not the code" artifact in concrete
  form — no executable page is ever created.
- **`testbin/`** — a controlled subject (`maze.exe`, hand-built to exercise every
  code-discovery pathology on purpose) **plus real-world binaries already staged**:
  `putty.exe`, `sqlite3.exe`, `procexp64.exe` (Process Explorer, a real MSVC binary).
  The measurement-study subject ladder is half-assembled already.

What is scaffolding only (empty dirs, next up): `interp/` (the signed C++ gadget
interpreter — `lift.py` already targets `interp/sigil.cpp`), `ir/`, `optimizer/`,
`bench/`. The interpreter seed is the current build target.

So: **Phase 0 is largely done and producing real numbers; Phase 1 is starting.** That is
exactly the right place to be, and it is what makes the reality check below actionable
rather than deflating — we are measuring the wall, not guessing at it.

**Phase 1 update (2026-07-08).** The interpreter, differential harness, and offline
optimizer are now real and measured (Apple M2 Pro, `sum_squares(50e6)` wall time):

- Pointer-threaded dispatch (handler address inline per instruction, branch targets
  resolved to node pointers at load, all bounds checks moved to load time, runaway
  fuel decremented only on branch gadgets, sentinel-terminated program): 536 ms ->
  337 ms (**1.59×**).
- `optimizer/superblock.py` now *emits* fused compare-and-branch superinstructions
  (ops 33–47, `SIGIL2` magic): cmp/test/dec + jcc collapse to one dispatch when the
  jcc is not a branch target or the entry. Hot loop drops 6 -> 5 µops/iter:
  337 ms -> 285 ms at that point (**1.88× cumulative**).
- Flag-semantics audit: IMUL now sets OF/CF on 32-bit overflow, SHL sets CF, MOVZX
  carries its true source width, and `js`/`jns` are lifted (ops 48–49) — a gap the
  new `flags_torture` kernel exposed on its first run. The honest IMUL flags cost
  ~15% on this imul-heavy kernel (394 ms unfused / 322 ms fused; **1.66× cumulative**);
  the planned lazy-flags pass is expected to reclaim it.
- Differential test: **64/64** inputs bit-exact vs the native oracle across 7 kernels
  (was 55/55 across 6), in BOTH baseline and optimized artifacts — including all
  INT_MIN/INT_MAX signed-overflow boundary cases.

---

## 1. Reality check: GTA and Cyberpunk on an iPad

Short version: **these are not a deliverable for SIGIL, and no honest plan should
promise them.** Not "hard" — structurally out of scope, for four independent reasons, any
one of which is fatal on its own. This is not pessimism; it is what keeps the project
credible to a reviewer (and to yourself). Here is the specific, non-hand-wavy why.

### 1a. The GPU is a second enormous project you have not started

Cyberpunk 2077 is a **DirectX 12** title (with an RT/Vulkan path on some platforms).
SIGIL translates *CPU* instructions. A modern AAA game spends the overwhelming majority
of a frame's real work on the GPU, driven through a graphics API. To run it you would
need a **DX12 → Metal translation layer** — mapping the D3D12 command model, PSOs, root
signatures, descriptor heaps, HLSL→Metal shader compilation, and the RT pipeline onto
Apple's API. That is, on its own, a multi-year effort of the same magnitude as the CPU
translator. It is literally what CodeWeavers/Valve's DXVK+vkd3d-proton stack and Apple's
own Game Porting Toolkit are — large, funded, multi-year projects, and even those run on
desktop-class GPUs with desktop thermal and memory budgets. The M-class iPad GPU,
thermal envelope, and (typically 8–16 GB) shared RAM are not in the weight class these
games target. SIGIL has no graphics-translation component and should not grow one; it
would swallow the actual research contribution.

### 1b. Anti-tamper / DRM and 70+ GB of assets

Modern AAA ships behind **anti-tamper and DRM** (Denuvo and friends). These are
specifically engineered to detect and refuse execution under emulation/instrumentation —
they inspect the CPU environment, timing, and memory in exactly the ways a binary
translator perturbs. Defeating them is (a) a cat-and-mouse arms race with no research
payoff and (b) legally and ethically a different kind of project entirely. Layer on the
**asset footprint** (Cyberpunk is ~70+ GB installed; GTA V similar) against iPad storage,
and even *staging* the game is a non-starter. None of this is where systems-research
novelty lives.

### 1c. "No-JIT" structurally caps you well below AAA — on the CPU side alone

This is the deepest reason and the one most specific to SIGIL. The whole premise is *no
self-created executable pages* — no runtime JIT, no on-device AOT-to-native. Every
existing high-performance user-mode x86 translator that gets anywhere near AAA frame
rates — **Box64, FEX, Rosetta 2, QEMU-TCG, Microsoft Prism** — does it by **emitting
native ARM64 machine code and jumping into it.** That is precisely the thing iPadOS
forbids for third-party apps. What is *legal* on iPadOS is threaded interpretation of
signed gadgets over pure-data tables (the iSH technique; see §2). Even the best such
interpreter closes only *part* of the interpreter→JIT gap — you are competing to be the
world's fastest interpreter, not to beat a JIT (see §2, §4). An interpreter, however
good, sits multiple × below native-emitting DBT on sustained CPU throughput. A game whose
CPU simulation/AI/streaming is already tuned to saturate a desktop core does not have that
headroom. This is not a bug in SIGIL's design; it is the *constraint the whole project is
organized around.* Fighting it means abandoning the premise.

### 1d. Nobody has done it, and that is evidence, not a gap in the market

The existing iPad emulators are the reference points. **UTM SE** (the App-Store,
no-JIT build, using QEMU's threaded TCTI/TCI interpreter backend) runs old OSes and
lightweight software at interpreter speed — it does not run AAA. **UTM** (JIT) needs a
jailbreak/AltStore/entitlement path Apple does not grant third parties, and *still*
doesn't run AAA on iPad-class hardware. Box64-derived stacks are Linux/ARM and, again,
JIT. The absence of AAA-on-iPad across every one of these serious, funded efforts is a
strong prior: it is not a thing waiting for one more clever hack.

### The pivot — and it is a genuinely strong one

Reframe the games as **two different kinds of input:**

- **Runtime demo targets = small, tractable, impressive.** End-to-end through the no-JIT
  interpreter: console/CLI x86 programs (your own `maze.exe`, then real ones like a
  statically-analyzable `sqlite3.exe` workload), then **Doom/Quake-class and older/indie
  x86 games**. These are the perfect deliverables: deterministic timedemos (FPS you can
  actually report), open-source-buildable x86 PEs, small enough to run to completion, and
  historically the *canonical* proof-of-life for every binary translator ever published.
  "SIGIL runs a Doom timedemo end-to-end on an iPad with zero self-created executable
  pages" is a clean, demonstrable, on-message result. AAA is not required to be
  impressive; a running Doom under a signed-gadget interpreter *is* impressive.

- **Measurement-study subjects = the AAA binaries, analysis-only.** Here is the elegant
  part: **static analysis of a binary does not require running it.** You can disassemble
  Cyberpunk's or GTA's executable and measure "what fraction of this AAA binary's code is
  statically discoverable / lifted correctly / reachable only through indirect branches /
  confused by data-in-code" — and that is a **real, citable, first-of-its-kind number.**
  Nobody has published a static-translatability characterization of modern game binaries.
  You legitimately get to put "Cyberpunk 2077" and "GTA V" in your evaluation table — as
  *data points in a measurement study*, honestly labeled analysis-only, never as things
  you claim to run. The games are your **dataset**; the small titles are your **runtime
  demos.** Both are legitimate; conflating them is what gets a paper desk-rejected.

> **Verdict to relay:** GTA/Cyberpunk as *runnable deliverables* — no, and no serious
> plan should claim it: DX12→Metal is a separate multi-year project, DRM/anti-tamper and
> 70+ GB assets are out of scope, and the no-JIT premise structurally caps CPU throughput
> below AAA (which is exactly why no existing iPad emulator runs them either). As
> *static-analysis measurement subjects* — yes, absolutely, and it's a novel result.
> Runtime targets are Doom/Quake-class and older/indie x86 titles + real console EXEs.

---

## 2. The LLM question, answered rigorously

Gurman's instinct — "could an LLM + compiler thing be faster than a JIT? or an LLM + RAG /
agentic / verifier approach?" — has a wrong half and a genuinely strong half. Both deserve
a precise answer.

### 2a. The dead end: an LLM cannot sit on the execution or translation hot path. Full stop.

This is a **speed-axis** claim, and it is not close. Walk the orders of magnitude:

- **Running already-translated native code:** ~nanoseconds per instruction; a modern core
  retires billions of instructions per second.
- **A JIT compiling a basic block:** microseconds to tens of microseconds for the block,
  amortized over the billions of times the resulting native code then runs. That's the
  whole reason JITs win.
- **An LLM forward pass to "translate" one basic block:** at minimum tens to hundreds of
  *milliseconds*, often seconds, to emit a few dozen to a few hundred tokens — on a
  datacenter GPU, let alone an iPad. And it produces *text you then still have to compile
  and verify*, and it can be wrong.

That is a gap of roughly **six to nine-plus orders of magnitude** per block versus a JIT,
and astronomically more versus just executing native code. An LLM invoked per-block (or,
worse, per-instruction) at runtime would make the emulator thousands to millions of times
*slower* than the dumbest switch interpreter. There is no batching, quantization, or
distillation trick that closes a nine-order-of-magnitude gap to be competitive with a
compiler on the translation hot path. **"LLM faster than JIT" is false on the speed axis,
and it should be dropped cleanly.** Saying so up front is exactly the scoping discipline
reviewers reward — and it costs nothing, because the strong version of the idea doesn't
need the LLM to be fast.

Corollary worth internalizing: **what makes SIGIL fast is not, and cannot be, any model.**
Speed comes from **offline-optimized superblock gadget threading** — mining
superinstructions from traces, eliminating dead x86 flag computation, register-caching,
opcode fusion, and chaining pre-compiled signed ARM gadgets via tail-calls so dispatch
overhead nearly vanishes. That is a *compiler/systems* contribution, done ahead of time,
shipping as data. The model, if present at all, never touches speed.

### 2b. The strong version: offline ML for *code discovery*, gated by a deterministic verifier

The LLM/ML has exactly one job, and it is the *actual hard problem* of this whole field —
not speed, **coverage.** This is Phase 3 of v1, sharpened.

Recall the 30-year wall (§1 of v1, and what `coverage.py` measures): pure static
translation fails because of the **code-discovery problem** — indirect branch targets,
code-vs-data ambiguity, jump-table/vtable recovery, function boundaries in stripped
binaries, data-in-code, SMC. Static lifters like **revng and McSema** stall on real-world
binaries for exactly these reasons. Your analyzer already hits this wall visibly: the
~10% dark residue on `maze.exe` is jump-table bodies and indirectly-reached thunks. *That
gap is where ML belongs.*

The design that makes this publishable and safe:

1. **The model runs entirely offline, ahead of time.** Never on device, never at runtime.
   On device, only the fixed, signed gadget interpreter runs, threading pure data. The
   model is part of the *build pipeline*, like a profile-guided optimizer.

2. **The model only proposes; a deterministic verifier disposes.** Every model output is a
   *hypothesis about discovery* — "this indirect branch's target set is {A, B, C}," "these
   bytes are code not data," "there is a jump table of N entries here," "this is a function
   boundary." Each hypothesis is checked by a **deterministic verifier** with no learned
   component:
   - Does the predicted target disassemble into a *valid* instruction stream?
   - Does that stream flow into already-known-good code (does it reconnect to the CFG)?
   - Does lifting the newly-discovered region and re-checking it preserve semantics
     (differential test against a reference execution; later, per-superinstruction SMT
     equivalence, Alive2-style)?
   Only verifier-accepted discoveries enter the shipped translation.

3. **Therefore the model can only ever IMPROVE COVERAGE, and can NEVER affect correctness
   or runtime speed.** A wrong prediction is *rejected by the verifier* and falls back to
   the baseline instruction-at-a-time interpreter for that region — exactly the behavior
   you'd have without the model. This is the property that makes it defensible: the
   correctness of SIGIL does **not** depend on trusting a neural network. The model is a
   *heuristic oracle behind a sound checker*. This is the same discipline that makes
   neural-guided provers and superoptimizers respectable — the ML widens the search, a
   sound procedure guarantees the answer.

### 2c. The "RAG / agentic / verifier" framings map here naturally — and are the novel contribution

Gurman's other framings aren't a different idea; they are *how you build 2b*, and each is
a real ML-for-code research angle:

- **RAG:** retrieve over a corpus of known **compiler idioms and CFG patterns** — the
  characteristic shapes MSVC/GCC/Clang emit for switch tables, vtable dispatch, PLT/IAT
  thunks, tail calls, exception unwind. When the analyzer hits an indirect branch, retrieve
  the most similar known idioms and condition the discovery hypothesis on them. This grounds
  predictions in real compiler behavior instead of free-form generation.
- **Agentic loop:** an agent **proposes discovery hypotheses**, the deterministic verifier
  **accepts or rejects**, and rejections feed back as new context for the next proposal —
  a closed loop that incrementally excavates dark code, terminating in a *sound* CFG because
  the verifier is the gate. This "propose-and-verify code discovery" loop is, itself, a
  **novel and publishable ML-for-code contribution** — it's neural-guided search over the
  binary-analysis problem, with a soundness guarantee, on a problem (stripped-binary code
  discovery) that has resisted purely-static methods for decades.
- **Verifier:** the non-negotiable core of all of it (2b.2). No verifier → not a
  contribution, just an unreliable disassembler.

Precedent that this lands at ML venues when the *method* is the contribution:
**Guess & Sketch** (ICLR 2024, neural+symbolic assembly translation), Meta's **LLM
Compiler**, and the broader neural-compilation line. Your differentiator vs all of them:
**the ML output is never trusted directly — a sound verifier makes correctness independent
of the model, and the target task (verified code discovery for AOT binary translation) is
new.** Dataset construction alone (paired stripped/unstripped Windows binaries + dynamic
traces as discovery ground truth) is a citable artifact.

> **Verdict to relay:** "LLM faster than JIT" is false — an LLM per-block is ~6–9+ orders
> of magnitude slower than a JIT and cannot be on any hot path; drop it. The strong,
> defensible, *already-in-the-plan* version: ML runs **offline** and **only on code
> discovery** (the real hard wall), with **every prediction gated by a deterministic
> verifier**, so the model can only improve coverage, never touch correctness or speed.
> Speed comes from offline superblock gadget threading, not the model. The RAG / agentic /
> verifier framings are exactly how you build the discovery module — and the
> "propose-and-verify code discovery" agent is itself a novel ML-for-code paper.

---

## 3. How this fits the Phase 0–4 roadmap

No re-architecting — v2 sharpens v1's phases and pins them to what's built.

| v1 Phase | v2 status & sharpening |
|---|---|
| **Phase 0** — static-translatability measurement | **Largely done.** `coverage.py` works; 90.3% non-padding on `maze.exe`; real subjects staged (`putty`, `sqlite3`, `procexp64`). Next: dynamic-trace ground truth (% of *executed* instructions, not just bytes), Ghidra headless cross-check, and extending the subject ladder up to one AAA title (analysis-only, per §1). |
| **Phase 1** — IR + fast interpreter on macOS ARM | **Starting now.** `lift.py` emits the pure-data `.stp` format; `interp/sigil.cpp` is the current build target. Next: grow the interpreter's instruction coverage past the integer subset; build the three dispatch tiers (switch / computed-goto / assembly-gadget threading) to *measure* the gap; then the offline superblock optimizer. |
| **Phase 2** — iPad reality check | Unchanged. Port the signed interpreter to iPadOS, confirm it clears App Review the way iSH/UTM SE do (no private APIs, W^X-clean), measure perf/thermals/memory vs UTM SE. Add the minimal Windows loader: **PE loader + tiny kernel32/CRT shims**, scoped to console-class and Doom-class programs (a full Wine port stays explicitly out of scope). |
| **Phase 3** — ML code-discovery (parallel) | Sharpened per §2. Offline discovery module (indirect-branch target-set prediction, code-vs-data classification, jump-table/function-boundary recovery), **every output verified deterministically**, model improves coverage only. RAG-over-idioms + agentic propose/verify loop is the ML-venue contribution. |
| **Phase 4** — papers + release | Unchanged; see §4. |

### Near-term milestone ladder (concrete, ordered, each independently demoable)

- **M1 — Interpreter runs the integer kernels, verified vs native.** *(in progress now.)*
  `interp/sigil.cpp` executes `lift.py`'s `.stp` for the supported integer subset;
  differential-test each kernel's architectural result against native x86 execution. First
  proof the signed-gadget-over-data model *works at all*.
- **M2 — `maze.exe` end-to-end with CRT shims.** PE loader + minimal `kernel32`/CRT shims
  (enough for a real console EXE): load `maze.exe`, run it to completion through the
  interpreter, match native `stdout`. First *real program*, end-to-end, no self-created
  code pages. (Then a real subject: an `sqlite3.exe` scripted workload.)
- **M3 — A Doom-class timedemo.** Build a Doom/Quake-era x86 PE from source, run its
  deterministic timedemo through SIGIL, report FPS. The canonical translator proof-of-life,
  and the on-message answer to "does it run games?"
- **M4 — The measurement study across the binary ladder.** Publish the Phase-0 table:
  static discoverability + executed-instruction coverage across CoreMark/zlib →
  `sqlite3`/`putty` → Doom-class → **one AAA title, analysis-only** (§1's Cyberpunk/GTA
  data point). This is a standalone workshop-paper-worthy result on its own.
- **M5 — The ML discovery module.** The offline predict-then-verify pipeline (§2), measured
  as *coverage lift over the static baseline of M4* — how much of the dark residue the
  verified agent recovers, with a guaranteed-zero correctness cost. The ML-track paper.

---

## 4. Publication framing

Two tracks, each with a claim it can actually defend — and, just as importantly, a list of
things it deliberately does **not** claim.

**Track A — Systems (CGO / VEE first; ASPLOS/ATC stretch).**
*Claim:* a real no-JIT x86-64 binary translator for a locked-down platform that, via
offline-optimized superblock gadget threading over signed pure-data tables, closes a
substantial part of the interpreter→JIT gap — evaluated rigorously against QEMU TCI/TCTI
(the no-JIT baseline UTM SE ships), QEMU TCG (the JIT upper bound), iSH-style single-
instruction gadget threading, and a switch interpreter, on the *same* Apple Silicon
hardware — **plus** a first-of-its-kind static-translatability characterization of real
Windows binaries up to AAA scale. CGO/VEE explicitly welcome strong tool+evaluation papers;
this is one.

**Track B — ML for code (ML4Code workshop → ICLR/ICML/NeurIPS).**
*Claim:* verified neural code discovery — a RAG-grounded, agentic propose-and-verify loop
that recovers indirect-branch targets / jump tables / function boundaries / code-vs-data in
stripped binaries, where a **deterministic verifier makes correctness independent of the
model**, so the method can only improve AOT coverage. Precedent for method-as-contribution:
Guess & Sketch (ICLR 2024), LLM Compiler. Differentiator: the soundness gate + the new task
+ the paired-binary dataset.

**What will explicitly NOT be claimed (state these in both papers — reviewers reward it):**

- **Not** booting or running Windows (user-mode x86-64 only; full-system emulation is
  UTM SE's job and has no research novelty).
- **Not** beating a JIT. The target is *fastest legal interpreter*, closing part of the
  gap — not surpassing native-emitting DBT.
- **Not** AAA games as a deliverable. AAA binaries appear only as *analysis-only
  measurement subjects*; runtime demos are Doom/Quake-class and older/indie titles + real
  console EXEs.
- **Not** an LLM anywhere on the execution or translation hot path. All ML is offline,
  coverage-only, verifier-gated.

Each non-claim is a place a reviewer would otherwise reject you; naming them first converts
each into evidence that you understand your own problem. That is the whole game.

---

## 5. The one paragraph to remember

SIGIL is not "run Cyberpunk on an iPad." It is: **"here is the fastest x86 translator that
can legally exist on a platform that bans self-created code, here is exactly how much of a
real binary — up to AAA scale — is statically translatable and why, and here is a verified
neural method that provably widens that coverage without ever being trusted for
correctness."** Every piece of that is buildable from what's already in the repo, every
piece is honest, and every piece is publishable. The fantasy version runs one AAA game
badly and proves nothing. The real version is a systems paper, an ML paper, and a running
Doom on an iPad with zero executable pages. Build the real version.
