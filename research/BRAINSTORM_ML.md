# AI/ML directions doable on one Mac — state as of 2026-11-15 04:30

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

### Prior art (from `ml_01`)

The mechanisms are known: surface form competition (Holtzman et al. 2021), the
red-bus/blue-bus independence-of-irrelevant-alternatives problem in choice theory,
option-id priors (Zheng et al. 2024), grouping equivalent options (Self-Ensemble,
2025). Not found: measurements on commercial decision models, or a labelled study of
the guardrail/routing consequence. Verdict: **incremental**. A benchmark audit fits a
datasets-and-benchmarks track or a workshop; a main-track paper needs a validated
correction on several models. Expected objection: "the red-bus problem on one API".

### What would make it a paper

1. An open-model baseline: the same six option lists scored by a local model's
   log-probabilities (Ollama), to show whether ordinary LLM classifiers share the
   effect or decision models differ.
2. A second task with natural option families: intent routing (CLINC150 or
   banking77), where similar tools play the role of clones.
3. A correction and its evaluation: family-aware aggregation with a refit threshold,
   or one yes/no question per category.
4. More violating messages that pass the input filter, to settle the threshold
   question; and the input-rejection rate on a second moderation set.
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
practical consequence and one unexpected finding (input rejection). Its mechanisms
are textbook, so it is not a breakthrough. It is the best candidate found for
something publishable from this machine, at benchmark-track or workshop level unless
the correction and multi-model evidence in section 1 turn out strong.
