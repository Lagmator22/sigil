# 04 - ML and LLMs for compatibility, porting and systems heuristics

Date of notes: 2026-11-15. PDFs: `/Users/lagmator22/sigil/research/papers/04_ml_for_compat/`

Conventions:
- "p." = PDF page index as shown by the Read tool, not the printed page number.
- Quotes are verbatim from the PDF unless marked SNIPPET (text from a search-result summary, not the document).
- "Read" lists the pages I actually opened. Pages not listed were not read.
- Every PDF was checked with `file` and `head -c5` (magic `%PDF-`). All 14 are valid PDFs.

---

## 1. Papers

### 1.1 Guess & Sketch: Language Model Guided Transpilation (2023/ICLR 2024)
- Citation: Celine Lee, Abdulrahman Mahmoud, Michal Kurek, Simone Campanoni, David Brooks, Stephen Chong, Gu-Yeon Wei, Alexander M. Rush. "Guess & Sketch: Language Model Guided Transpilation." arXiv:2309.14396 (v2 dated 15 Mar 2024). Venue ICLR 2024 per the search snippet (SNIPPET).
- URL: https://arxiv.org/abs/2309.14396 (PDF: https://arxiv.org/pdf/2309.14396)
- Local file: `2023_lee_guess-sketch.pdf`
- Read: pp. 1, 2, 8, 9, 10 (full intro, limitations, conclusion, table of failure modes). pp. 3-7 not read.
- Problem and idea: assembly-to-assembly transpilation (ARMv8 <-> RISC-V). An encoder-decoder LM ("Guess") produces candidate outputs and aligns input/output subsequences; a symbolic solver ("Sketch") uses the input subsequence as a specification to repair the output. The paper says: "Guess & Sketch extracts alignment and confidence information from features of the LM then passes it to a symbolic solver to resolve semantic equivalence."
- Evaluation: three test sets (Project Euler plus others, per the paper's table). Table 2 (p. 8) on Project Euler gives counts of correct outputs: few-shot 5, StarCoder 10, CodeLlama 6, engineered transpiler 11, encoder-decoder 61, Guess & Sketch 70. The denominator is not visible in the pages I read. Abstract claims: "transpiles 57.6% more examples than GPT-4 and 39.6% more examples than an engineered transpiler" (claim; those percentages are not reproduced from a table I read).
- Correctness: execution on a finite set of inputs, plus a symbolic solver that resolves subsequences. The paper states: "We have no formal proof of equivalence, only checking on a small finite set of inputs." (p. 9, Limitations.)
- Limitations (quoted, p. 9): "The SKETCH method is dependent on alignment with the source sequence. If GUESS fails to provide an accurate alignment than the sketch may be unable to correct the output issue." Also "Memory management issues are hard for the sketch solver." And "GUESS & SKETCH is limited in length by the context length of generative language models."
- Note: Table 2 (p. 8) shows that even the full system still has 2 ISA-compile errors and 3 semantic-math errors on the Euler set, and the authors say "the transpilation still fails" when a bottleneck is not resolved (p. 8).

### 1.2 From CISC to RISC: Language-Model Guided Assembly Transpilation (CRT) (2024)
- Citation: Ahmed Heakl, Chaimaa Abi, Rania Hossam, Abdulrahman Mahmoud (MBZUAI). arXiv:2411.16341, submitted 25 Nov 2024, cs.PL. Venue not verified.
- URL: https://arxiv.org/abs/2411.16341 (PDF: https://arxiv.org/pdf/2411.16341)
- Local file: `2024_heakl_crt-cisc-to-risc.pdf`
- Read: pp. 1, 2, 4, 5, 7, 8, 9 (intro, eval setup, HumanEval benchmark, error analysis, Table 3-4, case study, limitations). pp. 3 and 6 were not read.
- Problem and idea: x86 to ARM (and RISC-V) assembly translation by a fine-tuned small LLM (DeepSeek-Coder 1.3B, Yi-Coder 2B, BART-Large 300M). Training pairs come from compiling AnghaBench C programs for x86 and ARMv5. Tokenizer extension adds common opcodes and registers.
- Evaluation setup: the eval benchmark is "the C-translated version" of HumanEval (164 problems, per the LLM4Decompile set) (p. 5). Line coverage with gcov: 98.81%. Training and eval are at -O0 (p. 5).
- Headline numbers: Table 4 (p. 9): CRT ARMv5 test accuracy 79.25% (exact match 50.32%); ARMv8 test accuracy 75.0%. Table 3 (p. 8): x86 to RISC-V (RV64) DeepSeekCoder-1.3B with extended tokenizer 88.68%, GPT-4o 7.55%, DeepSeekCoder2-16B 6.29%.
- Case study (p. 7-8): Apple M2 Pro, transpiled code compared to native ARM64 and to Rosetta 2, -O0 only. Abstract: "1.73x speedup compared to Apple's Rosetta 2 ... 2.41x memory efficiency and 1.47x better energy consumption." (These exact numbers also appear in Guaranteed Guess; see Section 4.)
- Correctness: unit tests executed under QEMU, plus edit distance (Levenshtein) to ground truth. The paper itself says edit distance is "limited" because equivalent code can differ syntactically (p. 5).
- Limitations (quoted, p. 8): "Despite these successes, CRT is not without limitations. We observed that certain errors persist, which can be..." (sentence continues on p. 8). Error analysis (pp. 7-9): addressing errors 62.03%, register allocation 14.11%, other 23.86%. The paper also notes "Notably, despite being at least seven times smaller than those used in similar studies..., was effective in this task" (p. 7; claim).
- Discrepancy to flag: the abstract says CRT was evaluated "on diverse real-world applications", but the main evaluation (Sec. 4.3, p. 5) is HumanEval-derived single-function programs.

### 1.3 Guaranteed Guess: A Language Modeling Approach for CISC-to-RISC Transpilation with Testing Guarantees (2025)
- Citation: Ahmed Heakl, Sarim Hashmi, Chaimaa Abi, Celine Lee, Abdulrahman Mahmoud (MBZUAI, Cornell). arXiv:2506.14606, submitted 17 Jun 2025, cs.CL. Venue: arXiv only (none stated in the pages read).
- URL: https://arxiv.org/abs/2506.14606 (PDF: https://arxiv.org/pdf/2506.14606). Project page: https://ahmedheakl.github.io/Guaranteed-Guess/
- Local file: `2025_heakl_guaranteed-guess.pdf`
- Read: pp. 1, 2, 3, 4, 6, 7, 8. p. 5 not read.
- Problem and idea: x86 to ARM / RISC-V transpiler (GG) built from a custom-trained LLM (the GG-1.5B model; the ablation in Table 5, p. 8, starts from a Qwen2.5-Coder base). Training data: 1.31M x86/ARM pairs from AnghaBench and The Stack v2, compiled at -O0 and -O2. Adds RoPE extrapolation (32.7k context) and an extended tokenizer. Output is checked with unit tests ("test-driven validation framework").
- Evaluation setup: HumanEval-C (accuracy on unit tests) and BringupBench (Makefile-based, 200+ unit-tested binaries). Baselines (p. 6): StarCoder2, DeepSeek, Qwen2.5 all at 0%; GPT-4o 1.5-8%.
- Headline numbers: ARMv8 test accuracy 99.39% at -O0 (Table 5, p. 8); ARMv5 93.71% at -O0 (p. 6). With -O2: 45.12% (ARMv8) and 50.30% (ARMv5) (p. 6). BringupBench exact match 49.23% at -O0 (p. 7); 17% of failures from context truncation (p. 7). RISC-V64: 89.63% (p. 6).
- Real-world case study (pp. 7-8): Apple M2 Pro, 100 runs, geometric mean. Table/Fig. 3: execution time Rosetta 13.94 ms, GG 8.03 ms, native 7.39 ms; CPU energy 7.50 vs 5.09 vs 5.07; RAM 2.49 MB vs 1.03 MB vs 1.03 MB. Text: "1.73x faster than Rosetta, 1.47x better energy efficiency and 2.41x better memory usage" (p. 7-8).
- Correctness: unit tests and "a diff-based check" against expected output (p. 6); the paper uses the phrase "testing guarantees". Its own wording: the method "embeds the predictions within rigorous software testing infrastructure to provide test-driven guarantees of correctness" (p. 2).
- Limitations (quoted, p. 6): "For -O2 optimized code, accuracy drops to 45.12% (ARMv8) and 50.30% (ARMv5)...". The paper says the model "struggles with control/data flow reordering and register coalescing introduced by -O2 passes" and that "Hybrid human-AI approaches may improve correctness guarantees." (p. 6). Also "17% of failures stem from context truncation" (p. 7).
- Weakness noted from the pages read: the test-accuracy metric is "exact match on unit tests", and the paper reports 49% on its hardest set. The "guarantee" is test-based only.

### 1.4 Forklift: An Extensible Neural Lifter (2024)
- Citation: Jordi Armengol-Estapé, Rodrigo C. O. Rocha, Jackson Woodruff, Pasquale Minervini, Michael F. P. O'Boyle (University of Edinburgh). arXiv:2404.16041, 1 Apr 2024, cs.PL. Labeled "Preprint" in the PDF.
- URL: https://arxiv.org/abs/2404.16041 (PDF: https://arxiv.org/pdf/2404.16041)
- Local file: `2024_armengol-estape_forklift.pdf`
- Read: pp. 1, 2, 3, 4, 7, 8. pp. 5 and 6 not read.
- Problem and idea: lift x86/ARM/RISC-V assembly to LLVM IR with a token-level encoder-decoder transformer (BART-style, trained from scratch). The IR decoder is frozen and each new ISA gets its own fine-tuned encoder. The target IR is LLVM IR Oz (p. 4), which is then recompiled to any LLVM backend.
- Evaluation setup: ExeBench (real functions) and Synth (synthetic). Baselines: Lasagne (hand-written lifter, Rocha et al. 2022) and GPT-4 (prompted). Input cap: functions up to 2048 tokens (p. 8).
- Headline numbers (from intro, p. 2, and tables): "On optimized x86 code, Forklift is 2.5x more accurate than Lasagne and 4.4x more accurate than GPT-4." Table 3 (p. 7): x86 O3 to LLVM IR Oz ExeBench 75.57%, Synth 51.46%. Table 6 (p. 8, GCC-compiled x86 O3): ExeBench Forklift 64.97% vs Lasagne 22.64%; Synth 53.85% vs 35.24%. Table 7 (p. 8): GPT-4 on Synth x86 lifting achieves 0.95% in all three prompts.
- Correctness: "input/output-based accuracy harness" (intro, p. 2): the lifted IR is recompiled and run on test inputs. Nothing formal.
- Limitations (quoted, p. 8): "Thirdly, Forklift does not formally guarantee the semantic equivalence of its translations." Also: "we tackle functions with a maximum length of 2048 tokens as opposed to full programs with unbounded lengths," "Forklift is fed with textual assembly, for which we assume the presence of a correct disassembler," and "this work was performed under a limited compute budget, and we were not able to pretrain an LLVM IR LLM to work as the decoder."
- Note: the IR-Oz choice is motivated by empirical findings (p. 4, and Table 3 p. 7).

### 1.5 LLM4Decompile: Decompiling Binary Code with Large Language Models (2024)
- Citation: Hanzhuo Tan, Qi Luo, Jing Li, Yuqun Zhang (SUSTech, PolyU). arXiv:2403.05286 (v3). Venue EMNLP 2024 per the search snippet (SNIPPET); not verified from the PDF.
- URL: https://arxiv.org/abs/2403.05286 (PDF: https://arxiv.org/pdf/2403.05286). Code: https://github.com/albertan017/LLM4Decompile
- Local file: `2024_tan_llm4decompile.pdf`
- Read: pp. 1, 2, 3, 4, 7, 8. pp. 5 and 6 not read. No dedicated limitations section was in the pages read.
- Problem and idea: fine-tune LLMs (1.3B to 33B) to decompile x86 binary (via objdump assembly) directly ("End2end-Decompile"), and fine-tune a second family to refine Ghidra pseudocode ("Refined-Decompile", LLM4Decompile-Ref). Training data: ExeBench-derived compilable and executable C functions, 15B tokens total (p. 2).
- Evaluation: HumanEval-Decompile and ExeBench. Metric: re-executability (pass shipped assertions) and edit similarity. Readability is judged by GPT-4o (p. 8).
- Headline numbers: abstract/p. 2: End-6.7B "successful decompilation rate of 45.4% on HumanEval and 18.0% on ExeBench," claimed as "over 100%" better than GPT-4o and Ghidra. Table 3 (p. 7): Ghidra base average re-executability 20.12%; +GPT-4o 35.22%; LLM4Decompile-Ref-6.7B 42.07%; Ref-22B 64.18% (best, average over O0-O3).
- Correctness: re-executability against shipped assertions only. No formal or fuzzing-based check (based on the pages read).
- Limitations: the pages read do not contain an explicit limitations section. Per the search snippet, the paper says the work is limited to C on x86 and that 33B models were only partly tuned (SNIPPET; not verified in pp. 5-6).
- Weakness noted: the readability score is an LLM judgment (GPT-4o), and the 33B and 22B results use less training data (p. 7).

### 1.6 When LLM Decompilers Recompile More and Preserve Less (Decompile-Diverge) (2026)
- Citation: Chang Liu, Edward Raff, Kristopher Micinski (Syracuse University; CrowdStrike for Raff). arXiv:2609.05370, submitted 4 Sep 2026, cs.CR.
- URL: https://arxiv.org/abs/2609.05370 (PDF: https://arxiv.org/pdf/2609.05370)
- Local file: `2026_liu_decompile-diverge.pdf`
- Read: pp. 1, 2, 3, 8. pp. 4-7 not read (benchmark design and results sections). The numbers below come from the abstract (p. 1) and figure 1 (p. 3).
- Problem and idea: "candidates that pass every shipped test still diverge from the original" (abstract). Decompile-Diverge synthesizes a driver per function, grows a fuzzing corpus with AFL++ from the reference (p. 3 / Sec. 4.1), and reruns the decompiled code on the same inputs, comparing bounded post-state digests and crashes (AddressSanitizer for crashes).
- Evaluation setup: 300 GitHub library functions (general track) and 287 CVE-based functions (vulnerability track), eight systems in nine configurations (abstract).
- Headline numbers (abstract): "4.9% overall, and as many as 13% for a single system" diverge on the input corpus while passing shipped tests. "the strongest LLM refinement raised Ghidra's build rate from 75% to 90%, but its behavioral match rate fell from 74% to 62%." "up to a tenth of disclosed-vulnerability outputs lose the crash."
- Figure 1 (p. 3): on the ExeBench `decode6` function, SK2Decompile gets 70/100 on the stress corpus and LLM4Decompile 66/100, though both pass the 10 shipped tests.
- Correctness: this paper is itself the correctness oracle. Bounded fuzzing (AFL++), no SMT. The conclusion calls it "a behavioral comparison oracle from fuzzer-generated inputs" (p. 8).
- Limitations: no separate limitations section in the pages read. The paper states the motivation that existing evaluations "often restrict LLMs to projects with pre-existing fuzzing suites... and report only fuzzing coverage" (p. 2). The oracle is bounded, so a match is evidence, not proof.

### 1.7 Lifting Optimized Binaries to Canonical Compiler IR via Structure-Aware Retrieval and Iterative Verification (BRIDGE) (ACL 2026)
- Citation: Xiaoao Zhu et al. ACL 2026 long paper, pp. 11498-11516 (SNIPPET for page range). Author list: first author Xiaoao Zhu; co-authors Zhanyong Tang, Zhiqiang Li (per the ACL Anthology author pages; SNIPPET).
- URL: https://aclanthology.org/2026.acl-long.527/ (PDF: https://aclanthology.org/2026.acl-long.527.pdf)
- Local file: `2026_zhu_bridge-lifting.pdf`
- Read: pp. 2, 4, 6, 7, 8. pp. 1, 3, 5, 9 not read (p. 9 read attempt failed).
- Problem and idea: lift optimized (-O1 to -O3) x86-64 and ARM64 binaries to "canonical" pre-optimization LLVM IR. Control-flow-aware RAG (pseudo-probe-aligned IR/assembly pairs, FAISS retrieval with a Nova-1.3B assembly encoder, k=3) feeds an LLM, which then does up to five rounds of refinement using static analysis and runtime test feedback (p. 2, p. 4).
- Definition of "canonical" (quoted, p. 2): "in this paper, canonical is an operational target: we define it as the unoptimized LLVM IR emitted by a fixed clang -O0 toolchain configuration."
- Evaluation setup: HumanEval-Decompile and MBPP, x86-64 and ARM64, four opt levels. Baselines: RetDec and MCTOLL (rule-based), plus ChatGPT-4o, DeepSeek-V3, Claude Sonnet 4.5, Qwen-plus, Gemini-2 (prompted).
- Headline numbers (Table 1, p. 6): x86-64 HumanEval-Decompile average re-executability: BRIDGE 65.2%, RetDec 45.3%, MCTOLL 62.1%; average re-compilability: BRIDGE 88.2%, RetDec 92.5%. MBPP average re-compilability: BRIDGE 87.8%, RetDec 95.4%.
- Ablations (Table 3, p. 7; Tables 5-6, p. 8): with error feedback, average re-executability 65.2% vs 34.3% without (Table 3). Iteration count k=5 chosen; k=10 "prove detrimental to structural stability" (p. 8). Test source (Table 5, p. 8): LLM-generated tests compile at 98.7% but "only 51.4% of the compiled tests pass execution." Re-executability with LLM tests 60.8%, with human tests 65.2%, with no tests (structural feedback only) 53.5%.
- Correctness: re-executability (run the lifted IR against tests) and CFG similarity. No formal check.
- Limitations: no separate limitations section in the pages read. Key concerns from the numbers: RetDec has higher re-compilability than BRIDGE on x86-64 (table above), and the paper's text says BRIDGE "outperforms all baselines" (p. 2), which holds for re-executability, not re-compilability.

### 1.8 MLGO: a Machine Learning Guided Compiler Optimizations Framework (2021)
- Citation: Mircea Trofin, Yundi Qian, Eugene Brevdo, Zinan Lin, Krzysztof Choromanski, David Li (Google). arXiv:2101.04808, 13 Jan 2021. Venue not verified.
- URL: https://arxiv.org/abs/2101.04808 (PDF: https://arxiv.org/pdf/2101.04808)
- Local file: `2021_trofin_mlgo.pdf`
- Note: the search that suggested this paper was titled "Learning to optimize inlining heuristics". The arXiv record is "MLGO: a Machine Learning Guided Compiler Optimizations Framework". The paper's pilot is inlining-for-size in LLVM.
- Read: pp. 7, 9, 11. pp. 1-6, 8, 10 not read.
- Problem and idea: replace LLVM's hand-written inlining heuristic with a learned policy trained by policy gradient (PG) or evolution strategies (ES). The learned decision only chooses inline or not; the compiler's correctness is untouched. The paper's motivation (SNIPPET-level, not verified in pages read): hand-written heuristics limit the number of features engineers can maintain.
- Evaluation setup: internal search application (28,000 IR modules), then SPEC CPU 2006 (Fig. 5, p. 11) and other internal apps (Fig. 6, p. 11). Baseline: LLVM heuristic at -Oz.
- Headline numbers (Table 2, p. 9): size reduction PG 4.95%, ES 3.74%, ES(L) 5.94%. Training time about 12 h (PG), 60 h (ES), 150 h (ES(L)). The text says "over 20X computational resources are needed to train an ES policy of similar quality" (p. 7).
- Deployment cost (p. 9): fixed model cost; "0.65% increase in memory utilization at run-time"; inlining time up 10% for large IR modules, "10-15% of total compile time" for inlining.
- Correctness: not checked; the compiler's transformation is unchanged. This is by construction of the design, not a measured result.
- Limitations and future work (quoted, p. 11): "we are currently applying the same principles to addressing inlining for speed and register allocation policies." The paper says the speed-objective reward needs profiling: "Both approaches require profiling information..." (p. 11). Measured outcome is size only (no runtime); this is the paper's own design choice.

### 1.9 AlphaEvolve: A coding agent for scientific and algorithmic discovery (2025)
- Citation: Alexander Novikov et al. (Google DeepMind), arXiv:2506.13131, 16 Jun 2025, cs.AI.
- URL: https://arxiv.org/abs/2506.13131 (PDF: https://arxiv.org/pdf/2506.13131)
- Local file: `2025_novikov_alphaevolve.pdf`
- Read: pp. 2, 9, 10, 11, 12, 13, 14, 15, 16. pp. 1, 3-8 not read.
- Problem and idea: LLM-driven evolutionary search over whole code files, with automated evaluators scoring candidates (p. 2; Table 1 compares it with FunSearch). Used for math (matrix multiplication tensor ranks, Table 2 p. 9), a data-center scheduling heuristic, a Gemini tiling heuristic, and a TPU Verilog rewrite.
- Results (demonstrated by the paper, reported by Google):
  - Math: "AlphaEvolve is the first method to find a rank-48 algorithm to multiply two 4×4 complex-valued matrices" (p. 10). "In 75% of the cases AlphaEvolve rediscovered the best known constructions, and in 20% of the cases it discovered a new object" (p. 10, over 50 problems).
  - Scheduling (p. 14): the heuristic "continuously recovers on average 0.7% of Google's fleet-wide compute resources" (post-deployment claim).
  - Gemini kernel tiling (p. 16): "an average 23% kernel speedup across all kernels ... and a corresponding 1% reduction in Gemini's overall training time."
- Correctness: for kernels, "The kernel's correctness is maintained by construction because AlphaEvolve is optimizing the tiling strategy for this kernel rather than altering its underlying mathematical operation" (p. 15). For RTL, the change was checked by TPU designers (p. 16). Math results are checked numerically by rounding to integers or half-integers (p. 9).
- Limitations (quoted, p. 2): "While the use of an automated evaluation metric offers AlphaEvolve a key advantage, it is also a limitation—in particular, it puts tasks that require manual experimentation out of our scope."
- Weakness: scheduling and kernel numbers come from Google's internal simulator and fleet; no external reproduction, and no open baseline details in the pages read.

### 1.10 SACTOR: LLM-Driven Correct and Idiomatic C to Rust Translation with Static Analysis and FFI-Based Verification (2025)
- Citation: Tianyang Zhou, Ziyi Zhang, Haowen Lin, Somesh Jha, Mihai Christodorescu, Kirill Levchenko, Varun Chandrasekaran (UIUC, UW-Madison, Google). arXiv:2503.12511v3, 22 Dec 2025, cs.SE. Venue not verified.
- URL: https://arxiv.org/abs/2503.12511 (PDF: https://arxiv.org/pdf/2503.12511). Code: https://github.com/qsdrqs/sactor
- Local file: `2025_zhou_sactor-c-to-rust.pdf` (the arXiv PDF lists Tianyang Zhou as first author; the filename uses the wrong first author name, see below)
- Read: pp. 1, 2, 3, 5, 7, 8, 9. pp. 4 and 6 not read.
- Problem and idea: two-stage LLM C-to-Rust: (1) interface-preserving "unidiomatic" Rust that may use `unsafe`, then (2) "idiomatic" refinement. Static analysis (C2Rust, AST parser) supplies hints; each function is verified via FFI into the original C build with the project's end-to-end tests (p. 2-3, Fig. 1).
- Evaluation: TransCoder-IR and CodeNet (100 sampled programs each, p. 5-7), CRust-Bench (50 samples, p. 8), libogg (77 functions, p. 8).
- Headline numbers: "93% / 84% end-to-end correctness (DeepSeek-R1) ... on TransCoder-IR and CodeNet" (p. 2). CRust-Bench per-sample function-level success 85.15% (unidiomatic), 51.85% (idiomatic); 32/50 samples fully translated (p. 8). libogg function-level success 100% unidiomatic; idiomatic 53% (GPT-4o) and 78% (GPT-5) (Table 3, p. 9). Idiomatic output has 0% unsafe code (Table 1, p. 8).
- Correctness: end-to-end tests of the whole program, via FFI. The paper calls it "soft-equivalence".
- Limitations (quoted, p. 9): "Test coverage dependence. Our soft-equivalence checks rely on existing end-to-end tests; shallow or incomplete coverage can miss subtle semantic errors. Integrating fuzzing or test generation could raise coverage and catch corner cases." Also: "Unsupported C features. Complex macros, pervasive function pointers, global state, C variadics and inline assembly are only partially handled." Also "Cost and latency. Multi-stage prompting, compilation, and test loops incur non-trivial token and time costs, which matter for large-scale migrations."
- Note: this is the most explicit 2025-2026 paper I found that names the test-coverage limit and the lack of a formal guarantee.

### 1.11 PCodeTrans: Translate Decompiled Pseudocode to Compilable and Executable Equivalent (2026)
- Citation: Yuxin Cui, Zeyu Gao, Shuxian He, Siliang Qin, Chao Zhang (Tsinghua, Wuhan University, IIE CAS). arXiv:2603.14855, 16 Mar 2026, cs.SE.
- URL: https://arxiv.org/abs/2603.14855 (PDF: https://arxiv.org/pdf/2603.14855)
- Local file: `2026_cui_pcodetrans.pdf`
- Read: pp. 1, 2, 3, 4, 7, 8, 10. pp. 5, 6, 9 not read.
- Problem and idea: Hex-Rays pseudocode to compilable and behaviorally equivalent C, per function. Steps: reconstruct a minimal consistent compile context (types, globals, callee prototypes), compile the function, hot-swap it into the unmodified binary ("in-situ substitutable execution"), and use the binary's own test suite as the oracle. On failure, use AddressSanitizer and breakpoint-matched differential tracing (BP-Diff via GDB) to feed the LLM fine-grained divergence reports.
- Evaluation setup: GNU Coreutils 9.5 (108 binaries) and Binutils 2.45 (12 binaries), x86-64, GCC -O2 (p. 8). Baselines (Table 1, p. 10): Hex-Rays, Ghidra, DeGPT, SK2Decompile, DeCLLM, FidelityGPT. Models: GPT-5.1, DeepSeek-V3, Qwen3-Coder-480B (p. 8). Repair budget: at most 5 compile-repair and 3 runtime-repair iterations per function (p. 8).
- Headline numbers: abstract: "100% function-level compilability on unstripped binaries alongside 99.55% and 99.89% test-validated behavioral consistency" (Coreutils, Binutils). "resolves 76.56% and 79.74% of logic errors exposed by official test suites." Stripped: "over 96% behavioral consistency." Table 1 (p. 10) matches the Coreutils and Binutils function-level figures in the abstract (100% compilability; 99.55% and 99.89% behavioral). I did not transcribe the stripped-binary rows.
- Correctness: official regression test suites, plus ASan and BP-Diff. Behavioral consistency is the test pass rate of the substituted binary, so the test suite is both the repair signal and the grader.
- Limitations: no separate limitations section in the pages read. The paper says "Learning-based baselines ... " and that prior symbolic/SMT approaches "suffer from path explosion" (p. 2). The paper states: "verification of semantic correctness remains limited" (p. 2).
- Code availability: I did not find a code link in the pages read (a search aggregator says none; not verified).

### 1.12 DisasLLM: Disassembling Obfuscated Executables with LLM (2024)
- Citation: Huanyao Rong, Yue Duan, Hang Zhang, XiaoFeng Wang, Hongbo Chen, Shengchen Duan, Shen Wang (Indiana University Bloomington; Singapore Management University). arXiv:2407.08924, 12 Jul 2024, cs.CR.
- URL: https://arxiv.org/abs/2407.08924 (PDF: https://arxiv.org/pdf/2407.08924)
- Local file: `2024_rong_disasllm-obfuscated.pdf`. Note: the filename's first-author label is wrong; the actual first author is Huanyao Rong.
- Read: pp. 1-9 (intro, motivation, method, classifier training, evaluation text). Table II (results numbers) is on p. 10 and was not read.
- Problem and idea: linear + recursive disassembly, then an LLM validity classifier (Llama-3-8B fine-tuned with LLM2Vec masked-token training, plus a linear head) decides whether each instruction is valid. A BFS over the disassembly graph collects context; invalid regions are repaired by reverse and forward infilling, and a prefilter checks 16 instructions at a time (p. 4-6).
- Evaluation setup: OLLVM-obfuscated open-source programs (openssl, sqlite) with junk bytes and control-flow flattening (p. 9). Baselines: DeepDi, Angr, Ddisasm; XDA is excluded because "its fine-tuned disassembler model is not released" (p. 9).
- Headline numbers: from the text (p. 2): "DisasLLM achieved an approximate 40% improvement in detecting the first instruction after the junk byte region." (Table II values not read.)
- Correctness: ground truth from the clang assembler's instruction addresses (p. 9), so correctness is measured by precision/recall/F1 against that truth; no formal guarantee.
- Limitations (quoted, p. 4): "DisasLLM does not aim to address self-modifying code or packing." It is "focused solely on disassembling the executable rather than other downstream deobfuscation tasks."

### 1.13 XDA: Accurate, Robust Disassembly with Transfer Learning (2020, NDSS 2021)
- Citation: Kexin Pei, Jonas Guan, David Williams-King, Junfeng Yang, Suman Jana (Columbia, Toronto). arXiv:2010.00770v3, 19 Nov 2020; NDSS 2021 per the PDF header (verified from p. 1).
- URL: https://arxiv.org/abs/2010.00770 (PDF: https://arxiv.org/pdf/2010.00770)
- Local file: `2020_pei_xda-disassembly.pdf` (2020 paper; older than the 2023-2026 preference, kept as a baseline for disassembly.)
- Read: pp. 1, 9 (abstract/intro and results Table II, Fig. 5, Table III). pp. 2-8 and 10-18 not read.
- Problem and idea: transformer pretrained on unlabeled machine code with masked-byte LM, then fine-tuned for function boundaries and instruction boundaries. The paper says "XDA achieves 99.0% and 99.7% F1 score at recovering function boundaries and instructions."
- Evaluation: 3,121 binaries from SPEC CPU2017, SPEC CPU2006, and BAP, x86/x64, GCC/ICC/MSVC, four optimization levels (p. 1).
- Headline numbers (Table II, p. 9, averages): function-boundary F1 XDA 99.0, IDA 81.8, Ghidra 79.0, bi-RNN 78.1, Nucleus 60.8. Instruction F1 XDA 99.7, objdump 99.6, IDA 96.8, Ghidra 94.4, bi-RNN 86.4. objdump scores 100.0 on Linux x86 and x64 SPEC CPU2017 instruction F1.
- Correctness: F1 against ground truth from symbol/debug info (p. 9 notes the BAP corpus has no ground truth for assembly instructions, so N/A there).
- Limitations: not read (pp. 2-8 not read). Noted weakness from the pages read: on the GCC/Linux setting that XDA's own table reports, the linear sweep objdump matches XDA on instructions, so XDA's advantage is in function boundaries. The paper itself notes earlier ML results "are likely not as accurate as reported" (p. 1, citing Andriesse et al.).

### 1.14 IntrinTrans: LLM-based Intrinsic Code Translator for RISC-V Vector (2025)
- Citation: Liutong Han, Zhiyuan Tan, Hongbin Zhang, Pengcheng Wang, Chu Kang, Mingjie Xing, Yanjun Wu (ICT CAS, UCAS, ByteDance). arXiv:2510.10119v3, 14 Aug 2026, cs.SE.
- URL: https://arxiv.org/abs/2510.10119 (PDF: https://arxiv.org/pdf/2510.10119)
- Local file: `2025_han_intrintrans.pdf`. Note: the filename's first author label is wrong; the first author is Liutong Han.
- Read: pp. 1, 4 (abstract, intro, the agent design and Table I evaluated models). pp. 2, 3, 5, 6 not read.
- Problem and idea: multi-agent (Translator, Compilation Executor, Test Executor, Optimizer) FSM that translates Arm Neon intrinsics to RVV intrinsics, with compile-and-test feedback on real RISC-V devices at different VLEN, followed by a register-pressure optimization loop (p. 3-4). Register pressure is computed with a dataflow liveness analysis (Eq. 1-3, p. 4).
- Evaluation: VecIntrinBench (Neon inline functions); nine LLMs (Table I, p. 4), including Claude Sonnet 4.5, GPT-5 Codex, Gemini 2.5 Pro, DeepSeek-R1, Qwen3 Coder Plus.
- Headline numbers (abstract): "the pass rate ranges from 47% to 100%," with speedup "0.85x to 1.28x" relative to the native RVV implementation.
- Correctness: test suites run on real RISC-V devices, not formal verification. The abstract says the LLMs can "generate semantically correct RVV intrinsic functions with only a finite number of iterations."

---

## 2. Not downloaded (and why)

- SALTyRN (Neon to RVV, verified and optimized with Autocomp-style search). No arXiv preprint found in my searches. The only source is a RISE Project blog post dated 27 Jul 2026 by Chern, Hong, Shao, Cheung (SNIPPET). Its claims (35 XNNPACK microkernels, median 8.9x over handwritten RVV on 32 supported kernels, 5.6x geometric mean over an optimized baseline) are SNIPPET-level and unverified. Blog not fetched. Related arXiv paper found: IntrinTrans (1.14).
- Apple Game Porting Toolkit 4 agent skills (WWDC 2026, session 357; developer.apple.com/videos/play/wwdc2026/357). Search results only (SNIPPET). Claims: a plugin with "expert skills, workflow skills, and a porting assistant agent"; demo porting Microsoft MiniEngine from D3D12 to Metal 4. No independent evaluation found. Not a paper; I did not fetch the session page.
- Gemini Decision 1 and Jev (closed-set "decision models"). No paper found. Sources are vendor docs and a Simon Willison blog post (SNIPPET). Jev's own benchmark claim (JevBench public set 200/231 = 86.58%; one rerun 199/231) is a vendor/third-party figure (SNIPPET from featherless.ai), not reproduced.
- "No More Translation at Runtime: LLM-Empowered Static Binary Translation" (x86-64 to AArch64, listed as April 2026). Only a search link found (SNIPPET); arXiv ID not identified. Potentially relevant to Rosetta-style translation; should be fetched in a follow-up.
- TRACTOR (DARPA "Translating All C to Rust"). Program page only; no arXiv paper found.
- Wine/Proton LLM bug fixing and shader translation. No academic paper found. News items (mixed-news.com; SNIPPET) report Wine's policy on LLM-generated code, which says "The copyright and licensing status of LLM-generated code is not well-defined" (Wine developer FAQ, quoted in SNIPPET). Relevant as a constraint on deploying LLM fixes to Wine.
- Decompile-Bench (arXiv 2505.12668, NeurIPS 2025 D&B per SNIPPET). Not downloaded; the 2026 Decompile-Diverge paper covers similar ground.
- BRIDGE and PCodeTrans PDFs are downloaded (see above).

---

## 3. Open problems named by multiple papers (none solved)

1. **Equivalence beyond tests.** Guess & Sketch ("no formal proof of equivalence, only checking on a small finite set of inputs," p. 9), Forklift ("does not formally guarantee the semantic equivalence," p. 8), GG (test-based "guarantees," p. 2), SACTOR ("soft-equivalence checks rely on existing end-to-end tests," p. 9), PCodeTrans (BP-Diff over official tests, p. 8), IntrinTrans (device tests). Decompile-Diverge shows that passing tests is not enough (4.9% of candidates diverge; up to 13% for one system). No paper in this set gives a sound equivalence proof at function scale for compiled code.
2. **Optimized code.** GG drops to 45-50% at -O2 (p. 6). BRIDGE's problem is explicitly optimized binaries (p. 2; -O3 is its hardest case). Forklift has to pick an IR level because of optimization (p. 4). CRT is trained and evaluated only at -O0 (p. 5). Guess & Sketch's remaining failures are spread across logic, math, memory and reference errors (Table 2, p. 8).
3. **Context and program size.** Guess & Sketch: "limited in length by the context length" (p. 9). Forklift: 2048-token cap (p. 8). GG: 17% of failures from context truncation (p. 7). BRIDGE and PCodeTrans operate per function. SACTOR: "Cost and latency" grows with program size (p. 9).
4. **Test quality as the oracle.** SACTOR (p. 9: coverage), BRIDGE (LLM-generated tests: compile 98.7%, pass execution 51.4%, p. 8), PCodeTrans (uses the same tests for repair and grading, p. 8). Decompile-Diverge (existing suites miss divergences, p. 1).
5. **Unsupported language and binary features.** SACTOR (macros, function pointers, globals, variadics, inline asm; p. 9). DisasLLM (self-modifying code and packing, p. 4). LLM4Decompile (obfuscation; the paper says neither it nor Ghidra handles obfuscated code, per the snippet, SNIPPET).
6. **Baselines.** Many LLM baselines are prompted general models that score near zero (GG p. 6; Forklift Table 7 p. 8; BRIDGE baseline set p. 2). Strong non-LLM baselines (RetDec in BRIDGE, objdump in XDA) often close the gap or win on some metric.

## 4. Things nobody in this set has measured or built

Scope: only what I read. Several of these may exist elsewhere.

1. **Learned heuristics inside a binary translator or emulator.** MLGO, AlphaEvolve and the Google kernel-tiling work change compiler or scheduler decisions. None of the 14 papers applies a learned policy to a runtime translator's block-level decisions (translation-block size, register mapping, flag elimination, or JIT tiering), and none compares it with a hand-written heuristic on a binary translator.
2. **LLM-generated per-game compatibility fixes with automatic validation.** Nothing in the set. PCodeTrans and SACTOR are closest (test-gated repair), but neither targets API shims, game engines, or graphics code, and neither reports time-to-fix or user effort.
3. **Verified LLM translation at whole-program scale.** The largest program in the set is libogg (about 2,000 LOC, 77 functions, SACTOR p. 5). PCodeTrans uses Coreutils and Binutils but per function. No paper gives a whole-program equivalence argument for translated code.
4. **Shader or GPU-code translation with LLM plus validation.** No paper in the set. The search turned up only DXVK 3.0 and VKD3D news (SNIPPET).
5. **Rosetta-style comparison on game workloads.** GG and CRT compare to Rosetta on one small benchmark on one M2 machine, at -O0 (CRT p. 7; GG p. 7-8). No paper measures a translated binary on a graphics-heavy or real-time workload.
6. **Decision models in systems.** No paper I found evaluates Jev or Gemini Decision 1 on a systems task with ground truth.
7. **Behavioral (fuzzing-based) oracles applied to translators.** Decompile-Diverge applies a fuzz-driven behavioral oracle to decompilers (p. 3). I found no paper that applies this to assembly-to-assembly translators (GG, CRT, Guess & Sketch, Forklift), which all use fixed tests or edit distance.

## 5. Places where reported results rest on weak evaluation

Specific, with page numbers:

1. **GG (2025), headline 99.39%**: measured on HumanEval-C at -O0 with unit tests, and the model is trained on AnghaBench/Stack v2 at -O0 and -O2 (p. 3). The hard set (BringupBench) is 49.23% (p. 7). The -O2 result (45.12% ARMv8, p. 6) is the number that matters for shipped binaries. The Rosetta comparison is on one benchmark on one machine.
2. **CRT (2024), abstract vs. eval**: the abstract says "diverse real-world applications," but the test set is HumanEval-C, 164 single functions (p. 5). The speedup figures are at -O0 (case study, p. 9). The 1.73x / 1.47x / 2.41x figures are word-for-word identical to GG's (p. 7-8). The two papers do not say whether they share an experiment. A reader should check before citing both as independent.
3. **Guess & Sketch (2023), counts without a denominator**: Table 2 (p. 8) gives correct counts (70 vs 61 vs 11) on the Project Euler set, but I did not see the total in the pages read. The "57.6% more examples than GPT-4" headline (abstract) therefore cannot be checked from the pages I read. The authors also state the solver proves nothing beyond a finite input set (p. 9).
4. **Forklift (2024), GPT-4 baseline**: GPT-4 scores 0.95% on Synth lifting in all three prompt variants (Table 7, p. 8). Only prompting is tried, no fine-tuning. The "4.4x more accurate than GPT-4" headline therefore compares to a weak baseline. Correctness is I/O-only (p. 2).
5. **LLM4Decompile (2024), readability**: readability is scored by GPT-4o (p. 8), an LLM judge with no human check (per the pages read). Re-executability relies on shipped assertions only.
6. **BRIDGE (2026), "outperforms all baselines"**: RetDec has higher re-compilability than BRIDGE on x86-64 (92.5 vs 88.2 on HumanEval-Decompile; 95.4 vs 87.8 on MBPP, Table 1 p. 6). The "canonical" target is one fixed -O0 IR (p. 2), so BRIDGE's re-executability is measured against one of many valid lifts. Its LLM-generated test suites pass only 51.4% of compiled tests (p. 8). The "ground truth" for CFG accuracy comes from the same pipeline.
7. **PCodeTrans (2026), tautological oracle**: "behavioral consistency" is the test pass rate of the substituted binary, on the same official test suite used to drive repair (p. 8). This is not an independent equivalence check. The -O2 setting is GCC only (p. 8). The baselines are mostly LLM-refinement systems (DeGPT, SK2Decompile), not formal tools.
8. **MLGO (2021), size only**: the only metric is code size vs. LLVM -Oz (Table 2 p. 9; Figs. 5-6 p. 11). Runtime is not measured. The training corpus is an internal search app (p. 9). The paper's own future-work section says the speed objective needs profiling data that it does not yet have (p. 11).
9. **AlphaEvolve (2025), internal evaluation**: scheduling (0.7% fleet recovery, p. 14) and kernel tiling (23% speedup, p. 16) rely on Google's simulator and production fleet. The paper gives no external baseline numbers in the pages read. The math results are checked numerically (p. 9).
10. **SACTOR (2025), small suites**: CRust-Bench is 50 samples (p. 8), libogg is 77 functions (p. 8). Idiomatic success on CRust-Bench is 52% on average across samples (p. 8). The E2E tests are the correctness oracle (p. 2), which the paper admits can miss errors (p. 9).
11. **XDA (2020), instruction boundaries**: on the setting in its own Table II, objdump's average instruction F1 is 99.6 vs XDA's 99.7, and objdump is 100.0 on Linux x86/x64 SPEC CPU2017 (p. 9). XDA's advantage is on function boundaries (99.0 vs IDA's 81.8, p. 9). The abstract's "38x faster than IDA Pro" is the authors' own measurement (p. 1), not checked.
12. **Decompile-Diverge (2026), bounded oracle**: the oracle is AFL++-driven, so "no divergence" is evidence, not proof (p. 3). The study is 300 + 287 functions. The strongest headline ("13% for a single system") is a per-system figure from the abstract, not from a table I read.
13. **IntrinTrans (2025/2026), single benchmark**: pass rate and speedup are measured on one benchmark (VecIntrinBench, Neon intrinsics) and use the same tests as the oracle (p. 4). The "0.85x to 1.28x" speedup range is from the abstract (p. 1).
14. **DisasLLM (2024)**: the comparison omits XDA because its model is not released (p. 9); the authors' headline (approx. 40% better first-instruction detection, p. 2) is on their own obfuscated set. Table II (p. 10) was not read, so I cannot check the F1 values.

---

## 6. Reading and verification log

- Downloaded: 14 PDFs (all verified `%PDF-`, `file`, and `pdfinfo` page counts). One download (DisasLLM) hit a 120s timeout in a background job and was rerun in isolation; the file verified after the rerun.
- Read: Every paper has at least its abstract and introduction read. Method, evaluation and limitations were read for GG, CRT, Forklift, LLM4Decompile, Guess & Sketch, MLGO, AlphaEvolve, SACTOR, PCodeTrans and DisasLLM (partial: no Table II). Decompile-Diverge, BRIDGE, IntrinTrans and XDA have partial reads, with the unread pages listed in each entry above.
- Several multi-page Read calls returned no page images (rate limit). I re-read those pages one at a time. Anything still listed as unread above was not read.
- Not reached: the SALTyRN blog, the Apple WWDC session page, and the "No More Translation at Runtime" paper.
- Several filenames carry the wrong first author (taken from the search-result listing, not the PDF). The actual first authors are in each entry. The filename convention was followed as given by the task, using the first author the search results named. Two filenames need renaming: `2025_zhou_sactor-c-to-rust.pdf` should be `2025_zhou_sactor-c-to-rust.pdf` and `2024_rong_disasllm-obfuscated.pdf` should be `2024_rong_disasllm-obfuscated.pdf`. `2025_han_intrintrans.pdf` should be `2025_han_intrintrans.pdf`. I did not rename them, because the task names the convention but not a procedure for correcting it; ask before renaming.
