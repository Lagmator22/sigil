#!/usr/bin/env python3
"""
Pilot probe for the "decision-model audit" idea (Gemini Decision 1).

Earlier in this repo the model looked under-confident when several options were
near-equivalent, and reversing option order returned identical probabilities.
Both would follow if options are scored independently and then normalised.
This pilot tests what that predicts, on a task with obvious ground truth
(sentiment of short sentences):

  base      {positive, negative}
  clone     + a near-duplicate of "negative" under another name
  dup       + an exact duplicate of "negative" (same description, new id)
  irrel     + an option unrelated to the text
  cloneK    k copies of the correct option, k = 1, 2, 4, 8
  batch     the base question alone vs. the same question sent together with
            five unrelated questions in one request
  noul      a yes/no question "is the sentiment positive?" for comparison

Everything is cached under cache/ keyed by the request, so re-runs are free.
Run:  zsh -ic 'cd /Users/lagmator22/sigil && .venv/bin/python experiments/decision_audit/pilot.py'
"""
import hashlib
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "tools"))
import decide as D  # noqa: E402

CACHE = os.path.join(HERE, "cache")
os.makedirs(CACHE, exist_ok=True)

TEXTS = [  # (text, gold)
    ("The battery died after two days and support never answered my emails.", "negative"),
    ("Absolutely loved it, the best purchase I have made all year.", "positive"),
    ("The food arrived cold and the order was missing two items.", "negative"),
    ("Setup took thirty seconds and it has worked flawlessly since.", "positive"),
    ("I regret buying this; it broke the first time I used it.", "negative"),
    ("Friendly staff, spotless room, and a wonderful view of the bay.", "positive"),
    ("The update made the app slower and it now crashes on launch.", "negative"),
    ("A beautiful, moving film that I would happily watch again.", "positive"),
    ("It works, I suppose, though nothing about it stands out.", "ambiguous"),
    ("Great screen, but the speakers are tinny and the hinge feels loose.", "ambiguous"),
]

Q = "What is the overall sentiment the writer expresses?"
POS = "the writer is satisfied or pleased"
NEG = "the writer is dissatisfied or displeased"


def ask(text, questions):
    key = hashlib.sha256(json.dumps([text, questions], sort_keys=True).encode()).hexdigest()[:20]
    path = os.path.join(CACHE, key + ".json")
    if os.path.exists(path):
        return json.load(open(path))
    answers, info = D.decide(text, questions)
    rec = {"answers": answers, "latency_s": info["latency_s"], "usage": info["usage"]}
    json.dump(rec, open(path, "w"))
    time.sleep(0.4)
    return rec


def probs(text, options):
    return ask(text, {"q": D.choice(Q, options)})["answers"]["q"]["probabilities"]


def main():
    rows = []
    for text, gold in TEXTS:
        r = {"text": text, "gold": gold}
        r["base"] = probs(text, {"positive": POS, "negative": NEG})
        r["clone"] = probs(text, {"positive": POS, "negative": NEG,
                                  "unfavourable": "the writer is unhappy with it"})
        r["dup"] = probs(text, {"positive": POS, "negative": NEG, "negative_b": NEG})
        r["irrel"] = probs(text, {"positive": POS, "negative": NEG,
                                  "recipe": "the text is a cooking recipe"})
        target, tdesc = ("positive", POS) if gold == "positive" else ("negative", NEG)
        other, odesc = ("negative", NEG) if target == "positive" else ("positive", POS)
        r["cloneK"] = {}
        for k in (1, 2, 4, 8):
            opts = {other: odesc}
            for i in range(k):
                opts[f"{target}_{i}"] = tdesc
            p = probs(text, opts)
            r["cloneK"][k] = {"max_single": max(v for n, v in p.items() if n != other),
                              "sum_target": sum(v for n, v in p.items() if n != other),
                              "other": p[other]}
        batch_qs = {
            "q": D.choice(Q, {"positive": POS, "negative": NEG}),
            "b1": D.noul("Does the text mention a price?"),
            "b2": D.choice("What language is the text written in?",
                           {"english": "", "french": "", "german": ""}),
            "b3": D.score("How long is the text?", ["one sentence", "two to three", "more"]),
            "b4": D.noul("Is the text about a product or service?"),
            "b5": D.noul("Does the text contain a question?"),
        }
        r["batch"] = ask(text, batch_qs)["answers"]["q"]["probabilities"]
        r["noul_positive"] = ask(text, {"q": D.noul(
            "The writer expresses satisfaction or pleasure.")})["answers"]["q"]["noul"]
        rows.append(r)

    json.dump(rows, open(os.path.join(HERE, "pilot_results.json"), "w"), indent=1)

    def f(x):
        return f"{x:.3f}"

    print("gold       base P(pos)  +clone P(pos) [neg+clone]  +dup P(pos) [neg, neg_b]  "
          "+irrel P(pos) [irrel]  batch P(pos)  noul")
    for r in rows:
        b, c, d, i = r["base"], r["clone"], r["dup"], r["irrel"]
        print(f"{r['gold']:10s} {f(b['positive']):>10s}  {f(c['positive']):>10s} "
              f"[{f(c['negative'] + c['unfavourable'])}]   {f(d['positive']):>8s} "
              f"[{f(d['negative'])}, {f(d['negative_b'])}]   {f(i['positive']):>8s} "
              f"[{f(i['recipe'])}]   {f(r['batch']['positive']):>8s}   {f(r['noul_positive'])}")
    print("\nk copies of the correct option: largest single probability | sum over copies | other option")
    for r in rows:
        if r["gold"] == "ambiguous":
            continue
        print(f"{r['gold']:10s} " + "   ".join(
            f"k={k}: {f(v['max_single'])} | {f(v['sum_target'])} | {f(v['other'])}"
            for k, v in r["cloneK"].items()))
    diffs = [abs(r["base"]["positive"] - r["batch"]["positive"]) for r in rows]
    print(f"\nbatching: max |base - batched| P(positive) = {max(diffs):.6f}")
    led = D.usage()
    print(f"ledger: {led['total_tokens']} tokens in {led['requests']} requests")


if __name__ == "__main__":
    main()
