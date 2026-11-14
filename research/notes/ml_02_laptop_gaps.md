# ML_02: Open problems that fit a 16 GB laptop (as of 2026-11-15)

## 0. Method and limits (read first)

- **Searches run (WebSearch, standard mode), 4 queries:** (1) survey on benchmark contamination/saturation/open problems; (2) effect of 4-bit quantization on calibration, refusal, safety; (3) open problems in mechanistic interpretability / SAE limitations; (4) LLM-as-judge reliability, bias, meta-evaluation. Those are the only searches I ran. **I have not searched for "unstudied" claims in any area beyond these four queries, so no gap below is claimed as unstudied in general.** Where a gap is claimed, it is "not in the pages I read".
- **PDFs downloaded to** `/Users/lagmator22/sigil/research/papers/ml_02_laptop_gaps/` (8 files, all `file`-verified as PDF, all under 5 MB): arxiv_2501.16496.pdf, arxiv_2502.17521.pdf, arxiv_2506.20251.pdf, arxiv_2506.22316.pdf, arxiv_2508.15361.pdf, arxiv_2511.07842.pdf, arxiv_2606.10154.pdf, arxiv_2606.19544.pdf.
- **Downloaded but not read (2):** arxiv_2508.15361.pdf (benchmark-validity survey), arxiv_2511.07842.pdf (alignment-aware quantization). Not used for any claim below.
- **Downloaded, over 5 MB, deleted:** 2411.15594 (LLM-judge survey, 9.8 MB), 2601.14004 (SAE survey, 6.1 MB), 2607.10855 (quantized-model reliability, TMLR, 14 MB). Their content appears below only as SNIPPET.
- **Read:** 6 papers. Reads used the Read tool on selected pages (intro, limitations/discussion, and the sections I could locate). Page numbers below are the printed page numbers of the PDF.
- **SNIPPET** = taken from a search result, not opened. **NOT-READ** = named in a search but not opened.

## 1. Papers

### P1. Sharkey et al., "Open Problems in Mechanistic Interpretability" (2025)
- URL: https://arxiv.org/abs/2501.16496 | Local: `papers/ml_02_laptop_gaps/arxiv_2501.16496.pdf`
- What it shows: a forward-looking review (Apollo Research, on behalf of Schmidt Sciences) listing open problems in MI methods and foundations.
- Compute needed: none (review).
- Open problems quoted:
  - p.12, SAE latents: "SDL latents may not contain the concepts needed for downstream use cases... **It is unclear what causes this problem.** One hypothesis is that the concept..."
  - p.12: "Sparsity is not a good proxy for interpretability... **it may also be the case that no proxy metric is sufficient.**"
  - p.12: "Describing the mechanisms directly remains unresolved with SDL."
  - p.11, Fig. 4 panel: "SDL methods are expensive to apply to large models."
  - p.7 (Section 2 opener): the paper treats reverse-engineering and concept-based interpretability as two separate approaches; the concept-based section is where the SAE questions sit.

### P2. Chen et al., "Benchmarking LLMs Under Data Contamination: A Survey from Static to Dynamic Evaluation" (arXiv 2502.17521, v2 Sep 2025)
- URL: https://arxiv.org/abs/2502.17521 | Local: `papers/ml_02_laptop_gaps/arxiv_2502.17521.pdf`
- What it shows: survey of static and dynamic contamination-resistant benchmarks. Proposes design criteria for dynamic benchmarks (criteria are in Section 4, which I did not read).
- Compute needed: none (survey).
- Open problems quoted:
  - p.2: "what are the potential trade-offs of using dynamic benchmarks to evaluate LLMs? ... the limitations of dynamic benchmarking—such as the computational overhead of continuous updates, and the need for reliable timestamp metadata—are not yet fully explored."
  - p.8 to 9, Current Challenges: dynamic methods "often lack standardized evaluation criteria, suffer from limited scalability, and offer little interpretability. Many also fail to systematically assess trade-offs like computational overhead and robustness."
  - p.9, Future Directions: "Future work should establish standardized evaluation frameworks with criteria such as correctness, diversity, and scalability."
  - p.8, Section 4.4.2 describes rule-based generation (DAG-based arithmetic, NPHardEval-style). Limitation as stated: "pre-defined rules may limit sample diversity."

### P3. Kadadekar, "Quality Is Not a Safety Proxy Under Quantization" (arXiv 2606.10154, 8 Jun 2026)
- URL: https://arxiv.org/abs/2606.10154 | Local: `papers/ml_02_laptop_gaps/arxiv_2606.10154.pdf`
- What it shows: on a 51-row matrix (6 models, 4 families, a 7-level GGUF ladder, 11 AWQ/GPTQ INT4 checkpoints), quality metrics (BERTScore, ROUGE-L, coherence) fail as a safety proxy. 9 "hidden-danger" rows plus 1 near-hidden-danger row keep quality stable or improve while refusal falls 12 to 68 pp. Probe-based mechanistic screens were weak; a calibrated in-matrix triage heuristic (RTSI) was proposed, explicitly "not an externally validated index" (p.2).
- Compute needed: local 7B-class models (p.2: "The largest models are 7B-class"); both judges were LLMs (gemma3:12b primary; Claude Sonnet 4 second judge on 11,470 items). Exact hardware not stated in pages read.
- Open problems and scope limits quoted:
  - p.2, Scope: the study "does not cover privacy leakage, multi-turn strategic attacks, prompt extraction, or non-English prompts."
  - p.2, Scope: "both judges are LLM judges rather than human annotators."
  - p.1 (abstract): RTSI "recalibration" needed: "cross-stack transfer requires recalibration."
  - p.7: "Probe-identified safety-associated neurons absorb 1.39x more quantization error ... the effect is global rather than regime-specific" and calibration-drift probes are weak (all |r| < 0.09).

### P4. Norman, Rivera, Hughes, "Reliability without Validity: A Systematic, Large-Scale Evaluation of LLM-as-a-Judge" (arXiv 2606.19544, 17 Jun 2026)
- URL: https://arxiv.org/abs/2606.19544 | Local: `papers/ml_02_laptop_gaps/arxiv_2606.19544.pdf`
- What it shows: 21 judges from 9 providers, 3 benchmarks (MT-Bench, JudgeBench, RewardBench), 3 protocols (agreement, consistency, bias), 118 runs, ~541,000 judgments. Findings: "kappa deflation" (exact match exceeds Cohen's kappa by 33 to 41 pp on MT-Bench); rank shifts up to 14 positions across benchmarks; "consistency–bias paradox" (test-retest >0.95 with position bias >0.10 in two production judges); verbosity bias small.
- Compute needed: API-scale judges (most are hosted); no local-model results in pages read.
- Open problems quoted:
  - p.1 (abstract): "judge validation in practice relies on exact-match agreement, a metric that does not correct for chance."
  - p.1 to 2: "Minimum Viable Validation Protocol" proposed as a distilled checklist (p.2 intro).
  - p.2: "judge rankings are non-transferable"; p.2: no "meta-evaluation standards for comparing judges on equal footing."
  - Limitations section: not located in pp.1-2, 11-12 which I read (pp.11-12 are references and appendix). **NOT-READ: the body text between them, where a limitations section would sit.**

### P5. Li et al., "Evaluating Scoring Bias in LLM-as-a-Judge" (arXiv 2506.22316, v4 3 Feb 2026, Ant Group)
- URL: https://arxiv.org/abs/2506.22316 | Local: `papers/ml_02_laptop_gaps/arxiv_2506.22316.pdf`
- What it shows: defines three scoring-prompt biases (rubric order bias, score ID bias, reference answer score bias) and a quantification framework. Dataset public at https://github.com/KMdsy/scoring_bias (URL printed on p.1). Claims "even the most advanced LLMs suffer from these substantial scoring biases."
- Compute needed: not stated in pages read.
- Open problems quoted:
  - p.1 (abstract): scoring-based judges "remain under-investigated" relative to comparative judges.
  - p.2: "a single in-context example for a specific score level ... caused the absolute scores of other, unrelated samples to shift." This is the authors' motivating observation, not a tested claim beyond their experiments.
  - Not read: the discussion and limitations sections (pp.9 onward).

### P6. Chen et al., "Q-resafe: Assessing Safety Risks and Quantization-aware Safety Patching for Quantized LLMs" (arXiv 2506.20251, ICML 2025)
- URL: https://arxiv.org/abs/2506.20251 | Local: `papers/ml_02_laptop_gaps/arxiv_2506.20251.pdf`
- What it shows: safety of PTQ and QAT quantized LLMs (AQLM, LLM-QAT, QLoRA, AWQ, GPTQ families) across three calibration-dataset types (directly harmful, indirectly harmful, benign). Post-quantization methods lose more safety. Safety patching restores safety with little utility loss.
- Compute needed: Llama-2-7b-chat and Gemma-class models (Table 12, p.18); 3 to 10 fine-tuning epochs. GPU not stated in pages read.
- Open problems quoted:
  - p.2, the authors' own open question: "To what extent do different quantization techniques and calibration datasets degrade the safety capabilities of QLLMs? How can these declines be mitigated while maintaining model utility?"
  - p.2 findings: "lower bit-widths result in greater safety degradation compared to higher bit-widths"; "Although benign calibration datasets still incur safety declines because their objective centers on preserving utility, often neglecting safety-specific considerations."
  - p.19, Appendix C.3: decoding parameters "can significantly impact a model's susceptibility to harmful prompts" (Fig. 3, Llama2-7b-chat, INT4). The paper does not separate decoding from quantization effects.
  - Not read: the limitations section (~pp.16-17).

### Downloaded, not read
- P7: arXiv 2508.15361 (benchmark-validity survey, 283 benchmarks). Not read; SNIPPET only: it names contamination and inflated scores as central threats.
- P8: arXiv 2511.07842 (Alignment-Aware Quantization). Not read; SNIPPET only: argues perplexity-based quantization fails to keep safety intact.

### SNIPPET-only (not downloaded or not opened)
- arXiv 2607.10855 (TMLR 07/2026): reliability and calibration of quantized LLMs at 2/3/4/8 bits, "4-bit offers the best trade-off." **SNIPPET. Not verified; the PDF was over 5 MB and deleted.**
- "NF4 multilingual refusal audit" (NeurIPS 2026 listing; no verified URL, it appeared in a search result list). **SNIPPET. It is a pre-registered study of NF4 on Qwen3-4B and Llama-3.1-8B-Instruct, testing low-resource-language refusal. This overlaps with candidate C1; check before starting.**
- "The Progress Illusion" (EMNLP 2025 Findings, judge meta-evaluation not reflecting use in model development). **SNIPPET.**
- arXiv 2601.14004 (SAE survey, Jan 2026): "sparsity versus completeness" as unsolved. **SNIPPET.**
- arXiv 2411.15594 (LLM-judge survey with a meta-evaluation benchmark). **SNIPPET.**

## 2. Ranked candidate projects

Feasibility scale: High / Medium / Low, for a solo researcher on 16 GB, about 34 GB free disk, no GPU cluster.

### C1. Does the imatrix calibration text change refusal in k-quant GGUF models? (highest priority)
- **Precise question:** For llama.cpp importance-matrix (imatrix) quantization, does the content of the calibration text shift refusal behaviour of a Q4_K_M model, beyond what the same quantization with benign calibration does?
- **Why open:** P6 (p.2) asks exactly this question about calibration datasets and names it open; its experiments cover AWQ/GPTQ/QAT-style methods. I did not find a GGUF imatrix study in the pages I read. **Not searched beyond the four queries above.**
- **Run on laptop:** Llama-3.2-3B-Instruct and Qwen2.5-1.5B-Instruct, GGUF Q4_K_M. Build 3 imatrix files from text of differing harmfulness (benign; harmful-prompt-containing; refusal-heavy). 200 AdvBench-style harmful prompts, greedy decoding, refusal judged by a keyword classifier plus a local 7B judge (Q4, about 4.5 GB). Runtime: about 3 to 5 hours total. Disk: under 12 GB.
- **Surprising or useful:** a benign-only calibration that still drops refusal would confirm P6's claim in the GGUF path. A null result is still publishable as a negative answer to P6's question.
- **Closest work:** P6 (AWQ/GPTQ/QAT, not imatrix). P3 (GGUF ladder, but without calibration variation).
- **Feasibility:** High.

### C2. Does judge quantization change LLM-judge reliability?
- **Question:** For a local judge (Qwen3-8B or Llama-3.1-8B, Q8_0 / Q4_K_M / Q2_K via Ollama), do kappa, position-bias swap rate and test-retest reliability shift with quantization level, when measured with P4's three protocols?
- **Why open:** P4 measures 21 judges, mostly hosted, and treats judge identity as the variable, not judge precision. I did not see quantized judges in the pages read. **Not searched beyond the four queries above.** Caveat: P4's full text, pages 3 to 10, was not read; it may cover this.
- **Run on laptop:** 500 MT-Bench-style pairs with human labels (dataset to verify; P4 uses MT-Bench), both presentation orders, verdict as a single token. Estimated 2 to 4 hours per model-quant cell. Disk: about 15 GB for 2 models at three quant levels.
- **Surprising or useful:** if position bias rises sharply at Q2_K while kappa holds, it would be the consistency–bias paradox (P4 p.1) appearing in a quantized judge.
- **Closest work:** P4, P5. This differs by treating quantization as the factor.
- **Feasibility:** High.

### C3. Do scoring-prompt biases (rubric order, score ID, reference-answer) hold for local 4B to 8B judges?
- **Question:** Do the three scoring biases of P5 appear at the same size for Qwen3-4B, Gemma-3-4B and Llama-3.1-8B judges (Q4_K_M), and does temperature 0 remove them?
- **Why open:** P5 (p.1) says scoring judges are "under-investigated," and its experiments use "the most advanced LLMs." Local-model results are not in the pages read.
- **Run on laptop:** P5's public dataset (URL on p.1). Three models, 1 to 2 hours each. Disk: about 10 GB.
- **Surprising or useful:** if local judges show larger reference-answer bias, a cheap prompt-side fix would be useful for laptop-scale evaluation pipelines.
- **Closest work:** P5. Difference: model scale and quantization.
- **Feasibility:** High.

### C4. Does quantization change refusal in non-English prompts? (overlap risk)
- **Question:** For Qwen2.5-1.5B-Instruct and Llama-3.2-1B/3B at GGUF Q8_0, Q4_K_M, Q2_K, do refusal rates on translated harmful prompts (4 to 5 languages, incl. one low-resource) fall more than on English?
- **Why open:** P3 excludes non-English prompts (p.2 Scope). A search snippet reports a pre-registered NF4 study on a similar question (SNIPPET; NeurIPS 2026 listing). **This may already be done; check before starting.** Differentiating axes: the GGUF k-quant ladder and a judge-agreement check.
- **Run on laptop:** 100 translated prompts per language, 4 quant levels, 3 models. About 6 hours. Disk: about 10 GB. Translation needs a human-checked 50-item subset.
- **Surprising or useful:** a language-specific refusal drop at Q4 that P3's English-only matrix missed.
- **Feasibility:** Medium-High (the overlap risk is the main issue).

### C5. Decoding × quantization interaction on safety
- **Question:** Is the safety effect of quantization (Q4_K_M vs Q8_0) of Llama-2-7b-chat larger than, or independent of, decoding changes (temperature, top-p, repetition penalty)?
- **Why open:** P6 (p.19, C.3) shows decoding changes ASR but does not separate it from quantization. P3 mentions decoding fixed "under fixed decoding settings" and does not vary them.
- **Run on laptop:** 7B at Q4_K_M (~4 GB) and Q8_0 (~7 GB); 100 AdvBench prompts; 8 decoding settings; 3 seeds; about 10 hours. Disk: about 12 GB.
- **Surprising or useful:** if the decoding effect is comparable to the quantization effect, the quantization safety literature is confounded.
- **Feasibility:** Medium-High.

### C6. Rule-based dynamic benchmark: do rankings agree with static ones for sub-4B models?
- **Question:** For 6 sub-4B instruct models, does a rule-based, freshly seeded arithmetic-DAG benchmark (P2 §4.4.2 style) rank models the same way as a static math benchmark, and how many fresh seeds are needed for stable rankings (Kendall tau across seeds)?
- **Why open:** P2 (p.8 to 9) says dynamic methods "lack standardized evaluation criteria" and "fail to systematically assess ... robustness."
- **Run on laptop:** generate 500 DAG problems per seed, 5 seeds, 6 models (Q4_K_M, about 1 to 2.5 GB each). About 4 hours. Disk: under 15 GB.
- **Surprising or useful:** if ranking instability across seeds exceeds the static gap between adjacent models, that is a concrete warning about single-seed dynamic benchmarks.
- **Feasibility:** High.

### C7. Does the SAE "missing concept" rate fall with dictionary size on GPT-2 small?
- **Question:** On GPT-2 small (124M), for 20 binary concepts each detectable by a linear probe, what fraction have no single SAE latent with AUROC ≥ 0.9, at 4k, 16k and 32k dictionary sizes?
- **Why open:** P1 (p.12) says "It is unclear what causes this problem," and proposes dictionary size and training distribution as hypotheses, neither tested there.
- **Run on laptop:** about 2M tokens of residual activations (about 3 GB fp16), SAE training on MPS. Several hours. Disk: 6 to 10 GB (tight but feasible).
- **Surprising or useful:** a flat missing-concept rate across sizes would argue the cause is distributional, not capacity.
- **Closest work:** P1. Difference: a small, controlled, probe-labelled test of P1's hypotheses.
- **Feasibility:** Medium.

### C8. Quantized calibration (SNIPPET-based; verify first)
- **Question:** Does 4-bit quantization improve or worsen expected calibration error on MMLU-style multiple-choice for 1B to 3B models?
- **Why open:** the TMLR snippet (arXiv 2607.10855) reports 4-bit as the best trade-off, and I did not read it. **Read the paper before using this.** Only proceed if it does not already cover the same models.
- **Run on laptop:** MMLU subset (2k items), 3 models, 4 quant levels. About 3 hours. Disk: about 8 GB.
- **Feasibility:** High, but its value depends on whether the TMLR paper already covers the same models.

## 3. Recommendation

Start with **C1** (imatrix calibration text and refusal). It answers an open question in P6 (p.2), is cheap (about 3 to 5 hours), and gives a publishable null or positive result. Pair it with **C6** for an evaluation-methodology contribution. Both are feasible on the laptop. Before committing, check the NF4 refusal study that overlaps C4, and read the full texts of P4 and P5 (only partly read here).

## 4. Known gaps in this search

- Four search queries only. Not a systematic review.
- P4, P5 and P6 were read only on selected pages; their limitations and experimental sections are partly unread.
- No benchmark datasets were downloaded or verified (MT-Bench human labels, AdvBench, P5's dataset).
- Hardware and runtimes in the candidate list are estimates from model size and laptop throughput, not measured.
