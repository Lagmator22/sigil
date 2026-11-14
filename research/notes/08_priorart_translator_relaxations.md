# 08. Prior art: selective TSO enforcement and learned translator relaxations

Date of search: 2026-11-15. Method: about 25 web searches plus 2 WebFetch calls. Status tags: **OPENED** = page or PDF read through WebFetch; **SNIPPET** = known only from search-result excerpts or titles. The Khayet & Morrison PDF was fetched but returned compressed binary, so its content is SNIPPET only. The search was shallow, so an absence finding is weak evidence.

## 1. Prior-art table

| # | System / paper | Year, venue | URL | What it does about memory ordering or unsafe switches | Platform | Limits | Status |
|---|---|---|---|---|---|---|---|
| 1 | Lasagne: static binary translator for weak-memory architectures (Rocha, Sprokholt, Fink, Gouicem, Spink, Chakraborty, Bhatotia) | PLDI 2022 | https://pldi22.sigplan.org/details/pldi-2022-pldi/52/Lasagne-A-Static-Binary-Translator-for-Weak-Memory-Model-Architectures | Inserts x86-TSO-preserving fences into translated Arm code using verified IR mappings; fence merging/optimisation cuts fences by up to ~65%, average 45.5% | Static translation, Arm host | Static; no sharing analysis; runtime numbers not seen | SNIPPET |
| 2 | Risotto: DBT for weak-memory architectures (QEMU-based) | ASPLOS 2023 | https://research-repository.st-andrews.ac.uk/handle/10023/26704 | Verified x86-to-TCG and TCG-to-Arm mappings; finds QEMU fence errors; fence merging and weak fences; CAS translation | QEMU, Arm host | Enforces TSO everywhere (no sharing info); per excerpt, "Arm memory model does not facilitate optimal mapping" | SNIPPET |
| 3 | Arancini: hybrid static/dynamic translator for weak-memory hosts, formally guided | ASPLOS 2026 (DOI 10.1145/3779212.3790127) | https://www.st.ewi.tudelft.nl/sschakraborty/papers/ASPLOS2026-Arancini.pdf | Mixed-size accesses for Arm; verified mapping schemes; author claims up to 5x faster than QEMU-based translators | Arm and RISC-V targets | Speedup is author's claim; no sharing-based selectivity seen | SNIPPET |
| 4 | AtoMig: porting x86-TSO code to weak models via static shared-access analysis | ASPLOS 2023 | https://ipads.se.sjtu.edu.cn/_media/publications/atomig-asplos23.pdf | Static detection of shared-memory access patterns, then barrier insertion | Source-level porting, not a DBT | Static, source-level | SNIPPET |
| 5 | ArMOR: specifying and translating memory models (MOSTs), generates shims that inject fences | ISCA 2015 | https://www.cs.princeton.edu/research/techreps/978 | Architecture-independent spec of ordering (TSO on x86/SPARC); shim generation with fences | Framework, not measured here | Fences inserted statically per spec | SNIPPET |
| 6 | Cota et al., Pico DBT for QEMU using ArMOR rules (cited via a 2017 paper) | 2017 (citing paper) | https://arxiv.org/pdf/2009.03846 (cites Cota et al.) | Applies ArMOR rules in a QEMU-based translator | QEMU | Pico CGO 2011 paper itself not found | SNIPPET |
| 7 | Pico (original) | CGO 2011 | not found | Not checked | n/a | Not found | not checked |
| 8 | Aikido: accelerating shared-data dynamic analyses (authors not verified) | ASPLOS 2012 | https://people.csail.mit.edu/jansel/papers/2012asplos-aikido.pdf | Page-protection-based detection of pages touched by more than one thread; instrumentation only on shared-page accesses; uses binary rewriting plus a hypervisor for per-thread page protection. Used for race detection, not memory ordering | x86 Linux, PARSEC | Analysis tool, not ordering; needs hypervisor support; race-detector focus | SNIPPET (abstract-level) |
| 9 | KARD: data race detection with per-thread memory protection (Microsoft Research) | year not verified | https://www.microsoft.com/en-us/research/?p=707827 | Per-thread protection keys to detect inconsistent lock use; reports 7.0% geomean overhead on PARSEC/SPLASH-2x | x86 | Race detection only | SNIPPET |
| 10 | HMTRace: hardware-assisted memory-tagging-based data race detection | arXiv 2404.19139 (2024) | https://arxiv.org/pdf/2404.19139 | Uses memory tagging for race detection | Title/abstract only | Race detection, not ordering | SNIPPET (title) |
| 11 | Khayet & Morrison: "Arm Weak Memory Consistency on Apple Silicon: What Is It Good For?" | ASPLOS 2026 (DOI 10.1145/3779212.3790129) | https://www.cs.tau.ac.il/~mad/publications/asplos2026-TSO.pdf | Compares Apple TSO mode with Arm mode; claims TSO mode keeps Arm weak-memory optimisations, typically within 3% of Arm mode; per excerpt, Apple's CPU drops Arm optimisations only on conflicting shared-memory accesses; violation detection described as more precise than Intel's | Apple M-series only | Hardware; PDF unreadable via fetch; rollback mechanics not confirmed | SNIPPET (PDF fetched, unreadable) |
| 12 | Wrenger, Töllner, Lohmann | 2024 | not opened | Measures M1 Ultra TSO vs Arm: 8.94% average slower on SPEC CPU 2017 FP | Apple M1 Ultra | Apple only; FP only | SNIPPET (cited in Khayet search result) |
| 13 | InvisiFence (speculative SC/TSO enforcement in hardware; authors and year not verified) | year not verified | https://people.ee.duke.edu/~sorin/ece652/invisifence.pdf | Hardware speculation with rollback for consistency enforcement | Simulated hardware | Hardware-only; not a DBT | URL only |
| 14 | Microsoft Prism/ARM64EC: /volatileMetadata | Current MSVC docs | https://learn.microsoft.com/en-us/cpp/build/reference/volatile | Emits metadata marking volatile accesses so the emulator avoids acquire/release on all memory; without metadata, emulator treats all addresses as volatile | Windows on Arm | This is compiler metadata, not run-time sharing detection; no XTA source found | SNIPPET |
| 15 | Linux arm64 "Support the TSO memory model" (Hector Martin, Zayd Qumsieh, Apple) | Apr-May 2024 patch series | https://lore.kernel.org/asahi/20240411-tso-v1-1-754f11abfbff@marcan.st/T/ | Proposes PR_{GET,SET}_MEM_MODEL prctl for TSO on always-TSO CPUs; motivated by FEX/Rosetta-style emulation | Apple CPUs | Will Deacon objected (fragmentation); Ard Biesheuvel unconvinced (May 2024); no merge found | SNIPPET |
| 16 | FEX-Emu TSO options (vector TSO, memcpy TSO) | FEX-2404 release notes | https://fex-emu.com/FEX-2404/ | TSO on/off; sub-options "Vector TSO" (described as HUGE cost) and "Memcpy TSO" (up to ~5% CPU in inlined copies); recommends TSO on, sub-options off for LRCPC/LRCPC2 cores | Arm64 Linux; Snapdragon 8cx Gen 3 mentioned in 2406 notes | No percentages for Vector TSO | SNIPPET |
| 17 | Box64 BOX64_DYNAREC_* switches and per-program rc profiles | current main | https://raw.githubusercontent.com/ptitSeb/box64/main/docs/USAGE.md | Documents STRONGMEM ("Enable the emulation of x86 strong memory model"), SAFEFLAGS, BIGBLOCK, X87DOUBLE, FASTNAN, FASTROUND, DIRTY, CALLRET; per-executable sections in .box64rc with a shared [*] section | Arm, RV64, LA64 | Manual profiles; STRONGMEM level meanings (0-3) not in USAGE.md; level semantics from Debian/mankier mirrors only | OPENED (USAGE.md) |
| 18 | Box64 automatic STRONGMEM heuristics | Changelog / Debian man page | https://dyn.manpages.debian.org/trixie/box64-rk3588/box64.1.en.html | Auto-applies BIGBLOCK=0 and STRONGMEM=1 when MonoBleedingEdge is detected; auto STRONGMEM=1 for Wine programs loading UnityPlayer.dll | Arm | Name-based heuristic, hand-written | SNIPPET |
| 19 | Learned DBT optimisation selection (OI-DBT, HQEMU) | c. 2020 | not opened | ML picks optimisation sequences per region; speedups 1.26x and 1.15x (author figures) | LLVM-based DBTs | Optimisations, not memory-ordering or unsafe-switch selection; not runtime-validated | SNIPPET |
| 20 | Learned translation rules (Jiang et al.), and 2024 system-level DBT with learned rules | MICRO 2020; arXiv 2402.09688 | https://arxiv.org/pdf/2402.09688 | Learns guest-to-host rules offline; 2024 paper reports a 5% slowdown in system emulation | QEMU | Rule learning, not per-app knob tuning | SNIPPET |
| 21 | Game-startup configuration ML (patent) | US patent (no number verified) | https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/12348665 | Learns best configuration per game startup scenario | Consumer gaming | Not an emulator; patent text not read | SNIPPET |
| 22 | Winlator presets (COMPATIBILITY, STABILITY, INTERMEDIATE) | Current | https://mintlify.wiki/brunodev85/winlator/graphics/box86-box64-presets | Hand-authored preset bundles for Box86/Box64 | Android | Frontend; manual | SNIPPET |
| 23 | Apple hardware TSO toggle (commentary) | 2020 forum | https://redlib.ssps.io/r/hardware/comments/i0mido/apple_silicon_has_a_runtime_toggle_for_tso_to (mirror, SNIPPET) | Reports the runtime TSO toggle on Apple silicon | Apple | Forum | SNIPPET |
| 24 | Qualcomm Oryon TSO | n/a | none found | Only a Hacker News comment, unverified, saying Qualcomm did not implement TSO | Snapdragon X | No primary source | not confirmed |

Not found: an ARM MTE-based or pointer-authentication ownership scheme used in a DBT for ordering; any Neoverse, Ampere or A64FX TSO documentation (only a Catalin Marinas remark that Fujitsu may have a comparable mode, SNIPPET); any non-Apple phone-core software-TSO measurement.

## 2. Verdict

**(1) Run-time sharing-based selective TSO enforcement in a binary translator: no instance found.**
- The mechanism is prior art in a neighbouring field. Aikido (ASPLOS 2012) identifies shared pages by page protection and instruments only accesses to them. Its own abstract, per the search excerpt: "a hybrid of existing hardware features and dynamic binary rewriting to detect thread communication with low overhead." It targets race analysis, not ordering.
- Hardware analogue: Khayet & Morrison (ASPLOS 2026, SNIPPET) say Apple's CPU drops reordering only when it sees conflicting shared-memory accesses. That is conflict-driven selectivity in silicon.
- Closest translator-side evidence: Risotto and Arancini enforce TSO globally with fence merging. Neither, per the excerpts, uses sharing information.
- Part A's novelty therefore lies in the application to DBT fence elision, not in the sharing-detection mechanism.

**(2) Automatic inference or validation of per-application translator relaxations: not found as a system.**
- Box64 already has name-based auto-enablement (STRONGMEM=1 for MonoBleedingEdge and UnityPlayer.dll, SNIPPET) and hand-written per-program profiles (OPENED).
- Learning in DBTs targets optimisations or offline rules (rows 19-20), not runtime unsafe switches with a safety net.
- No learned Wine, Proton or DXVK tuning was found; only a patent (row 21) and manual guides.
- Caveat: this is the weakest part of the search, and the absence may reflect shallow querying.

**(3) Technical obstacles.**
- Sound sharing detection must catch every escape path: pointers passed through the kernel (futex, I/O, shared mappings), JIT-generated code, and address arithmetic. Page granularity causes false sharing, which costs performance but not soundness. Missing an escape is a correctness bug.
- Transitions private to shared require re-protecting pages, flushing or retranslating code, and handling faults in the middle of translated blocks. Aikido needed a hypervisor for per-thread protection; this is a deployment barrier on phones.
- TSO violations are weak-memory outcomes that appear rarely. Post-hoc detection needs either happens-before instrumentation or hardware conflict tracking. Litmus tests and differential execution can find bugs but cannot prove their absence. Record/replay of a multi-threaded game is itself expensive and perturbs timing.
- Apple's detection works at the coherence level, which software cannot see directly. That is why Apple can be selective cheaply and software is harder.

**(4) Cost of software TSO on non-Apple phone cores.**
- No measurement of software TSO overhead on Snapdragon or MediaTek cores was found. The premise of "tens of percent" is not supported by what I found.
- Data points found: Apple hardware TSO vs Arm mode is about 3% in Khayet & Morrison (SNIPPET) and 8.94% on M1 Ultra FP workloads (Wrenger, SNIPPET). These measure a hardware mode, not software fences.
- FEX calls the Vector TSO sub-option a "HUGE" cost and gives no number (SNIPPET). Memcpy TSO can reach about 5% of CPU time (SNIPPET).
- Lasagne cuts fences by 45.5% on average (SNIPPET), which bounds how much selective elision could recover from fence reduction alone.
- Selective enforcement recovery: unknown. The upper bound is the share of memory accesses that are thread-private in each game, which I could not measure.

**(5) Honest novelty estimate.**
- **(A) Incremental to substantial.** Substantial if the work shows a sound escape-tracking scheme with a measured fence-reduction result on Arm phones. Incremental as a concept, since Aikido's mechanism and Apple's conflict-based hardware already exist. Main risk: reviewers will point to Aikido and to Apple's hardware.
- **(B) Incremental.** Auto-tuning emulator settings is a known genre (Box64 auto-enables, ML for DBT optimisation selection). Validating with differential execution is standard in compiler testing. "Learned heuristics with a safety net" appears novel in DBT options, but the parts are known.

## 3. Could not check
- Khayet & Morrison full text (PDF unreadable through WebFetch); rollback mechanics unverified.
- Pico (CGO 2011) original paper; ArMOR and Risotto full text; Arancini evaluation tables; Lasagne runtime tables.
- Microsoft XTA internals (no primary source found; "XTA" not confirmed by any source).
- FEX configuration reference and current TSO option list (only release notes seen).
- Box64 STRONGMEM level meanings 0-3 from primary source (only Debian/mankier mirrors).
- Linux PR_SET_MEM_MODEL status after May 2024.
- Aikido full text; KARD full text; HMTRace content.
- Qualcomm Oryon, Ampere, Neoverse and A64FX TSO documentation.
- Patent texts (rows 21 and the other patents).
