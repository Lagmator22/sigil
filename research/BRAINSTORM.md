# Big PC games on phones — where a new contribution could be

Date: 2026-11-15. Built from the reading notes in `research/notes/01`–`05` (70 PDFs,
kept locally in `research/papers/`) and three adversarial prior-art checks in
`notes/06`–`08`.

How far to trust this: the notes were written by Haiku agents. They read the papers,
some only partially (the CPU-translation slice is the thinnest), and several sources
were reachable only as search snippets. "Not found" below means not found in one pass,
not proven absent. Every idea needs its key papers read in full before a novelty claim
goes into a paper.

## 1. What the literature does not contain

Four of the five reading agents independently reported the same absence:

> No published study measures where a large PC game's CPU time, GPU time, memory,
> heat and battery go when it runs on a phone-class ARM device through translation.

Consequences they documented:

- Translator papers evaluate on SPEC and small programs, on plugged-in servers,
  laptops or dev boards. None models throttling, battery, or mixed fast/slow cores.
- The graphics translation layers (DXVK, vkd3d-proton, D3DMetal, the Winlator stack)
  have no academic papers at all.
- Software emulation of x86 memory ordering is measured at 48% average overhead in
  QEMU (Risotto), and at a few percent with Apple's hardware mode. No measurement on
  Qualcomm or MediaTek phone cores was found, so its cost on Android is unknown.
- The best published no-JIT system for iOS (iLand, OSDI 2026) reports its interpreter
  at 15–90x slower than native.
- Upscaling and frame-generation methods all assume the engine supplies motion
  vectors and depth, which an unmodified translated game does not.
- LLM binary-translation results rest on weak evaluation: unoptimised toy functions,
  tests-only correctness, no deterministic baseline (documented per paper in
  `notes/04`).

## 2. Candidate directions after the prior-art checks

| Rank | Direction | Prior-art verdict | Needs | Fit |
|---|---|---|---|---|
| 1 | Measurement study of translated PC games on ARM | incremental to substantial; looks open, two papers must be read first | Mac now; a Snapdragon phone and a Windows-on-ARM laptop to complete | IISWC, ISPASS, IMC, MobiSys |
| 2 | Selective x86 memory-ordering enforcement (only for thread-shared memory) | incremental to substantial; no instance found, hard to make sound | Snapdragon phone; Box64 or FEX internals | ASPLOS, CGO, EuroSys, VEE |
| 3 | Benchmark and critique of LLM binary translation | not separately checked; gap documented in `notes/04` and by our own results | nothing new; existing SIGIL code | NeurIPS Datasets & Benchmarks, ML4Code, ISSTA/FSE |
| 4 | Motion vectors synthesised in the graphics translation layer | incremental; core idea patented | desktop GPU first | I3D, HPG, EGSR |
| 5 | Render-pass restructuring for tile-based GPUs in the translation layer | not checked | Android phone, driver work | HPG, ASPLOS |
| 6 | Heat-aware control of resolution and frame generation | not checked | Android phone | MobiSys, MobiCom |

### 1 — The measurement study (recommended first)

One controlled run per game, broken down by layer: translated game code, the
translator itself, Wine, the graphics layer, GPU time and bandwidth, shader-compile
stutter, memory against native, and power and temperature over a long session — on
Apple Silicon (Game Porting Toolkit), a Snapdragon phone (Winlator / GameHub) and
Windows-on-ARM (Prism), against the same game on comparable native x86 hardware.

- Evidence it is open: 32 related studies tabulated in `notes/07`; the nearest are
  mobile-game power studies from 2012–2020 (no translation) and desktop GPU-trace
  characterisations.
- Must read first: "ARMing x86 Games: Accelerating Binary Translation"
  (DOI 10.1145/3711875.3729163; reported to target flag overhead in games, up to 18%)
  and Tan et al., EuroSys 2026 (x86-64 emulation on RISC-V). Neither could be opened.
  A paper about translating games may already contain part of the breakdown.
- Why first: it is the least risky, it is a recognised paper genre, and its result
  decides which of directions 2, 5 or 6 is worth building.
- Methods to copy from prior studies: disable stages to attribute cost; fixed stall
  threshold for stutter; report driver versions; control the CPU governor; never
  compare frame rate alone.
- A single new number already inside it: the cost of software memory-ordering
  emulation on phone cores, obtained by toggling the Box64 / FEX strictness options
  on real games. Nobody appears to have published it.

### 2 — Selective memory-ordering enforcement

Translators either pay for x86 ordering everywhere or expose a per-game switch that
users flip by trial and error (Box64 ships hand-written per-program profiles and
auto-enables strict mode for Unity/Mono). The idea: detect at run time which memory is
shared between threads and pay only there.

- Prior art: the sharing-detection mechanism exists for race detection (Aikido,
  ASPLOS 2012, which needed a hypervisor); Risotto and Arancini enforce ordering
  globally with fence merging; Lasagne removes 45.5% of fences statically (snippet).
  No translator using run-time sharing detection was found.
- Obstacles: sound tracking of when private memory becomes shared; the cost of that
  transition; ordering violations are rare and silent, so testing cannot prove safety.
- Gate: only worth starting if direction 1 shows the cost on phone cores is large.
- The second half of the idea (learning the other per-game switches with a safety
  net) was rated incremental, on a shallow search.

### 3 — Benchmark and critique of LLM binary translation

Our recompiler already matches Rosetta 2 on 27 kernels with no model, and the
published "LLM beats Rosetta" result used unoptimised binaries and no compiler
baseline. A benchmark with optimised binaries, a deterministic baseline, and
fuzzing-based checking (so far applied only to decompilers) would correct the record.
It needs the open-weight translation models re-run on our suite and a larger, standard
program set. This is the only direction that needs no new hardware; it is a critique,
not a breakthrough.

### 4 — Motion vectors in the translation layer

Downgraded. Honor patent US 12589298 (granted March 2026) covers matching objects
across frames from the drawing instruction stream and computing per-object motion
vectors; Pixelworks US 10147226 covers generating motion vectors by intercepting the
graphics API; cloud-gaming work derived them for video encoding in 2015. What was not
found: instrumenting the translated vertex shader with last frame's constants, jitter
injection, and feeding FSR-class upscalers for unmodified PC games. That is an
engineering contribution with a quality evaluation, and the patent is a
freedom-to-operate question for anything beyond research. The patent claims and the
two extrapolation papers that failed to download (ExtraSS, ExtraNet) are unread.

### 5 and 6 — unchecked

Both came out of the reading (nobody automates render-pass restructuring for tilers
with a cost model; governors tune frequency only, not resolution or frame generation)
and both need an Android phone. Neither has had a prior-art check.

## 3. Cheapest experiments that would confirm or kill each

| Step | What | Cost | Decides |
|---|---|---|---|
| A | Read the two unopened translation papers in full | an hour; PDFs must be fetched through a browser | whether direction 1's claim stands |
| B | On the Mac: run three owned games through Game Porting Toolkit; profile CPU time by layer with Instruments and GPU time with Metal counters | a few days | whether one layer dominates on Apple Silicon |
| C | On a Snapdragon phone: five games in Winlator with the memory-ordering options toggled; frame times and CPU profiles | a week; needs the phone | whether direction 2 is worth building |
| D | Re-run one open-weight LLM translator on the SIGIL suite at `-O2` against the recompiler | a few days | whether direction 3 has a clean headline |

## 4. Honest outlook

Nothing here is a guaranteed top-venue paper. Direction 1 is the most likely to be
accepted somewhere good and is achievable by one person; directions 2 and 5 are the
ones that could matter most for actually running games fast, and both need hardware
this project does not have yet and deeper systems work. A top-venue systems paper from
a first-time author usually also needs an experienced co-author or advisor to shape
the evaluation.
