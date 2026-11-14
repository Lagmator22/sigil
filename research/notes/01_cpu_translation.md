# CPU binary translation (x86-64 -> ARM64): state of the art and open problems

Compiled 2026-11-15. Slice: CPU-side binary translation for running PC/console games on phones and tablets.

## Conventions and evidence levels

- PDF page numbers ("PDF p.N") are the page indices of the local file as rendered by the Read tool. For Elevator they match the printed page numbers.
- **READ** = I opened the local PDF with the Read tool at the pages listed. Pages not listed were not read.
- **WEB-READ** = I fetched the non-PDF page with WebFetch; the text is a summarizer's output, so quotes from it are marked as such.
- **SNIPPET** = the claim came from a search-result snippet, not from a document I opened. Treat as unverified.
- Claims about what a paper "demonstrates" are kept separate from what it "claims" or "speculates".
- I did not look at phone-specific or iOS-specific translation literature. Where I say "nobody has measured X", I mean "I did not find X in the sources I read", not a proof of absence.

## Summary of coverage

- 13 papers/technical reports and 1 conference slide deck downloaded to `/Users/lagmator22/sigil/research/papers/01_cpu_translation/`, each checked with `file` as a real PDF.
- Read with the Read tool: all 14 PDFs, at 1 to 6 pages each (intro, evaluation, and limitations where the paper had them). Several papers were read only through pp.1-2 and are flagged below.
- Not obtained as PDFs: Lasagne (PLDI 2022), HQEMU (CGO 2012 and TPDS 2014), Remill/McSema, rev.ng, LLBT (2014), Arancini full paper, Microsoft Prism, ExaGear, the EuroSys 2026 Box64/RISC-V paper, and the Android Windows-layer stack. See the final section.

---

## Works

### 1. Elevator (2026), deterministic fully static x86-64 to AArch64 translation

- **Citation:** Hongyu Chen, James McGowan, Michael Franz. "Deterministic Fully-Static Whole-Binary Translation without Heuristics." arXiv:2605.08419v2 [cs.CR], 13 May 2026 (the search results listed it as "Fully-Static Whole-Binary Translation without Heuristics"; the PDF title is the one above). UC Irvine. Not a peer-reviewed venue record as far as I can tell.
- **URL:** https://arxiv.org/abs/2605.08419 (PDF https://arxiv.org/pdf/2605.08419)
- **Local file:** `2026_chen_elevator_fully_static_sbt.pdf`. READ: PDF pp.1-4, 8-18 (pp.5-7 not read).
- **Problem and key idea:** Static lifters must decide which bytes are code and which are data, a decision the authors say is undecidable in general (PDF p.3, citing Horspool and Marovac). Elevator avoids the decision: for every byte it generates a separate control-flow path for every feasible interpretation (as data, as an opcode, as an operand), prunes only paths that terminate abnormally, and composes precompiled LLVM "tiles" per x86 instruction into a stand-alone AArch64 ELF that embeds the original x86 bytes as read-only data (PDF pp.1, 4, 11). Calls, returns, and indirect branches are handled with a lookup table plus ABI-translation stubs at the x64/AArch64 boundary (PDF pp.8-11).
- **Evaluation setup:** SPEC CPU2006 integer only (SPECfp excluded: "because full translation of SPECfp 2006 binaries would require additional engineering to handle the SSE and x87 floating-point repertoire without yielding proportional scientific insight", PDF p.12). Target: Ampere Altra server (Arm Neoverse-N1 cores), 64 single-threaded cores at 3.0 GHz, 64 GB DDR4 (PDF p.13). Baselines: native AArch64 (gcc 13.3.0, -O2 and -O3), QEMU 8.2.2 user mode, Box64 (PDF p.12).
- **Headline numbers (READ, PDF p.14, Table 1):** geometric-mean runtime slowdown vs native: Elevator 4.88x (-O2) and 4.79x (-O3); Box64 1.58x and 1.62x; QEMU 7.24x and 7.69x. Executed-instruction inflation: Elevator 7.12x and 7.05x (PDF p.15). Translation time tracks input .text size (Pearson r = 0.9993) and reaches about 167 s for the whole suite at -O3 (PDF p.14).
- **Code size (READ, PDF p.17-18):** translated .text is 47.5x to 62.5x the native AArch64 .text; geometric mean 53x (-O2) and 54x (-O3). Table 3 decomposes this into 7x per-instruction lowering, 3.71x tiles per valid decode byte, and 2.04x for non-real-offset encodings. The authors write that "no post-translation size reduction is applied" (PDF p.17).
- **Correctness (READ, PDF p.13):** per-instruction tests with over 100,000 inputs per instruction; end-to-end output comparison on all SPECint runs and their custom control-flow tests.
- **Limitations (authors' words, READ):**
  - Dynamic-only code: "Dynamic translators discover code by following the program counter at runtime, so computed branches, indirect calls, and any code introduced through dlopen, self-modification, or JIT compilation have no form that an ahead-of-time pipeline can consume." (PDF p.12). Elevator does not handle these, and says so by implication: it only supports "dynamically linked binaries" (PDF p.10).
  - Unsupported ISA: "When we encounter unsupported instructions, which currently consist principally of x64's AVX2 and later wide-vector extensions, we insert an interrupt instruction in place of a tile." (PDF p.8). Floating point (SSE scalar and x87) is only partly covered; SPECfp was not run.
  - Exceptions: "Elevator does not yet support exception handling" (PDF p.13, on 471.omnetpp, whose source was edited to remove throws).
  - Code size: 53x to 54x text expansion. The authors defer optimization of footprint to deployments where size is not a constraint (PDF p.17).
  - Wall-clock reference point: the paper frames Box64 as "a production-quality engineering artifact" and says the comparison is not like-for-like (PDF p.12).
- **What the paper demonstrates vs claims:** Demonstrates: a deterministic, heuristic-free, fully static translation of the whole SPECint 2006 integer suite that runs about 1.5x faster than QEMU user mode on a server-class Arm chip, with 53x code expansion. Claims: the output "can be tested, validated, certified, and/or cryptographically signed before deployment" (abstract). Speculates: "rapid 'stop-gap' cross-ISA portability" in supply-chain disruption (PDF p.2). Not shown: any game, any phone or tablet, any AVX code, any JIT or self-modifying code.
- **Relevance to us:** The trade-off is exact. Elevator buys determinism and offline testability at the cost of code size, and it cannot consume runtime-generated code. Both properties matter for large games.

### 2. LLMSbt, "No More Translation at Runtime: LLM-Empowered Static Binary Translation" (2026)

- **Citation:** Zhibo Liu, Huaijin Wang, Wai Kin Wong, Daoyuan Wu, Shuai Wang. EuroSys '26 (Edinburgh, 27-30 April 2026), DOI 10.1145/3767295.3803600 per the PDF header; arXiv:2610.05999 (PDF header dated 5 Oct 2026). Nanjing University, HKUST, Lingnan University.
- **URL:** https://arxiv.org/abs/2610.05999 (PDF https://arxiv.org/pdf/2610.05999)
- **Local file:** `2026_liu_llm_no_more_translation_static_bt.pdf`. READ: PDF pp.1-3, 10-14 (pp.4-9 and the appendix not read).
- **Problem and key idea:** Dynamic translators are slow and static lifters are unreliable (abstract, PDF p.1). The authors propose an assembly-to-assembly static translation. An LLM (GPT-4, PDF p.10) produces AArch64 snippets for x86-64 snippets of 1 to 7 or more instructions, each snippet is checked by symbolic equivalence (angr, PDF p.10), and verified snippets are stored as reusable rules. The pipeline uses RetroWrite for disassembly and symbolization (PDF p.10).
- **Evaluation setup:** 23 user-level programs including CHStone, Coremark-Pro, SPEC CPU, Zydis, and yyjson (Table 4, PDF p.11). Platforms: Rockchip RK3588 ("ARMv8.2-based", PDF p.10; its core layout is not described in the paper) and a Kunpeng 920 Huawei Cloud VM for the ExaGear comparison (PDF p.10). Baselines: QEMU, Instrew, McSema (Table 5), and ExaGear (Table 6).
- **Headline numbers (READ):**
  - 3,149 rules collected, covering 148 unique x86-64 instructions and 102 AArch64 instructions (PDF p.11). Rule collection "consumed approximately 2,036K tokens, totaling less than $130" (PDF p.11).
  - Runtime overhead vs native on rk3588 (Table 5, PDF p.12): LLMSbt 1.03x to 1.86x. QEMU 2.97x to 33.97x. McSema 1.49x to 46.04x with several failures. Instrew mostly above 100x.
  - Against ExaGear on Kunpeng 920 (Table 6, PDF p.12): LLMSbt 1.09x to 2.44x; ExaGear 2.13x to 48.47x.
  - Profiling (Table 8, PDF p.12): translated binaries show more cache misses, and the authors interpret this as "the translation process does not account for memory layout".
- **Limitations (authors' words, READ):**
  - Target scope: "Our current implementation targets user-level single-threaded C programs compiled without anti-analysis techniques like obfuscation or self-modification." (PDF p.10). Also "as we currently exclude x87 FPU instructions" (PDF p.10).
  - Concurrency: "Translating concurrent programs is challenging due to the different memory models between architectures." (PDF p.12). They point to fence insertion in lifted IR as a possible route but do not implement it.
  - C++: "C++ features like exceptions and virtual functions ... present unique hurdles for binary rewriting" (PDF p.13).
  - Floating point: "we exclude these instructions from our implementation, leaving a more efficient automated method as future work" (PDF p.13).
  - System calls: "Our evaluation targets user-level applications where dynamically linked native libraries handle system calls" (PDF p.13). They note inconsistencies in binary data structures between Linux kernels of different architectures.
  - Manual fallback: "we manually created 68 translation rules for cases in which LLM failed" (PDF p.13).
  - Threats to validity (PDF p.10): ABI handling for "specialized data types (e.g., floating-point and vectors)" and "non-standard ABIs".
  - Microarchitecture: "the performance is heavily influenced by microarchitectural features, such as pipelining, branch prediction, and caching" (PDF p.12). The authors do not solve this.
- **What the paper demonstrates vs claims:** Demonstrates: on 23 small-to-medium user programs, a rule set built for under $130 gives 1.03x to 2.44x overhead on two Arm boards. Claims: "near-native performance while remaining portable" and "substantially outperforms" ExaGear (abstract and PDF p.1-2). Note: the programs are small single-threaded C codes, and the comparison to ExaGear is on a different platform than the QEMU comparison. Speculates: "a promising new avenue for research" (PDF p.14).
- **Relevance:** The rule-based idea is attractive for games because rules are reusable across binaries. But the scope excludes exactly the things games do (threads, C++ exceptions, floating point and vectors, dynamic code).

### 3. Arancini (ASPLOS 2026), hybrid binary translator for weak-memory architectures

- **Citation:** Sebastian Reimers, Dennis Sprokholt, Theofilos Augoustis, Simon Kammermeier, Martin Fink, Tom Spink, Rodrigo Rocha, Redha Gouicem, Soham Chakraborty, Pramod Bhatotia. "Arancini: A Hybrid Binary Translator for Weak Memory Model Architectures." ASPLOS '26, Pittsburgh, 22-26 March 2026. DOI 10.1145/3779212.3790127 (SNIPPET).
- **URL:** Paper: not obtained (see final section). Slides that I downloaded: https://dse.in.tum.de/wp-content/uploads/2026/03/Arancini-Asplos26-unrolled.pdf
- **Local file:** `2026_reimers_arancini_asplos26_slides.pdf` is the authors' slide deck, not the paper. READ: slides 1-3 and 8-10 only, which contain motivation and no results.
- **Problem and key idea (SNIPPET):** Hybrid static and dynamic translation with mapping schemes for x86 TSO to Arm, verified formally.
- **Headline numbers (SNIPPET only):** "up to 5x faster than QEMU-based translators", multi-threaded suite, Arm and RISC-V backends. I did not verify these numbers and I did not read the results slides.
- **Limitations:** Not read. I have no authors' limitations quotes.
- **Relevance:** Directly relevant because it is the latest hybrid design for the memory-ordering problem. The paper itself needs to be retrieved before any claim about it is used.

### 4. Risotto (ASPLOS 2023), dynamic translator for weak-memory architectures

- **Citation:** Redha Gouicem, Dennis Sprokholt, Jasper Ruehl, Rodrigo Rocha, Tom Spink, Soham Chakraborty, Pramod Bhatotia. "Risotto: A Dynamic Binary Translator for Weak Memory Model Architectures." ASPLOS '23, pp. 107-122. DOI 10.1145/3567955.3567962 (SNIPPET for DOI and pages).
- **URL:** https://research-repository.st-andrews.ac.uk/handle/10023/26704
- **Local file:** `2023_gouicem_risotto_dbt.pdf`. **Important:** this file is the ASPLOS '23 submission draft (its header reads "ASPLOS'23 Submission #391 – Confidential Draft – Do Not Distribute!!"), not the camera-ready version. Numbers below may differ from the published paper. READ: PDF pp.1-2, 10-13.
- **Problem and key idea:** QEMU's TCG IR does not preserve x86 TSO on Arm. The authors formalize TCG IR's memory model, prove x86-to-TCG and TCG-to-Arm mapping schemes correct in Agda (PDF p.2, p.13), add fence merging, a direct translation of x86 CMPXCHG to Arm casal, and a dynamic linker that calls native shared libraries instead of translating guest libc (PDF pp.2, 10).
- **Evaluation setup:** Two-socket Marvell ThunderX2 CN9975 (ARMv8.1, 224 hardware threads), 256 GB RAM. Baseline: QEMU 6.1.0 user mode (PDF p.10-11). Benchmarks: PARSEC 3.0 (raytrace and x264 omitted) and Phoenix; OpenSSL and SQLite (PDF pp.10-11).
- **Headline numbers (READ, draft):**
  - "improves the emulation performance by 6.7% on average over 'erroneous' QEMU", up to 19.7% (PDF p.1, p.11).
  - Fence cost in QEMU's mapping: "fences account for a large portion of the execution time of our benchmarks, up to 75% (for freqmine), 48% on average" (PDF p.11).
  - Native shared libraries: OpenSSL speedups from 1.4x to 23x over QEMU; the paper says the dynamic linker "matches the speed of native execution" for those libraries (PDF p.11).
  - Math library functions: 1x (sqrt) to 10x (cos) over QEMU; the paper states it does not match native, which achieves up to 25x (PDF p.12).
  - CAS micro-benchmark: Risotto beats QEMU "only when there is no contention ... by up to 53% (14.5% on average)" (PDF p.12).
- **Limitations (authors' words and text, READ):**
  - Shared-library mismatch: "Using native libraries may cause inconsistencies due to the mismatch in memory models." (PDF p.10).
  - Dependency tracking omitted: "We carefully analyze dependencies in Arm and discover their behavior to be quite intricate. We thus elect to eliminate them with our mappings." (PDF p.13).
  - QEMU is basic-block granular, so inserting fences across a block boundary may be "unnecessarily strong" (PDF p.13).
  - The paper's model is user mode only (PDF p.2).
  - Related work states that Apple's and Microsoft's translators "are closed source with scarcely available technical details" (PDF p.13), which is useful context for why the open literature lacks commercial-grade internals.
- **What it demonstrates vs claims:** Demonstrates on PARSEC/Phoenix/OpenSSL/SQLite that fence placement and native-library linking help over QEMU; the fence-cost measurement (up to 75%) is the paper's own. Claims: "correct and efficient emulation" on Arm. The formal proofs are of mapping schemes and TCG optimizations, not of the implementation.
- **Relevance:** The 48% average fence overhead in QEMU's mapping is the clearest number I found for the cost of x86 TSO on weak Arm. Phones are weak-Arm hosts, so the number matters.

### 5. Khayet and Morrison (ASPLOS 2026), Arm weak memory on Apple silicon

- **Citation:** Yossi Khayet, Adam Morrison. "Arm Weak Memory Consistency on Apple Silicon: What Is It Good For?" ASPLOS '26, Pittsburgh, 22-26 March 2026 (first page 191 per the PDF). DOI 10.1145/3779212.3790129 (PDF p.1). Tel Aviv University.
- **URL:** https://www.cs.tau.ac.il/~mad/publications/asplos2026-TSO.pdf
- **Local file:** `2026_khayet_arm_weak_memory_apple_silicon.pdf`. READ: PDF pp.1-2 only (the evaluation and root-cause sections were not read).
- **Problem and key idea:** Whether Arm's weak model gives a performance advantage over x86 TSO. The authors test this on Apple M-series CPUs, whose runtime-configurable TSO mode is "originally introduced to support code generated by Apple's Rosetta x86-to-Arm translator" (PDF p.2). They test whether the TSO mode keeps Arm's weak-memory optimizations when no observable TSO violation occurs, and trace the remaining slowdowns to Apple's implementation.
- **Evaluation setup:** Apple M-series CPUs, comparing TSO and Arm modes, across 49 applications including SPEC CPU 2017, PARSEC and SPLASH-2 (PDF p.2).
- **Headline numbers (READ):** Harmonic mean of per-application TSO slowdowns: 4.2% over the whole suite, 1.9% after excluding seven outliers; most non-outlier applications slow down by at most 3%; the largest non-outlier average slowdown is 11.5% (PDF p.2). The authors state that "the M4 already resolves the SIMD slowdown" (PDF p.2).
- **Correction to a snippet:** The search snippet attributed "8.94%" to this paper. In the PDF, 8.94% and 22% are the prior-work numbers the authors cite for M1 (SPEC CPU 2017 FP and Geekbench, PDF p.2), not this paper's results.
- **Limitations (authors' words, READ):** The central claim is restricted to Apple silicon: "Our analysis reveals that observed TSO slowdowns stem from artifacts of Apple's TSO implementation that are not rooted in TSO's ordering requirements" (PDF p.1). They also state that a slowdown would refute their hypothesis "only if the slowdown occurs despite all our assumptions holding" (PDF p.2). The seven outliers are excluded from the headline mean.
- **Relevance:** This is the most important negative-to-positive result for mobile. TSO costs little on hardware that implements it well, but this hardware is Apple's. I did not find a measurement of TSO cost on Qualcomm or MediaTek Arm cores, which are the likely phone hosts.

### 6. Jiang et al. (MICRO 2020), "More with Less": parameterized learned translation rules

- **Citation:** Jinhu Jiang, Rongchao Dong, Zhongjun Zhou, Changheng Song, Wenwen Wang, Pen-Chung Yew, Weihua Zhang. "More with Less – Deriving More Translation Rules with Less Training Data for DBTs Using Parameterization." MICRO 2020 (53rd IEEE/ACM), DOI 10.1109/MICRO50266.2020.00043 (PDF p.1). Fudan, Minnesota, Georgia.
- **URL:** The PDF was downloaded from https://www.microarch.org/micro53/papers/738300a415.pdf
- **Local file:** `2020_jiang_more_with_less_learned_rules.pdf`. READ: PDF pp.1-2 only.
- **Problem and key idea:** Learning-based DBT uses symbolic verification to derive guest-to-host translation rules from source code compiled for both ISAs. Rules are scarce; SPEC CINT2006 dynamic coverage is only 69.7%. The authors parameterize rules by opcode and addressing mode to derive new rules from the same training set (PDF p.1-2).
- **Evaluation setup:** QEMU 4.1 with the parameterized rules, on SPEC CINT2006 (PDF p.1).
- **Headline numbers (READ):** 2,724 learned rules expanded to 86,423; dynamic coverage from 69.7% to 95.5%; "about 24% performance improvement compared to enhanced learning-based approach" (PDF p.1); "an average of 1.24X speedup" (PDF p.2). Only 7 instructions cannot be derived (PDF p.2).
- **Limitations (READ):**
  - Source dependence: "the binaries (in different ISAs) compiled from the same source program should be semantically equivalent" and the workflow in Fig. 1 starts from source code (PDF p.1-2). Closed-source games cannot be used as training input.
  - Training data scale: "less than 5% of the statements are executed at runtime", so a comprehensive rule set needs very large training data (PDF p.2).
  - Coverage still below 100% (95.5%), and uncovered code falls back to emulation.
- **What it demonstrates vs claims:** Demonstrates that parameterization raises rule coverage on SPECint from the same training set and gives a 1.24x average over the learned baseline in QEMU. Speculates that the approach "can thus achieve higher performance" in general (PDF p.2).

### 7. Jiang et al. (arXiv 2024), system-level DBT with learned rules

- **Citation:** Jinhu Jiang, Chaoyi Liang, Rongchao Dong, Zhaohui Yang, Zhongjun Zhou, Wenwen Wang, Pen-Chung Yew, Weihua Zhang. "A System-Level Dynamic Binary Translator using Automatically-Learned Translation Rules." arXiv:2402.09688 [cs.OS], 15 Feb 2024. Fudan, Minnesota, Georgia.
- **URL:** https://arxiv.org/abs/2402.09688 (PDF https://arxiv.org/pdf/2402.09688)
- **Local file:** `2024_jiang_system_level_dbt_learned_rules.pdf`. READ: PDF pp.1-2 only.
- **Problem and key idea:** Learned rules were only applied to user-level emulation. Applying them to full-system emulation with QEMU causes a slowdown because the learned code keeps guest CPU state in host registers, and every context switch to QEMU has to synchronize it. The authors propose reducing state-maintenance overhead (delayed parsing, fewer context switches, better scheduling).
- **Evaluation setup:** QEMU 6.1 system mode, SPEC CINT2006 and real-world applications (PDF p.1).
- **Headline numbers (READ):** Naive learned rules in system mode cause "an average of 5% slowdown" (abstract, PDF p.1). With optimizations: "an average of 1.36X speedup over QEMU 6.1 using SPEC CINT2006 and 1.15X on real-world applications" (PDF p.1). Optimizations eliminate "48.83% of all operations that are related to maintaining guest CPU states" (PDF p.2).
- **Limitations:** The same source-based training requirement applies (PDF p.2). The system-mode experiments were on SPEC, not on games. I did not read the evaluation section for their full discussion of limitations.
- **Relevance:** The guest-state synchronization issue appears in any translator that mixes translated code with a helper runtime. It is a concrete source of overhead for interrupts, syscalls and helper calls, which games make often.

### 8. Song et al. (USENIX ATC 2019), enhanced learning-based DBT

- **Citation:** Changheng Song, Wenwen Wang, Pen-Chung Yew, Antonia Zhai, Weihua Zhang. "Unleashing the Power of Learning: An Enhanced Learning-Based Approach for Dynamic Binary Translation." USENIX ATC 2019, Renton WA, 10-12 July 2019 (first page 77 per the PDF; the page range 77-90 is from a USENIX program SNIPPET).
- **URL:** https://www.usenix.org/conference/atc19/presentation/song (PDF https://www.usenix.org/system/files/atc19-song_0.pdf)
- **Local file:** `2019_song_enhanced_learning_dbt_atc.pdf`. READ: PDF pp.1-2 (title page and introduction) only.
- **Problem and key idea:** Learned rules require guest and host code from the same source statement to be strictly semantically equivalent. The authors argue this is "often unduly restrictive" and keeps architecture-specific instructions out of rules. They relax the equivalence requirement and add constraints that keep the rules sound when applied (abstract, PDF p.1-2).
- **Evaluation setup:** QEMU-based, SPEC CINT2006 (PDF p.1).
- **Headline numbers (READ):** Dynamic coverage 55.7% to 69.1%; static coverage 52.2% to 61.8%; "up to 1.65X performance speedup with an average of 1.19X" (abstract, PDF p.1).
- **Limitations:** I did not read the section on the constraints. The soundness of relaxed rules depends on those constraints, which I could not verify here.

### 9. Wang, Yew, Zhai, McCamant (USENIX ATC 2016), persistent code caching for DBT

- **Citation:** Wenwen Wang, Pen-Chung Yew, Antonia Zhai, Stephen McCamant. "A General Persistent Code Caching Framework for Dynamic Binary Translation (DBT)." USENIX ATC 2016, Denver CO (first page 591 per the PDF).
- **URL:** https://www.usenix.org/conference/atc16/technical-sessions/presentation/wang (PDF https://files.usenix.org/s3fs-public/cdn/atc16_paper-wang.pdf)
- **Local file:** `2016_wang_general_persistent_code_cache_dbt.pdf`. READ: PDF pp.1-2 only.
- **Problem and key idea:** Short-running programs and programs with few hot code regions (JavaScript and C# applications, per the authors) spend too much time translating. The authors persist translated code and reuse it across runs and across applications, including code from dynamically generated sources (PDF p.1, abstract).
- **Evaluation setup:** A retargetable DBT (HQEMU, per the intro, PDF p.2); C/C++ and JavaScript workloads (abstract).
- **Headline numbers (READ):** "76.4% performance improvement on average compared to the original DBT system without helper threads, and 9% performance improvement on average over the same DBT system with helper threads when code reuse is combined with help threads" (abstract, PDF p.1).
- **Limitations:** I did not read the evaluation or limitations sections, so I have no authors' stated limits.
- **Relevance:** This is the only paper I read that addresses reuse of translated code for runtime-generated code, which is the JIT-engine case for games. It did not measure a game and did not study storage or thermal limits on phones.

### 10. Altinay et al. (EuroSys 2020), BinRec: dynamic binary lifting and recompilation

- **Citation:** Anil Altinay, Joseph Nash, Taddeus Kroes, Prabhu Rajasekaran, Dixin Zhou, Adrian Dabrowski, David Gens, Yeoul Na, Stijn Volckaert, Cristiano Giuffrida, Herbert Bos, Michael Franz. "BinRec: Dynamic Binary Lifting and Recompilation." EuroSys '20, Heraklion, 27-30 April 2020. DOI 10.1145/3342195.3387550 (PDF p.1).
- **URL:** https://download.vusec.net/papers/binrec_eurosys20.pdf
- **Local file:** `2020_altinay_binrec.pdf`. READ: PDF pp.1-2 only.
- **Problem and key idea:** Static disassembly cannot reliably find indirect-branch targets or separate code from data. BinRec traces the binary's execution, lifts only observed code to LLVM IR, and lowers the IR back to a standalone "recovered" binary, so LLVM passes can be applied (PDF p.1-2).
- **Evaluation setup (READ, intro only):** SPEC INT2006, including C++ programs; comparison with McSema and Rev.ng on optimized binaries (PDF p.2).
- **Headline numbers (READ, intro):** Control-flow-integrity hardening with "slowdowns of 0.98x - 1.29x, depending on the optimization level of the binary" (PDF p.2).
- **Limitations (READ, paraphrased):** Coverage is limited to traced control flow. Unobserved paths are handled by a handler (stop, or incremental lifting). The pages I read describe lifting and recompiling x86-64 code, and I did not see a cross-ISA target. I did not read the evaluation to confirm whether the prototype targets any ISA other than x86-64.
- **Relevance:** A trace-driven lifter avoids the disassembly problem but inherits the coverage problem. For games, trace coverage across menus, levels and online modes is not practical to guarantee.

### 11. Engelke, Okwieka, Schulz (VEE 2021), Efficient LLVM-based DBT (Instrew generalized)

- **Citation:** Alexis Engelke, Dominik Okwieka, Martin Schulz. "Efficient LLVM-Based Dynamic Binary Translation." VEE '21 (first page 165 per the PDF; 7 pages in the ACM format), DOI 10.1145/3453933.3454022 (PDF p.1). TU Munich.
- **URL:** https://home.cit.tum.de/~engelke/pubs/2104-vee.pdf
- **Local file:** `2021_engelke_efficient_llvm_dbt_instrew.pdf`. READ: PDF pp.1-2 only.
- **Problem and key idea:** QEMU/TCG gives fine-grained translation and poor generated code, and HQEMU requires a modified LLVM. The authors generalize Instrew (LLVM-based DBT) to a new lifter that works at function granularity, allow new guest and host architectures (RISC-V as guest, AArch64 as host), and reuse host return-address prediction and register allocation (PDF p.1-2).
- **Evaluation setup:** SPEC CPU2017 (abstract, not read in full); QEMU, HQEMU and original Instrew as baselines.
- **Headline numbers (READ, abstract):** "having an emulation overhead of just 53% compared to QEMU with 648% and HQEMU with 124%" (abstract, PDF p.1). The abstract's wording is ambiguous, so I quote it rather than interpret it.
- **Limitations (READ, abstract):** The original Instrew "only supports same-architecture code generation" (PDF p.1). Instrew generalized here still does not target a commodity phone Arm core in the evaluation I read.
- **Relevance:** The function-granularity LLVM approach is the design closest to "static-like" translation at runtime, but it still needs runtime compilation, which constrains iOS.

### 12. Heakl et al. (arXiv 2024), "From CISC to RISC": LLM-guided assembly transpilation (CRT)

- **Citation:** Ahmed Heakl, Chaimaa Abi, Rania Hossam, Abdulrahman Mahmoud. "From CISC to RISC: Language-Model Guided Assembly Transpilation." arXiv:2411.16341 [cs.PL], 25 Nov 2024. MBZUAI.
- **URL:** https://arxiv.org/abs/2411.16341 (PDF https://arxiv.org/pdf/2411.16341)
- **Local file:** `2024_heakl_crt_cisc_to_risc_transpilation.pdf`. READ: PDF p.1 (abstract and intro start) only.
- **Problem and key idea:** A small LLM trained on x86 and ARM assembly pairs translates assembly to assembly, with no runtime component.
- **Headline numbers (READ, abstract):** "79.25% translation accuracy from x86 to ARMv5", "88.68% accuracy from x86 to RISC-V", and "1.73x speedup compared to Apple's Rosetta 2 virtualization engine" on Apple M2 hardware, with "2.41x better memory efficiency and 1.47x better energy consumption" (PDF p.1).
- **Limitations:** Not read beyond the abstract.
- **Relevance:** Same authors as Guaranteed Guess (below). The 1.73x and 2.41x figures recur in the 2025 paper.

### 13. Heakl et al. (arXiv 2025), "Guaranteed Guess": LLM transpiler with testing guarantees

- **Citation:** Ahmed Heakl, Sarim Hashmi, Chaimaa Abi, Celine Lee, Abdulrahman Mahmoud. "Guaranteed Guess: A Language Modeling Approach for CISC-to-RISC Transpilation with Testing Guarantees." arXiv:2506.14606 [cs.CL], 17 Jun 2025. MBZUAI and Cornell.
- **URL:** https://arxiv.org/abs/2506.14606 (PDF https://arxiv.org/pdf/2506.14606). Project page: https://ahmedheakl.github.io/Guaranteed-Guess/
- **Local file:** `2025_heakl_guaranteed_guess.pdf`. READ: PDF pp.1-2, 6-7.
- **Problem and key idea:** The translation is validated by unit tests run against the generated assembly. "Guarantee" means that the translation passes the tests, not a formal proof of equivalence.
- **Evaluation setup:** HumanEval-derived and BringUpBench programs, with unit tests and the output run as a binary (PDF p.6-7). Real-world case study on an Apple M2 Pro, comparing native ARM, Rosetta 2, and GG output, each run 100 times, geometric mean (PDF p.7). The number and identity of the case-study programs are not stated in the pages I read.
- **Headline numbers (READ):**
  - HumanEval-derived: "99% functional/semantic correctness" (abstract). BringUpBench: "49.23% exact match accuracy under -O0", with 17% of failures from context truncation (PDF p.7).
  - Compiler optimization: "For -O2 optimized code, accuracy drops to 45.12% (ARMv8) and 50.30% (ARMv5)" (PDF p.6).
  - Case study (PDF p.7, Fig. 3): execution time Rosetta 13.94 ms, GG 8.03 ms, native 7.39 ms. CPU energy Rosetta 7.50, GG 5.09, native 5.07. RAM Rosetta 2.49 MB, GG 1.03 MB, native 1.03 MB. These give the abstract's 1.73x, 1.47x and 2.41x.
- **Limitations (authors' words, READ):** "17% of failures stem from context truncation, indicating a key limitation of context window sizes" (PDF p.7). The -O2 drop is called "exposing the fragility of current LLMs under aggressive compiler transformations" (PDF p.6). The authors list no correctness guarantee beyond the tests.
- **What it demonstrates vs claims:** Demonstrates that a 1.5B-parameter model reaches high accuracy on small unit-tested programs at -O0 and fails often at -O2. The 1.73x vs Rosetta 2 comes from a small, unspecified program set on one laptop. Claims "guarantee" in the title; the guarantee is test-based.
- **Relevance:** Energy and memory figures are the only measured energy numbers for translated code that I read. They are on a laptop with a single small set of programs.

### 14. Bellard (USENIX FREENIX 2005), QEMU, a fast and portable dynamic translator

- **Citation:** Fabrice Bellard. "QEMU, a Fast and Portable Dynamic Translator." USENIX Annual Technical Conference, FREENIX Track, 2005 (first page 41 per the PDF).
- **URL:** https://www.usenix.org/legacy/events/usenix05/tech/freenix/full_papers/bellard/bellard.pdf
- **Local file:** `2005_bellard_qemu_fast_portable_dbt.pdf`. READ: PDF pp.1-2.
- **Problem and key idea:** A portable dynamic translator built from micro-operations compiled offline with GCC. A "dyngen" tool turns micro-operation object code into a host code generator at build time, and the runtime concatenates pieces with constant patching (PDF p.2).
- **Limitations, as listed by the author:** The paper lists the classic DBT problems it faces, including "Management of the translated code cache", "Condition code optimizations", "Direct block chaining", and "Self-modifying code support" (PDF p.1). Quantitative results are not in pp.1-2.
- **Relevance:** This is the design baseline the other papers compare against. Its per-target code generator is the reason QEMU is portable, and the reason its generated code is poor (as the HQEMU and Instrew lines argue).

---

## Works that are cited by the slice and not downloaded

- **Lasagne** (Rocha, Sprokholt, Fink, Gouicem, Spink, Chakraborty, Bhatotia; PLDI 2022; DOI 10.1145/3519939.3523719). Not downloaded. ACM returns HTTP 403. The TU Delft file link returned a 403 page. SNIPPET only: "static translator built on LLVM", "fences reduced by up to about 65%, average 45.5%". Those numbers come from a search snippet and are not verified.
- **HQEMU** (Hong, Hsu, Yew et al.; CGO 2012, DOI 10.1145/2259016.2259030; and IEEE TPDS 2014). Not downloaded. The NTHU host returned 403 and the TPDS mirror returned HTML. SNIPPET only: 2.4x over QEMU on SPEC INT 2006 for ARM to x86-64 (CGO 2012), 25x on PARSEC with 32 threads.
- **Remill, McSema** (lifting-bits; McSema's 2020 PLDI-cited paper per one note). No PDF found in search. SNIPPET only.
- **rev.ng, LLBT (2014), Instrew (VEE 2020)**, Microsoft Prism, Huawei ExaGear, FEX-Emu, QEMU TCG (beyond Bellard 2005), and Rosetta 2 Apple documentation: no PDF obtained. Prism and ExaGear are only mentioned by LLMSbt (PDF p.1-2, p.10) and Elevator (PDF p.4) as "deployed" systems, with no internals.
- **Arancini full paper** (see work 3). Not obtained; the author-hosted URL I tried did not resolve to a PDF.
- **Box64 DynaRec EuroSys 2026 paper** ("Practical and Efficient x86-64 Emulation on RISC-V", Xiongchuan Tan, Yang Liu, Sebastien Chevalier, Yangyu Chen, Xiaoyi Liu, Haohuan Fu; EuroSys 2026, pp. 192-207; https://researchr.org/publication/TanLCCLF26). Not downloaded because I did not confirm an open-access PDF URL. The researchr listing has no abstract. Box64's wiki points to it for the techniques it uses (WEB-READ of the Box64 page).
- **Fu, Hong, Wu, Liu, Hsu (2018), "Improving SIMD Parallelism via Dynamic Binary Translation"** (SNIPPET only; not obtained).
- **Reddi, Connors, Cohn, Smith, "Persistent Code Caching"** (Pin-based; SNIPPET only; not obtained).
- **Attesor and Project Champollion** (Rosetta 2 reverse engineering). Not PDFs; see web items below.

## Web sources read (non-PDF)

- **Project Champollion, Part 2** (FFRI, Koh M. Nakagawa): https://ffri.github.io/ProjectChampollion/part2. WEB-READ. Covers the AOT Mach-O load command `LC_AOT_METADATA` (0xcacaca01), the `aot_shared_cache` format, and `oahd` path-hash cache lookup. Its own limitation statements: "It is currently an undocumented load command."; "The branch data and the instruction map structures are unknown." It says nothing about TSO and only says the flag liveout annotations are "currently unknown". The author calls the project a work in progress. Part 1 was not read.
- **Attesor** (GitHub, inokinoki): https://github.com/inokinoki/attesor. WEB-READ, summarizer output. The page states the code was written by an AI coding tool ("All code in this repository is written by Claude Code with Qwen 3.5." per the summarizer), so it is a non-authoritative reverse-engineering effort. It describes the JIT and AOT cache under `~/.oah` and says TSO "Requires memory barriers for correctness". It gives no detail on flags, barrier placement, or indirect branches.
- **Michael Tsai blog on Nakagawa's analysis** (https://mjtsai.com/blog/?p=31789). WEB-READ. Restates the Champollion facts: runtime JIT is needed for x86 code generated at runtime (for example, a JavaScript engine's JIT output). No new analysis.
- **Box64** (https://github.com/ptitSeb/box64). WEB-READ, summarizer output. Claims a DynaRec "5-10x faster than the interpreter alone"; DynaCache stores generated code in `~/.cache/box64`; "Many Unity games require OpenGL 3+, which may be challenging on ARM/RISC-V SBCs". No SSE/AVX coverage list and no self-modifying-code description on the page.
- **FEX-Emu** (https://github.com/FEX-Emu/FEX). WEB-READ, summarizer output. Describes an "experimental code cache" for reducing in-game stutter; the page says memory-model emulation is costly and can be skipped per app. It gives no JIT, TSO, or SIMD detail and has no limitations section.
- **Android Windows-layer stacks** (Winlator, GameHub, GameNative, Mobox): I searched and found no peer-reviewed or arXiv measurement. SNIPPET only: blog comparisons (droix.net, tech-insider.org) describe a common stack of Box64 or FEX, Wine, and DXVK/VKD3D. The blog claims about battery and heat are not measured in any source I could open, and I give them no weight.

---

## (a) Open problems that multiple papers name and none solves

1. **Code discovery under ambiguity with compact output.** Elevator (PDF p.3) and LLMSbt (PDF p.2, "Disassembly") both say static disassembly and symbolization are unsolved for arbitrary binaries. Elevator resolves ambiguity by expanding code 53x. LLMSbt avoids it by working per snippet but requires a correct disassembly first. BinRec (EuroSys 2020) avoids it by tracing, which covers only observed paths. No one shows a small, complete, static output.
2. **Code produced at runtime.** Elevator (PDF p.12) excludes dlopen, self-modification and JIT. LLMSbt (PDF p.10) excludes self-modifying and obfuscated code. Wang et al. (ATC 2016) reuse runtime-generated code across runs but do not study a static path. Games embed Lua, JavaScript, .NET and Mono runtimes that generate code, so this is central for us, and the static papers do not address it.
3. **x86 TSO on weak Arm, correctly and cheaply.** Risotto (PDF p.11) measures QEMU's fence overhead at 48% on average. Arancini (SNIPPET) and Lasagne (SNIPPET) both propose fence optimization with proofs. Khayet and Morrison (PDF p.2) show that Apple's TSO mode can be close to Arm mode, but only on Apple hardware. No paper I read evaluates fence-optimized translation on commodity Android Arm cores.
4. **Concurrency in translated code.** LLMSbt (PDF p.12) explicitly defers "concurrent programs"; Risotto (PDF p.13) leaves dependency tracking out of its mappings. Games are multithreaded. No paper I read gives a sound and fast multithreaded translation for a large application.
5. **SIMD and floating point.** Elevator excludes AVX2 and SSE/x87 for SPECfp (PDF p.8, p.12). LLMSbt excludes x87 (PDF p.10) and says floating point is future work (PDF p.13). Game engines are SSE/AVX-heavy. I found no paper with an end-to-end AVX-to-NEON result on real code.
6. **Correctness at scale.** LLMSbt uses snippet-level symbolic equivalence (PDF p.10). Guaranteed Guess uses unit tests and reports 45-50% accuracy at -O2 (PDF p.6). Song et al. relax equivalence and rely on constraints to keep rules sound (PDF p.1-2). No paper gives a whole-program correctness guarantee for a large application.
7. **Host libraries and ABI boundaries.** Risotto calls native libraries and notes possible memory-model mismatch (PDF p.10). Elevator does ABI translation at the boundary and handles varargs specially (PDF p.10-11). LLMSbt lists non-standard ABIs as a threat to validity (PDF p.10). Each system solves a piece, and none unifies them.

## (b) Things nobody has measured or built (as far as I can tell from what I read)

1. A phone or tablet measurement of a translated, large, closed-source AAA game, with a breakdown of translator CPU time (decoder, code generation, dispatch, helper calls, fences, syscall and library boundary crossings). The only per-component breakdowns I read are for SPEC (Elevator Table 1-2, PDF p.14-15; Risotto PDF p.11) or for server boards.
2. A measured, open study of the Android Windows-layer stacks (Winlator, GameHub, Mobox, GameNative), with CPU time, thermal behavior and frame times. I found only blog comparisons (SNIPPET).
3. Static (ahead-of-time) translation of a game's runtime-generated code (Lua, JavaScript, .NET, Mono JIT output). The static papers exclude it, and the runtime papers do not study AOT for it.
4. Measured size and storage cost of a persistent translation cache for a game-sized binary on a phone. Wang et al. measured cache reuse on SPEC and JavaScript workloads (PDF p.1). Box64 writes its DynaCache to disk, but I found no paper that measures its size or reuse on phone storage.
5. A translation TSO cost measured on Qualcomm or MediaTek Arm cores. Khayet and Morrison measure Apple silicon only (PDF p.1-2).
6. Energy and thermal measurements of a translator under sustained load. Guaranteed Guess measures CPU energy on a laptop for a small program set (PDF p.7). I found no sustained-load or throttled measurement.
7. AOT translation evaluated for iOS, where runtime JIT is restricted. I did not search this specifically, so I cannot claim it has not been done. My search results contained no such paper.

## (c) Assumptions the field makes that look questionable for large games on mobile hardware

Each item below is my analysis. Items marked (general knowledge) are not from the papers and should be checked before use.

1. **Short, single-threaded, server-class benchmarks as the proxy.** SPEC CPU2006 integer (Elevator, LLMSbt), PARSEC (Risotto), and SPEC on a 3.0 GHz 64-core Neoverse-N1 server (Elevator) are short, single-socket or single-thread runs. A game runs 30 to 60 minutes with a multithreaded frame loop. Startup amortization, which Wang et al. address (PDF p.1), matters less for a long session and more for the first minutes of a level.
2. **Thermal limits are not modeled.** Every timing result I read is wall-clock on a plugged-in server, laptop, or dev board (Elevator p.13; LLMSbt p.10; Risotto p.10; Guaranteed Guess p.7). Phones throttle under sustained load. A translator that is 1.5x slower but uses less CPU energy can win on a phone. No paper measures this trade-off.
3. **Memory: 8-16 GB shared, and code size.** Elevator expands .text by 53x (PDF p.17). A game with a 1 GB code section would become about 53 GB under the paper's geometric mean. That is my arithmetic from the paper's number, not a measurement of any game. Even a 2x-to-5x expansion matters on storage and in RAM for code pages. The translators' cache and code memory are not evaluated against a 8-16 GB shared-memory budget. The Risotto and Guaranteed Guess memory numbers are for small programs (1 MB range, PDF p.7).
4. **big.LITTLE cores.** The papers I read run on server or Apple cores: Neoverse-N1 (Elevator), ThunderX2 (Risotto), Apple M-series (Khayet). LLMSbt ran on a RK3588 board, which (general knowledge, not from the paper) is a heterogeneous SoC; the paper does not analyze core placement. Translation cost on "little" cores, and whether translation should be pinned to big cores, is not analyzed. Note that the rk3588 result for LLMSbt uses the board's full configuration without saying which cores ran the program (PDF p.10).
5. **No runtime JIT on iOS.** Several designs assume writable-executable memory at runtime: Box64's DynaRec and DynaCache, FEX's code cache, Wang et al.'s persistent cache, and Instrew's runtime LLVM compilation. On iOS (general knowledge: JIT is restricted, with entitlement-gated exceptions), only AOT output or an interpreter path can run, so the translator designs that win on Linux do not carry over. Elevator and LLMSbt are AOT and fit iOS better in principle, but both exclude runtime-generated code.
6. **JIT allowed on Android.** The same runtime-JIT designs are feasible on Android, but Android's W^X and SELinux restrictions on app-generated executable memory are a moving target (general knowledge; check current Android behavior before relying on it). Caching translations on app-private storage must respect that policy too.
7. **Strong-memory emulation cost is taken as given.** Risotto (48% average fence overhead) and Khayet (1.9% harmonic mean with TSO on Apple) imply very different costs depending on hardware. Phone Arm cores are not Apple cores. The assumption that x86 TSO costs roughly what Risotto measured on ThunderX2 is untested for phones.
8. **Games are assumed to be translatable like SPEC.** Games use anti-cheat and integrity checks, which may detect a rewritten code section; and they embed generated code, dynamic loading and multithreading that none of the static papers handle (Elevator p.12; LLMSbt p.10). These are hypotheses from the papers' stated limits. I did not find a paper that tests them on a game.
9. **Correctness by tests.** Guaranteed Guess's "guarantee" is test-based, and its -O2 accuracy is 45-50%. Game code is optimized, so the test-based approach would need a much stronger oracle than the unit tests in the paper.

---

## Files and verification

- Folder: `/Users/lagmator22/sigil/research/papers/01_cpu_translation/`
- Verified PDFs (13 papers + 1 slide deck):
  - `2005_bellard_qemu_fast_portable_dbt.pdf`
  - `2016_wang_general_persistent_code_cache_dbt.pdf`
  - `2019_song_enhanced_learning_dbt_atc.pdf`
  - `2020_altinay_binrec.pdf`
  - `2020_jiang_more_with_less_learned_rules.pdf`
  - `2021_engelke_efficient_llvm_dbt_instrew.pdf`
  - `2023_gouicem_risotto_dbt.pdf` (ASPLOS '23 submission draft, not camera-ready)
  - `2024_heakl_crt_cisc_to_risc_transpilation.pdf`
  - `2024_jiang_system_level_dbt_learned_rules.pdf`
  - `2025_heakl_guaranteed_guess.pdf`
  - `2026_chen_elevator_fully_static_sbt.pdf`
  - `2026_khayet_arm_weak_memory_apple_silicon.pdf`
  - `2026_liu_llm_no_more_translation_static_bt.pdf`
  - `2026_reimers_arancini_asplos26_slides.pdf` (slide deck, not the paper)
- Deleted during the run: an HTML response saved as a PDF (HQEMU TPDS), a duplicate BinRec file, an arXiv paper outside this slice (2502.20547, JIT inline caches), and an HTML response saved as the Lasagne PDF.
- Not handled as directed: I accidentally wrote two scratch downloads to `/tmp`. Both were removed.
