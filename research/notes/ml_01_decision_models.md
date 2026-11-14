# Prior-art check: "independent audit of decision models" (ml_01)

Date: 2026-11-15. Scope: what is public about decision models, the prior literature on the effects in the candidate idea, and the verdict.

Labels used below:
- **READ**: local PDF opened and read (pages noted; most papers were read for abstract, intro, method and key result pages, not cover to cover).
- **FETCH-SUMMARY**: web page opened with WebFetch. The text is a small-model summary, not verbatim. Re-check quotes before use.
- **SNIPPET**: seen only in search-result text. Not opened.
- **NOT OPENED**: could not be retrieved (403, empty response, or not attempted).

Local PDFs: `/Users/lagmator22/sigil/research/papers/ml_01_decision_models/` (9 files, all listed below).

---

## 1. What is already public about decision models

| Item | Source | Status |
|---|---|---|
| Gemini Decisions API announcement (2026-11-11). Question types: yes/no, choice (2-255 options, normalised probabilities across candidates), ordered rubric score. Up to 1,000 independent questions per request over one shared input (up to 256K tokens). Latency 50-100 ms compute, 150-250 ms end-to-end, quoted for inputs up to 16K tokens. | https://blog.google/innovation-and-ai/technology/developers-tools/gemini-decisions-api/ | FETCH-SUMMARY. The page says "scores your candidate options in a single forward pass". It also says candidates are "normalized across all candidate options". It says "lowest calibration error" on the company's own benchmarks, with no methodology. |
| Gemini Decision 1 benchmark numbers (92.2% JevBench public; 90.0% Jev 1.14; 90.9% GPT-6 Luna; 86.6% Gemini 3.5 Flash-Lite) | https://www.marktechpost.com/2026/11/11/google-gemini-decisions-api-gemini-decision-1/ | SNIPPET, self-reported by Google. |
| Pricing ($0.10 per 1M input tokens, $0 output, free AI Studio tier) | search summary citing the Google post | SNIPPET |
| TypeSafe Jev: RLCD training ("Reinforcement Learning for Calibrated Decisions"), output concentration as a confidence signal, injected text can shift probabilities | Respan, Towards Data Science, Mixpeek (search summaries) | SNIPPET. TypeSafe's own docs were not opened. |
| JevBench (Benchmark Heaven leaderboard): 1,500 typed decisions (300 public, 1,200 sealed), composite scoring on intelligence, calibration, speed and cost; slow answers (over 10 s) count as wrong since v1.7 | https://parallel.ai/articles/jevbench-benchmark.md ; https://benchlm.ai/benchmarks/jevbench | FETCH-SUMMARY for parallel.ai. Calibration checks the full probability vector (choice: top-label error plus distribution distance; score: ranked-probability error). The article says JevBench does not test option order, duplicate options, batching or injection. Cost is measured in dollars per 1,000 decisions. |
| Open JevBench-style framework preprint: 12 dataset slices, full probability vector, order sensitivity "2.6-5.4% of matched items flipping" | https://www.preprints.org/frontend/manuscript/da3d1f1f93bf32fe4a28e70c6168ef87/download_pub | NOT OPENED (HTTP 403). Snippet only. |
| Wavect "AnyJev" review: Qwen3-8B on a 20-class BANKING77 subset (300 items). Raw answer-flip rate under option reversal 23.0%; with its L0/L1 correction 7.3% / 7.7%. ECE 0.240 raw, 0.184 L0, 0.095 L1. Empirical coverage at 5% error 7.7% raw, 46.3% / 52.0% corrected. Authors call these "project-reported". The review says duplicate options are not tested and that option-set size is tested only at 20 and 18. | https://wavect.io/blog/anyjev-calibration-option-order-bias.md | FETCH-SUMMARY. This is an open-model reimplementation, not the Gemini or TypeSafe model. It is the closest thing to an independent order-sensitivity audit that I found. |
| UCLA eScholarship "decision model" audit (calibration and option-order sensitivity) | https://escholarship.org/uc/item/4t4449jv (and PDF) | NOT OPENED. The landing page returned no content. The PDF download returned 0 bytes. Only the search summary was seen. |
| Mixpeek, Runware, AIML API docs | search results | SNIPPET only |

**Is there already an independent audit?** Partly. The Wavect review (open model, order and calibration only) and the preprint framework and UCLA report (both NOT OPENED, search-summary only) are independent or near-independent. None found tests duplicates, near-duplicates, option-set size, batching or injection on the Gemini or Jev models. JevBench explicitly excludes option order and composition. **So the specific clone/IIA, batching and injection audit on the commercial models appears not to be published as far as I could find, but the search was limited (no arXiv listing search, several sources blocked).**

**Google vs. the pilot on joint scoring.** Google's page describes choice candidates as "normalized across all candidate options". Your reversal result (bit-identical) shows order invariance. It does not show independent scoring by itself, because a jointly-scored model could also split mass equally between identical copies. The decisive test is the ratio test in section 4 below.

---

## 2. Prior literature read (local PDFs)

### 2.1 Surface form competition, label scoring and calibration

**Holtzman, West, Shwartz, Choi, Zettlemoyer (2021). Surface Form Competition: Why the Highest Probability Answer Isn't Always Right.** arXiv:2104.08315. URL: https://arxiv.org/abs/2104.08315. Local: `arxiv_2104.08315.pdf`. READ pp. 1-3.
- Idea: when several strings express the same concept ("computer", "PC"), they compete for finite probability mass, so the correct answer's probability falls. Proposed PMI_DC: reweight each option by its unconditional likelihood in the task domain.
- Results (as read): PMI_DC gives consistent zero-shot gains over raw, length-normalised and contextually calibrated scoring on more than a dozen datasets, for every GPT-2 and GPT-3 model tested.
- Limitations (as read): PMI_DC is worse than other methods on only three datasets; needs a domain premise per task.
- Relevance: this is the known name and mechanism for the **probability splitting across equivalent options** (your observation 1 and the top-probability under-confidence in the candidate idea).

**Zhao, Wallace, Feng, Klein, Singh (2021). Calibrate Before Use: Improving Few-Shot Performance of Language Models.** arXiv:2102.09690. Local: `arxiv_2102.09690.pdf`. READ pp. 1-2.
- Idea: contextual calibration. Estimate the model's bias toward each label using a content-free input (e.g. "N/A") and fit an affine correction.
- Results: up to 30.0 points absolute accuracy gain on GPT-3 and GPT-2; lower variance across prompt choices.
- Limitations: GPT-3 and GPT-2 only; label-bias correction, not option-set composition.

**Kadavath et al. (2022). Language Models (Mostly) Know What They Know.** arXiv:2207.05221. Local: `arxiv_2207.05221.pdf`. READ pp. 1-2 and 8-9 (contents, Section 3.1, Figures 5-7).
- Calibration on multiple choice is good when options are shown and the format is right. Section 3.1 replaces one option with "None of the Above": accuracy falls on MMLU and calibration gets much worse; the model is biased against using that option (Fig. 7).
- Fig. 5 (as read): no noticeable correlation between accuracy and calibration across BIG-Bench tasks.
- Relevance: option-set composition (a generic option changes the other options' calibration) and the accuracy-calibration disconnect (your observation c).
- Limitations: Anthropic models only; P(True) vs. choice format is a different comparison from yes/no vs. two-option.

**Guo, Pleiss, Sun, Weinberger (2017). On Calibration of Modern Neural Networks.** arXiv:1706.04599 (ICML 2017). Local: `arxiv_1706.04599.pdf`. READ p. 1 (abstract, intro).
- Modern networks are miscalibrated; temperature scaling is a simple fix. Background only for calibration metrics (ECE, reliability diagrams).

### 2.2 Option order, option IDs and choice sensitivity

**Pezeshkpour & Hruschka (2023). Large Language Models Sensitivity to the Order of Options in Multiple-Choice Questions.** arXiv:2308.11483. Local: `arxiv_2308.11483.pdf`. READ pp. 1-2.
- GPT-4 and text-davinci-003 on five MCQ benchmarks: performance gap up to about 75% (zero-shot) from reordering options. Sensitivity is linked to positional bias between the top-2 or top-3 choices. Placing the top two options first and last amplifies bias; adjacent placement reduces it. Two calibration approaches gain up to 8 points.
- Limitation: the models are generative LLMs; not decision models; no duplicate or clone options.

**Zheng, Zhou, Meng, Zhou, Huang (2024). Large Language Models Are Not Robust Multiple Choice Selectors (ICLR 2024).** arXiv:2309.03882. Local: `arxiv_2309.03882.pdf`. READ pp. 1-2.
- Attributes selection bias mainly to token bias: a priori probability on the option ID tokens (A/B/C/D). Moving the golden answer position shifts accuracy by up to 15.2 points (llama-30B, Table 1). PriDe debiasing: estimate the ID prior on a few samples, then divide it out.
- Relevance: directly explains **observation 3** (equal descriptions with different IDs split 0.63 vs 0.37). The ID string carries a prior, and the fix is permutation-based prior estimation. Not tested on decision models.

**Xu, Wang, Zheng, Chuang, Szalay, Hu, Braverman (2025). Self-Ensemble: Mitigating Confidence Mis-calibration for Large Language Models.** arXiv:2506.01951. URL: https://arxiv.org/abs/2506.01951. Local: `arxiv_2506.01951.pdf` (5.57 MB, slightly over the 5 MB guideline). READ pp. 1-2.
- Confidence mis-calibration in MCQA grows with the number of choices. Correct answers are under-confident and incorrect answers over-confident. Fix: randomly split K options into groups of at most m, score each group, average. Claims about 8% average accuracy gain (as read in the intro).
- Relevance: the closest existing method to **the clone/nesting correction** (grouping options before normalising). It is an LLM method, not a choice-model fix. Their under-confidence on correct answers at larger K matches your observation (a).
- Limitations: only pp. 1-2 read; 3 LLMs; no decision-model or clone test.

### 2.3 Routing and guardrails (adjacent use cases)

**Ong, Almahairi, Wu, Chiang, Wu, Gonzalez, Kadous, Stoica (2025). RouteLLM: Learning to Route LLMs with Preference Data (ICLR 2025).** arXiv:2406.18665. Local: `arxiv_2406.18665.pdf`. READ pp. 1-2.
- Binary routing between a strong and a weak model; more than 2x cost reduction at quality on MT-Bench / MMLU / GSM8K. Related work cites FrugalGPT and AutoMix as cascades.
- Relevance: routing with calibrated confidence is an adjacent use; it does not address the tool-set composition (several similar tools).

**Inan et al. (2023). Llama Guard: LLM-based Input-Output Safeguard for Human-AI Conversations.** arXiv:2312.06674. Local: `arxiv_2312.06674.pdf`. READ p. 1 (abstract, intro).
- Taxonomy-based multi-class safety classification with a binary decision; taxonomy can be changed at inference.
- Relevance: the many-violation-categories guardrail case. I did not find a category-count dilution analysis in the part I read.

**Prompt injection (not kept).** Greshake et al. (2023), arXiv:2302.12173, is the standard reference for indirect prompt injection. I downloaded it (7.3 MB, over the size guideline) and read only p. 1. It was removed from the folder. Cite from its abstract only.

---

## 3. Discrete-choice background (not opened)

The red-bus/blue-bus problem, IIA, and nested logit are standard discrete-choice results. I did not open a textbook, so the following are SNIPPET-level:
- Nested logit notes (Purdue, `CE615` lecture; MIT 1.201J lecture 4; Sawtooth "The Red-Bus/Blue-Bus Problem" help page). Snippets: a car and red bus each at 50%; adding an identical blue bus gives MNL 1/3 each, so the bus family rises to about 2/3. Nested logit puts identical alternatives in one nest with a correlation parameter lambda.
- Valkanova & Yordanov (arXiv:2409.15299, SNIPPET only, NOT OPENED): GPT-3.5 and GPT-4 as recruiters show an attraction (decoy) effect; framed as an IIA violation. A decoy effect, not a clone effect.
- arXiv:2603.27868 (SNIPPET only): IIA-violating AI choice data used to identify preference parameters.
- Prefgraph LLM benchmark (SNIPPET only): an IIA check that adds a third action to test whether a preference flips.

---

## 4. Checking the pilot against the MNL/IIA prediction (arithmetic from the numbers you reported)

Under independent scoring plus normalisation (multinomial logit), the ratio of two non-clone options is unchanged by adding a third, and k identical copies of one option split its share equally.

- **Observation 2 (duplicate "negative").** Two options: P(positive) = 0.506, so P(negative) = 0.494. Odds ratio r = 0.506/0.494 = 1.024. With "negative" duplicated (two equal-utility copies), MNL predicts P(positive) = 1.024/(1.024+2) = **0.339**. Observed 0.357. Negative family predicted 0.661, observed 0.419 + 0.223 = 0.642. The result is close to MNL. The copies are not exactly equal (0.419 vs 0.223), which is observation 3.
- **Observation 1 (k identical copies of the correct option).** If all mass is on the copies, MNL gives 1/k: 0.50, 0.25, 0.125 for k = 2, 4, 8. Observed 0.57, 0.30, 0.15. The excess (0.02-0.07) is small but not zero. Whether copies sum to ~1.0 is what you reported; this is consistent with the model.
- **Observation 4 (irrelevant option ~0, no change).** Consistent with IIA only if its utility is negligible. This is weak evidence for IIA, because a near-zero option cannot change the ratio much. A non-negligible third option is needed (see section 5).
- **Observation 3 (same description, different IDs: 0.63 vs 0.37).** log-odds difference = ln(0.63/0.37) = 0.53 nats from the ID string alone. This is the token/ID prior of Zheng et al. (2024), and surface-form competition (Holtzman et al., 2021), applied to a decision model.

---

## 5. Verdict

**(1) What is already known that overlaps the idea.**

- *Probability splitting across equivalent options (observations 1, 2).* Known as **surface form competition** (Holtzman et al., 2021, READ), and in discrete choice as the **red-bus/blue-bus problem / IIA violation** (classical; SNIPPET-level sources). The fix in LMs is **PMI_DC** (Holtzman); the fix in choice models is **nested logit** (lambda correlation within a nest). Self-Ensemble (Xu et al., 2025, READ pp. 1-2) divides options into groups before averaging, which is the same idea as grouping clones before normalising. The mechanism is not new.
- *Under-confidence on correct answers with many options (candidate observation a).* Documented as the "confidence mis-calibration grows with the number of choices" problem (Self-Ensemble, READ). Also "top-1 probability is the wrong confidence when several answers are acceptable" appears in multi-answer calibration work (arXiv:2602.07842, SNIPPET only, NOT OPENED).
- *Option-order sensitivity (candidate idea).* Well documented for generative LLMs (Pezeshkpour & Hruschka 2023; Zheng et al. 2024, both READ). The Wavect review (FETCH-SUMMARY) shows 23% answer flips under reversal for an open 8B model, and the preprint framework reports 2.6-5.4% for an unnamed model (SNIPPET only). For the Gemini model, your bit-identical reversal result is a stronger order-invariance result than anything in these papers.
- *Option ID strings (observation 3).* Documented as token/ID bias for MCQ prompts (Zheng et al., 2024, READ). Not tested on decision models.
- *Format inconsistency (observation 6, yes/no vs. two-option).* The Kadavath paper (READ) shows that the P(True) and multiple-choice formats give different calibration pictures. Direct yes/no vs. two-option consistency on ambiguous inputs was not found in anything I read, so treat this as adjacent, not solved.
- *Accuracy and confidence not aligned (observation c).* Kadavath Fig. 5 (READ): no correlation between accuracy and calibration across BIG-Bench tasks.
- *Calibration claims on decision models.* Google and TypeSafe claim calibration; JevBench measures it on its own sealed benchmark; neither checks option-set composition (parallel.ai, FETCH-SUMMARY).

**(2) What is new, because the model class is new.**

- Measuring these effects on the first commercial closed-set decision models (Gemini Decision 1 and Jev), with API semantics (joint normalisation, per-request question batching, IDs). I found no published test of duplicates, near-duplicates, batching or injection on these models. JevBench explicitly excludes option order and option composition.
- The **batching null** (difference exactly 0 across five unrelated questions). This suggests per-question isolation. It is a useful engineering property, but a null on unrelated questions does not show absence of interference for related ones.
- **Practical consequence for threshold rules.** IIA does not change the argmax between two non-clone options. It does change any threshold on a single option's probability. A guardrail with K "violation" categories and one "allowed" option will see each violation category's mass fall as roughly 1/K, so a rule that fires on the top violation category misses more as categories are added. The fix is to aggregate over the family (sum of violation mass). A router with several similar tools has the same dilution. This has not been measured on labelled guardrail or routing data, to my knowledge, and it is the part most likely to matter in practice.

**(3) Most convincing and cheapest experiments.**

1. **Ratio test for independent scoring (decisive for the scoring question).** Pick a non-clone third option with substantial mass (not ~0). If P(a)/P(b) changes when c is added, the model is not IIA-consistent. This is cheap: a few hundred items.
2. **MNL-consistency error on clones.** For items with two options a, b: predict the k-copy probabilities from the two-option ratio and compare (as in section 4). Report the error with bootstrap CIs over at least 200 items. Your 10-sentence pilot cannot support a claim without CIs.
3. **ID-swap control.** Same options with IDs permuted (as in Zheng et al.). Separates the ID prior from the description effect.
4. **Family-aggregation fix.** Compare argmax, threshold on top option, and family-sum thresholds for a guardrail with K = 1, 2, 4, 8, 16 violation categories against one allowed option. Use a labelled set (e.g. an open safety set). Report recall at fixed false-positive rate. This is the most publishable practical finding.
5. **Open-weights baseline.** The same tests with a 7-8B open model using logit scoring of option labels, plus PMI-style and PriDe-style corrections. If the effects appear in open models with the same fix, the claim becomes "the model class inherits LLM label-scoring biases", which is less novel but reproducible.
6. **Format consistency.** Yes/no vs. two-option on a set of ambiguous inputs with labels. Report agreement and calibration per format.
7. **Batching test with related questions**, and a repeated-request determinism check, so that the zero difference is not an artefact of caching.

**(4) Novelty estimate.** **Incremental.** The phenomena are established (surface-form competition, IIA/clone effects, ID token bias, option-order sensitivity, under-confidence with many options). A benchmark audit of the new commercial decision models with the clone, ID, batching and format tests is new as an evaluation, but the mechanisms are known. Substantial novelty would need a validated correction method (family-aware normalisation, or nested/grouped scoring with PriDe-style priors) that beats baselines on several decision models and on open-model logit baselines, plus a guardrail or routing study with labelled data. **Venue:** datasets-and-benchmarks track, or a workshop on calibration, trustworthy LLM evaluation, or LLM guardrails. A main-track submission needs the correction method and the guardrail/routing study. JevBench already covers calibration, so the audit has to be framed around the composition and ID effects it leaves out.

**(5) Strongest objection a reviewer would raise.** "This is the red-bus problem and surface-form competition applied to one API. The clone results are what IIA predicts, and the paper does not show anything about the mechanism that the Holtzman or Zheng papers did not already show. Your pilot is 10 sentences with no confidence intervals, on one model version of a closed API that can change without notice." The answer has to be the guardrail/router consequence with labelled data and CIs. A second likely objection: the "correct" probability for ambiguous or equivalent options is not well defined, so calibration against the single labelled answer is ill-posed. The ratio and family-sum tests avoid that by testing consistency, not accuracy.

---

## 6. Limitations of this search

- Several key sources could not be opened: the UCLA eScholarship audit (empty response), the preprints.org framework (HTTP 403), TypeSafe's own docs, and the discrete-choice texts (snippets only).
- Google and JevBench pages were read via a summarising fetch, not verbatim. Numbers from them need checking against the originals.
- arXiv search was not exhaustive. There may be 2026 papers on decision models, clone effects in LLM choice, or option-set composition that I did not find.
- PDF reading covered the abstract, introduction and key result pages of each paper, not the full text.
- Downloaded and removed: Greshake et al. (prompt injection, 7.3 MB, read p. 1 only), Geng et al. survey (read p. 1 only), and arXiv:2605.06939 (LLM-judge calibration, not read). Downloads over 5 MB: Self-Ensemble (5.57 MB, kept).
- Per the instruction to write only in the two named paths, I did not save a copy to ~/Downloads, although the user's memory asks for research reports there. Ask if you want a copy.
