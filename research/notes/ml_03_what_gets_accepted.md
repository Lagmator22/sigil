# ML-03: What low-compute work gets accepted, where, and when (as of 2026-11-15)

Scope note: this is a limited survey. I checked about 10 papers and the official deadline and policy pages. I did not read OpenReview reviews, so the reviewer-comment part of the task is not done. Items marked **SNIPPET** come from search-result text and were not checked on the primary page. Items marked **UNVERIFIED** could not be confirmed.

Legend for compute column: "not stated (abstract page)" means the arXiv or ACL Anthology landing page has no compute statement. I did not read the full PDF text for these, so a compute statement could still exist in the body or appendix.

---

## 1. Example table

| # | Title | Authors (n) | Affiliations | Venue / track | Award | One-sentence contribution | Compute reported |
|---|---|---|---|---|---|---|---|
| 1 | GPQA: A Graduate-Level Google-Proof Q&A Benchmark | Rein, Hou, Stickland, Petty, Pang, Dirani, Michael, Bowman (8) | NYU, Cohere, Anthropic **SNIPPET** (arXiv PDF) | COLM 2024 **SNIPPET** (NYU archive listing; not checked on OpenReview) | none found | 448 expert-written multiple-choice questions in biology, physics and chemistry, validated for "Google-proofness" | not stated (abstract page); GPT-4-based baseline reaches 39% |
| 2 | Are We Done with MMLU? | Gema et al. (16) | not shown on ACL page | NAACL 2025, Long Papers (verified: aclanthology 2025.naacl-long.262) | none found | Finds MMLU ground-truth errors (57% of analysed Virology questions contain errors **SNIPPET**) and releases MMLU-Redux | not stated (ACL page) |
| 3 | GSM-Symbolic: Understanding the Limitations of Mathematical Reasoning in LLMs | Mirzadeh, Alizadeh, Shahrokhi, Tuzel, Bengio, Farajtabar (6) | Apple **SNIPPET** | ICLR 2025 (arXiv comment "ICLR camera ready"; proceedings PDF and poster page via **SNIPPET**) | none found | Templated variants of GSM8K show accuracy drops when only numbers change, and up to 65% drop when an irrelevant clause is added **SNIPPET** | not stated (abstract page); "several SOTA open and closed models" |
| 4 | Large Language Models Cannot Self-Correct Reasoning Yet | Huang, Chen, Mishra, Zheng, Yu, Song, Zhou (7) | Google DeepMind and UIUC **SNIPPET** | ICLR 2024 (arXiv comment) | none found | Intrinsic self-correction without external feedback often fails, and gains reported elsewhere often rely on oracle labels | not stated (abstract page) |
| 5 | The Reversal Curse: LLMs trained on "A is B" fail to learn "B is A" | Berglund, Tong, Kaufmann, Balesni, Stickland, Korbak, Evans (7) | not on arXiv page | ICLR 2024 poster **SNIPPET** (iclr.cc poster 19033; arXiv page shows no venue) | none found | Finetuned GPT-3 and Llama-1 on fictitious facts fail the reverse direction; GPT-4 scores 79% forward vs 33% reverse on celebrity facts | not stated (abstract page); models finetuned: GPT-3, Llama-1 |
| 6 | Reasoning or Reciting? Exploring the Capabilities and Limitations of LMs Through Counterfactual Tasks | Wu, Qiu, Ross, Akyürek, Chen, Wang, Kim, Andreas, Kim (9) | MIT and BU **SNIPPET** | NAACL 2024 Long Papers (DOI 10.18653/v1/2024.naacl-long.102 **SNIPPET**) | none found | Changed-condition versions of 11 tasks (e.g. base-9 arithmetic) show consistent drops relative to defaults | not checked |
| 7 | How Is ChatGPT's Behavior Changing over Time? | Chen, Zaharia, Zou (3) | not checked | Harvard Data Science Review 2024 **SNIPPET** (not one of the listed venues; included as first-mover evidence, see section 3) | none | Compares GPT-3.5 and GPT-4 API snapshots from March and June 2023; GPT-4 prime-identification accuracy fell from 84% to 51% **SNIPPET** | not checked (API study by design) |
| 8 | Position: Language Model Developers Should Report Train-Test Overlap | Zhang, Klyman, Mai, Levine, Zhang, Bommasani, Liang (7) | not shown | ICML 2025 (proceedings pp. 82460-82482, verified via mlanthology); track: Position | not shown | Only 9 of 30 reviewed models report train-test overlap; argues developers should publish it | none stated (survey of published reports) |
| 9 | Position: Theory of Mind Benchmarks Are Broken for LLMs | Riemer, Ashktorab, Bouneffouf, Das, Liu, Weisz, Campbell (7) | not shown | ICML 2025 (pp. 82091-82130, verified via mlanthology); track: Position | not shown | Most ToM benchmarks test only literal ToM; proposes "functional theory of mind" | none stated |
| 10 | Artificial Hivemind: The Open-Ended Homogeneity of Language Models (and Beyond) | Jiang, Chai, Li, Liu, Fok, Dziri, Tsvetkov, Sap, Albalak, Choi (10) | UW, Ai2, CMU, Stanford, Microsoft (alumnus) **SNIPPET** (UW news) | NeurIPS 2025 D&B, Oral (arXiv 2510.22954 page) | Best Paper **SNIPPET** (UW news; the arXiv page does not mention it) | Dataset of 26K open-ended queries with 31K+ human annotations; over 70 models show intra-model repetition and inter-model homogeneity | not stated (abstract page). Large team, not a solo example. |

Gaps in the table:
- **Two-author or solo papers:** I did not find a verified accepted example with 1-2 authors and no big-lab co-authors in the time spent. The 3-author Chen et al. paper is the smallest team above, and it is outside the listed venues. This is the most important gap for the user's question and needs a targeted search, for example for TMLR or EMNLP Findings papers with 1-2 authors.
- **Compute:** no paper above states its compute on the landing page. The honest default for these studies is "API cost, not reported." I did not read the full PDFs for 1-6, so that is still open.
- **Downloaded PDFs:** six PDFs were saved to `/Users/lagmator22/sigil/research/papers/ml_03_what_gets_accepted/` (gpqa_2311.12022.pdf, mmlu_redux_2406.04127.pdf, gsm_symbolic_2410.05229.pdf, self_correct_2310.01798.pdf, reversal_curse_2309.12288.pdf, chatgpt_drift_2307.09009.pdf). `file` reports all six as PDF. Some page counts from `file` look low (2-3 pages for GPQA and MMLU-Redux). I did not open them to confirm whether they are complete.

---

## 2. Genres

| Genre | Examples | Notes |
|---|---|---|
| Error or quality audit of an existing benchmark | MMLU-Redux (#2) | Strong fit for a solo author: no training compute, and it creates a useful artifact. Also recurs in #9. |
| Robustness or perturbation study exposing a failure mode | GSM-Symbolic (#3), Reasoning or Reciting (#6) | Recurs. Usually small added variants of an existing benchmark. |
| Negative result on a widely assumed capability | Self-correction (#4), Reversal curse (#5) | Recurs. Both are claims about a widely believed property, tested with a few models. |
| Measurement of drift in a closed API | ChatGPT drift (#7) | Outside the listed venues, but the closest match to "API-only audit." |
| New dataset with expert annotation | GPQA (#1) | Dataset work is expensive in annotator time, not compute. |
| Position paper with a small meta-survey | Train-test overlap (#8), ToM benchmarks (#9) | Recurs at ICML 2025. Compute is essentially zero. |
| Large-scale open-ended evaluation | Artificial Hivemind (#10) | Won a best-paper award, but it is a large team and a large dataset. |

Which genres recur and which earn awards: the benchmark-audit and negative-result genres recur most in this sample. Award status was verified for only one paper (#10, best paper per UW news), and that is a large-team dataset paper. I did not check the award status for the other nine, so I cannot say which genres earn orals or spotlights.

Reviewer comments: **not done.** I did not open any OpenReview forum, so I cannot report what reviewers praised or demanded.

---

## 3. First-mover evidence

- **ChatGPT drift (Chen, Zaharia, Zou, arXiv 2307.09009, posted July 2023 per arXiv ID; published HDSR 2024 per SNIPPET).** It compared the March 2023 and June 2023 API snapshots of GPT-3.5 and GPT-4. The arXiv preprint appeared about four months after the March snapshot. This is the clearest example of an early independent audit of a model API that became a well-cited paper. The publication venue is not in the requested list. I did not check citation counts.
- **METR DeepSeek-R1 evaluation (March 2025, blog).** The URL is dated 2025-03-05. It evaluated a third-party-hosted model, and the author says it had no affiliation with DeepSeek. This is a blog post, not a peer-reviewed paper. It is evidence that independent evaluations appeared within weeks of a release, but not that it became a paper.
- **Not found:** I did not find a verified example of a first-mover audit of a 2025-2026 model that was published at one of the listed venues. The EMNLP search returned nothing relevant. This is an open question.

---

## 4. Deadlines (as of 2026-11-15)

Official pages were fetched unless marked otherwise. "AOE" means Anywhere on Earth (UTC-12).

| Venue | Status | Next deadline(s) | Source |
|---|---|---|---|
| **ICML 2027** (Rio de Janeiro, 31 Jul - 6 Aug 2027) | Official CFP is posted. Some submission-process updates are promised "by late November." | Abstract registration: **14 Jan 2027, 11:59 PM AOE** (the CFP page is truncated after "or"). Full paper: **22 Jan 2027, 11:59 PM AOE**. Reviewing: 24 Feb - 16 Mar 2027 (from reciprocal-reviewing page). | https://icml.cc/Conferences/2027/CallForPapers ; https://icml.cc/Conferences/2027/ReciprocalReviewingAndSubmissionQuotas |
| **ICLR 2027** | Deadlines have **passed**. Reviews released 5 Nov 2026; discussion to 18 Nov; decisions 16 Dec 2026 (author guidelines). | Abstract: Sep 18 2026 AOE and full paper Sep 25 2026 AOE (CFP page). A search snippet gives Sep 11 and Sep 16 instead, and I could not resolve this. Workshop submission ~1 Feb 2027 (SNIPPET). Blog-post track 1 Dec 2026 AOE (SNIPPET). | https://iclr.cc/Conferences/2027/CallForPapers ; https://iclr.cc/Conferences/2027/AuthorGuidelines |
| **NeurIPS 2027** (E&D track) | **Not announced.** The 2027 page returned 404. | Last cycle, NeurIPS 2026 E&D (renamed from Datasets & Benchmarks): abstract **4 May 2026**, full paper **6 May 2026** AOE, notification 24 Sep 2026. Expect a similar window in spring 2027; this is an estimate. | https://neurips.cc/Conferences/2026/CallForEvaluationsDatasets ; https://blog.neurips.cc/2026/03/23/introducing-the-evaluations-datasets-track-at-neurips-2026/ |
| **ACL 2027** (Kyoto, 17-22 Aug 2027) | Main-conference CFP posted (per news). Submission window is "January, 2027" per ARR; the exact day is **not announced**. | "January 4, 2027" appears in an aggregator only, **UNVERIFIED**. Commitment date TBA. | https://aclrollingreview.org/dates ; https://2027.aclweb.org/ |
| **NAACL 2027** | ARR cycle closed 12 Oct 2026 (passed). Commitment 23 Dec 2026. | Next: via a later ARR cycle, dates not announced. | https://aclrollingreview.org/dates |
| **EACL 2027** | ARR submission 3 Aug 2026; commitment 11 Oct 2026 (both passed). | - | https://aclrollingreview.org/dates |
| **COLING 2027** | ARR submission 12 Oct 2026 (passed); commitment 23 Dec 2026. | - | https://aclrollingreview.org/dates |
| **COLM 2027** | **Not announced.** Last year's pattern (COLM 2026): abstract 26 Mar 2026, full paper 31 Mar 2026 (SNIPPET). A trackers' estimate says 4 Mar 2027 for COLM 2027, which is **UNVERIFIED**. | Expect late March 2027 (estimate). | https://mldeadlines.com/conference/colm/ (SNIPPET only) |
| **TMLR** | Rolling. No deadline. Desk check within about one week of AE assignment (AE guide). | Rolling | https://jmlr.org/tmlr/editorial-policies.html ; https://jmlr.org/tmlr/ae-guide.html (SNIPPET-level; not fully read) |
| **ICLR 2027 workshops** | Submission ~1 Feb 2027 (SNIPPET) | - | https://iclr.cc/Conferences/2027/CallForWorkshops (not fetched) |

Notes:
- The only near-term date that is still open is ICML 2027 (January 2027). ACL-family cycles that feed 2027 venues are closed or have no announced date.
- The ICML abstract deadline differs between the official page (14 Jan) and a tracker estimate (16 Jan). I used the official page.

---

## 5. Policies that matter for a solo first-time author

**arXiv posting**
- Endorsement is required before a first submission and before a new category (arXiv endorsement help page, verified: "arXiv requires that users be endorsed before submitting their first paper to arXiv or a new category").
- The help page states that at least one positive endorsement is required per category. The help page does not give an institutional-email rule for cs.LG or cs.CL specifically. A January 2026 arXiv blog post (SNIPPET) says an institutional email alone no longer qualifies a newcomer.
- A monthly limit of two submissions per submitter (SNIPPET, socket.dev) is **UNVERIFIED** as an official rule.
- Preprints are allowed at ICML 2027 and ICLR 2027. ICML says not to advertise the paper as an ICML submission during review. ICLR says a nearly identical arXiv version is allowed "so long as you do not refer to it explicitly."

**Anonymity**
- ICML 2027: double-blind, and all submissions must be anonymized.
- ICLR 2027: double-blind. Any paper that reveals identity in the main text or supplement is desk-rejected.
- NeurIPS 2026 E&D: double-blind by default, and the track requires Croissant dataset documentation.

**Reciprocal reviewing (the biggest practical constraint for a solo newcomer)**
- ICML 2027: each submission must designate one of its authors as a reciprocal reviewer at abstract registration. The designated reviewer must have at least one paper accepted at a listed venue by the abstract deadline. A reviewer can be designated for at most 6 submissions. Authors with 3 or more submissions must serve on the PC. The page quotes a rule that submissions not designating an eligible reciprocal reviewer will be desk-rejected. The list of eligible venues was truncated in the fetch, so I could not confirm the full list. **Check this before planning.** A first-time author without an accepted paper may not be able to satisfy this, so a co-author with an accepted paper may be needed.
- ICLR 2027: at least one author must be registered to review at least 3 papers. Authors on 3 or more papers must review at least 6. A submission with no author registered as a reviewer is desk-rejected. Eligibility for the reviewer requirement is tied to having a paper accepted by the abstract deadline. For a newcomer, the practical route is registering as a reviewer.

**Submission quotas**
- ICML 2027: no author on more than 20 submissions. Each author may be a co-author on at most one submission with no eligible reciprocal reviewer. Overages are desk-rejected at random.
- ICLR 2027: same 20-paper cap. Overages are flagged at abstract submission and randomly desk-rejected at full submission.

**Author timing**
- ICLR 2027 and ICML 2027: no authors can be added or removed after the abstract deadline. Author order can change until the full paper deadline (ICLR).

**LLM usage**
- ICML 2027: authors must disclose "substantive use of generative AI tools" and include an AI Disclosure Statement. Reviewers may use privacy-compliant LLMs to polish reviews but may not delegate judgment to them.
- ICLR 2027: an AI use statement is required and does not count toward the page limit. The separate "AI Policy for Authors" was **not retrieved**.
- NeurIPS 2026 E&D: LLM policy is referred to the main-track CFP, which I did not retrieve.
- ACL/ARR: not checked.

**TMLR**
- Authors suggest an action editor at submission. Manuscripts are anonymized. There is no deadline.

**Acceptance decisions and reviewer count**
- ICLR 2027 decisions: 16 Dec 2026 (author guidelines).

---

## 6. Unverified items and next steps

- Reviewer comments on 3-5 OpenReview forums (task 2): not done.
- Compute statements in the full PDFs of papers 1-6, and any for papers 7-10: not checked beyond landing pages.
- Solo or 1-2-author accepted papers: none verified in this sample.
- ICML 2027 full-page policy: the eligible-venue list for reciprocal reviewing was truncated. Fetch the full page before deciding on co-authors.
- ICLR 2027 deadline conflict: homepage (18/25 Sep) vs author guidelines (11/16 Sep). Both are in the past, so this does not affect planning.
- ACL 2027 exact submission day: not announced in sources I could reach.
- COLM 2027: not announced. COLM 2026 dates came from a search snippet only.
- NeurIPS 2027: not announced.
- The arXiv monthly limit and whether an institutional email alone is enough for cs.LG and cs.CL: not confirmed from an official source.
- The user's auto-memory asks for research reports in `~/Downloads`. This note was written to `/Users/lagmator22/sigil/research/notes/`, as the task specified. Nothing was written to Downloads.
