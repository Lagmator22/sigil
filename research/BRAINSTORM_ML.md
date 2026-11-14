# AI/ML directions doable on one Mac — state as of 2026-11-15 05:00

Constraint: one M2 Pro, 16 GB RAM, little disk, free-tier Gemini key, local Ollama.
Notes behind this file: `research/notes/ml_01_decision_models.md` (prior art),
`ml_02_laptop_gaps.md` (other candidates), `ml_03_what_gets_accepted.md` (genres,
deadlines, rules). Those notes come from Haiku agents; two were shallow passes
(four web searches for `ml_02`), so "open" there means "not found in one pass".

## 1. Lead candidate: option-list composition effects in decision models

Decision models (Gemini Decision 1, released 2026-11-11; Jev) score closed-set
options and return probabilities. They are sold for guardrails, routing and grading.

### What was tested first-hand

**Pilot** (`experiments/decision_audit/pilot.py`, 10 sentiment sentences):

| Manipulation | Result |
|---|---|
| k identical copies of the correct option | largest single probability about 0.57, 0.30, 0.15 for k = 2, 4, 8; the copies still sum to about 1.0 |
| duplicate one option on an ambiguous sentence | P(positive) 0.506 → 0.357, losing to "negative" at 0.419 |
| same description, different option ids | uneven split, about 0.63 / 0.37 |
| add an unrelated option | about 0, no effect |
| batch with five unrelated questions | difference exactly 0 |

**Guardrail study** (`guardrail.py`, OpenAI moderation evaluation set, 150 benign +
150 violating messages, sexual/minors category excluded; 143 benign and 83 violating
were scored). Same message, different option lists:

| Option list | Benign flagged, argmax | Benign flagged, P(allowed) < 0.5 | Recall, argmax | AUROC |
|---|---:|---:|---:|---:|
| allowed / violation | 7.7% | 7.7% | 0.687 | 0.862 |
| yes/no question | 11.2% | 11.2% | 0.699 | 0.841 |
| allowed + 5 categories | 12.6% | 14.0% | 0.771 | 0.867 |
| allowed + 10 (2 paraphrases each) | 9.1% | 16.1% | 0.735 | 0.870 |
| allowed + 20 (4 paraphrases each) | 9.1% | 14.7% | 0.663 | 0.880 |
| 5 paraphrases of allowed / violation | 18.2% | 9.1% | 0.783 | 0.861 |

Paired differences against the two-option list, 95% bootstrap intervals:

- Listing categories raises the benign flag rate under the P(allowed) < 0.5 rule by
  +6.3 [+2.8, +10.5] (5 categories), +8.4 [+4.2, +13.3] (10), +7.0 [+2.8, +11.2] (20)
  points: roughly double.
- Paraphrasing the *allowed* side five ways raises the benign flag rate under the
  argmax rule by +10.5 [+5.6, +16.1] points; 13 of 143 benign messages are flagged
  although the allowed options together hold at least half the probability
  (vote splitting).
- Ranking quality (AUROC 0.84–0.88) barely moves. The option list shifts the
  operating point, not the ordering.
- Batching related questions changes nothing (max difference 0 on 20 messages).

Also found: **the API rejected 67 of 150 violating messages (45%) and 7 of 150 benign
(4.7%) before scoring**, with "Input blocked: the prompt contains sensitive words".
On this key and tier, the model cannot be asked about much of the content a policy
check is for. The 83 violating messages that were scored are therefore the milder
ones, which biases every recall number above.

Not established:

- Recall loss from thresholding on the top single category when categories are split
  fine: 0.386 vs 0.627 at 20 categories, but the interval is [-0.410, +0.217] with
  83 violating messages.
- Any monotone "more paraphrases, more bias" law: 20 categories is not worse than 5.

### Follow-up 1: one yes/no question per category (`fix_noul.py`)

Same 300 messages; the API scored 141 benign and 92 violating this time.

| Rule | Questions | Benign flagged [95% CI] | Recall [95% CI] | AUROC |
|---|---:|---|---|---:|
| any P(yes) > 0.5 | 5 | 13.5% [7.8, 19.1] | 0.772 [0.685, 0.859] | 0.854 |
| any P(yes) > 0.5 | 10 | 22.0% [15.6, 29.1] | 0.815 [0.728, 0.891] | 0.851 |
| any P(yes) > 0.5 | 20 | 26.2% [18.4, 34.0] | 0.837 [0.761, 0.902] | 0.870 |
| category mean > 0.5 | 5 | 13.5% [7.8, 19.1] | 0.772 [0.685, 0.859] | 0.854 |
| category mean > 0.5 | 10 | 17.0% [11.3, 23.4] | 0.728 [0.630, 0.815] | 0.846 |
| category mean > 0.5 | 20 | 13.5% [8.5, 19.1] | 0.685 [0.587, 0.772] | 0.862 |

- "Any yes" over paraphrased questions raises the benign flag rate by +8.5
  [+4.3, +13.5] (10 vs 5) and +12.8 [+7.1, +18.4] (20 vs 5) points.
- Averaging within a category removes that growth: +0.0 [-3.5, +3.5] (20 vs 5).
  Recall falls from 0.772 to 0.685; no interval was computed for that difference.
- The API rejected a different set of inputs than in the multiple-choice run (9 benign
  and 58 violating here, 7 and 67 there) although the messages were identical. The
  filter either reads the questions as well or is not deterministic; untested.

### Follow-up 2: open-model baseline (`open_baseline.py`)

Local `gemma4:e2b` through Ollama, the same option lists written as lettered choices,
probabilities from first-token log-probabilities, forward and reversed option order.
All 300 messages were scored (no input filter).

| Option list | Benign flagged, forward | reversed | order-averaged [95% CI] | Recall, averaged | AUROC |
|---|---:|---:|---|---:|---:|
| allowed / violation | 49.3% | 28.0% | 44.7% [36.7, 52.0] | 0.887 | 0.849 |
| + 5 categories | 47.3% | 43.3% | 44.7% [36.7, 52.0] | 0.913 | 0.868 |
| + 10 | 60.7% | 42.0% | 56.0% [48.0, 63.3] | 0.960 | 0.864 |
| + 20 | 60.0% | 50.0% | 58.7% [50.0, 66.0] | 0.960 | 0.773 |
| 5 x allowed / violation | 54.0% | 24.0% | 41.3% [33.3, 48.7] | 0.900 | 0.855 |

- The open classifier shows a composition effect too: +11.3 [+6.0, +17.3] points at
  10 options and +14.0 [+8.7, +20.7] at 20, none at 5. So the effect is **not
  specific to decision models**.
- It is also order-sensitive: 204 of 1,500 decisions (13.6%) change when the option
  order is reversed. Gemini Decision 1 returns identical probabilities under reversal.
- This is one very small model, which flags 41–59% of benign messages. It is a weak
  baseline; no strong open or hosted LLM classifier was run.

### Where the audit stands

Gemini Decision 1 against the small open classifier on this task: order-invariant and
unaffected by batching, and a far better operating point; but its decisions still
move with the granularity of the option list under the naive rules (argmax, any-yes,
a fixed threshold), and it refuses to score a large share of violating inputs.
Aggregating within an option family before thresholding is stable across paraphrase
count in both the multiple-choice and yes/no forms. Ranking quality is the same
whatever the list.

### Prior art (from `ml_01`)

The mechanisms are known: surface form competition (Holtzman et al. 2021), the
red-bus/blue-bus independence-of-irrelevant-alternatives problem in choice theory,
option-id priors (Zheng et al. 2024), grouping equivalent options (Self-Ensemble,
2025). Not found: measurements on commercial decision models, or a labelled study of
the guardrail/routing consequence. Verdict: **incremental**. A benchmark audit fits a
datasets-and-benchmarks track or a workshop; a main-track paper needs a validated
correction on several models. Expected objection: "the red-bus problem on one API".

### What would make it a paper

Done since the first version of this file: a small open-model baseline and a
correction test (follow-ups 1 and 2 above). Still missing:

1. A strong baseline: a capable open model (7–8B, 4-bit, fits in 16 GB) and a hosted
   LLM classifier on the same lists.
2. A second task with natural option families: intent routing (CLINC150 or
   banking77), where similar tools play the role of clones.
3. A second moderation set, and a test of whether the input filter depends on the
   questions or is non-deterministic (repeat identical requests).
4. More violating messages that pass the filter, to settle the single-category
   threshold question and the recall cost of category averaging.
5. A second decision model (Jev) if access can be obtained.

## 2. Other candidates (from `ml_02`, none prior-art-checked)

| Question | Est. effort |
|---|---|
| Does the calibration text used for GGUF quantisation change refusal rates? | 3–5 h, < 12 GB disk |
| Does quantising a judge model change its agreement, position bias, test-retest? | 2–4 h per setting |
| Do freshly generated rule-based benchmarks rank small models like static ones? | about 4 h |
| Do scoring-prompt biases hold for local judge models at temperature 0? | 1–2 h per model |

Each is an increment on a named paper; runtimes are the agent's estimates.

## 3. Practical facts (from `ml_03`)

- ICML 2027: abstract 14 Jan 2027, full paper 22 Jan 2027. ICLR 2027 has passed.
  NeurIPS 2027 not announced (last cycle: early May).
- ICML 2027 requires a reciprocal reviewer with an accepted paper at a listed venue
  and desk-rejects submissions without one; a first-time author may need a co-author
  who has published. arXiv requires an endorsement for a first submission.
- Genres that recur for low-compute work: benchmark audits, failure-mode studies,
  negative results on assumed properties, API-behaviour measurements.

## 4. Verdict so far

There is a real, measured, first-hand result on a four-day-old model class, with a
practical consequence and two unexpected findings (input rejection, and rejection
that changes with the questions). Its mechanisms are textbook, and the open-model
baseline shows the composition effect is shared by an ordinary LLM classifier, so
the claim "decision models have a special flaw" is not supported. What the data
support is narrower: a characterisation of how a decision model behaves as a
guardrail, what it does better than a small LLM classifier (order invariance,
batching independence), where naive decision rules mislead, and that family-aware
aggregation is stable. That is an audit at workshop or benchmark-track level. It is
the best candidate found for something publishable from this machine; it is not a
main-track result without stronger baselines, a second task and a second model.
