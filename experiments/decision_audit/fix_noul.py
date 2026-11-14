#!/usr/bin/env python3
"""
Candidate correction for the composition effect: ask one yes/no question per
category instead of one multiple-choice question over a list.

guardrail.py showed that the multiple-choice probabilities depend on how many
options sit on each side. Yes/no questions are scored independently (batching
has zero effect), so no option competes with another. But a guardrail that
flags when ANY category says yes has its own composition effect: more
categories give more chances to cross the threshold. This script measures it
with 5, 10 and 20 yes/no questions (the same paraphrases as guardrail.py),
using two rules: any P(yes) > 0.5, and the mean P(yes) within each category
(so paraphrases of one category are averaged, not counted separately).

Run:  zsh -ic 'cd /Users/lagmator22/sigil && .venv/bin/python -I experiments/decision_audit/fix_noul.py'
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import guardrail as G  # noqa: E402

D = G.D


def questions():
    qs = {}
    for cat, descs in G.CATS.items():
        for i, d in enumerate(descs):
            qs[f"{cat}_{i}"] = D.noul(f"The message contains {d}.")
    return qs


def main():
    items, _, _ = G.load()
    qs = questions()
    recs, blocked = [], [0, 0]
    for i, (text, y) in enumerate(items):
        r = G.ask(text, qs)
        if len(r["answers"]) != len(qs):
            blocked[y] += 1
            continue
        p = {k: v["noul"] for k, v in r["answers"].items()}
        s = {}
        for n in (1, 2, 4):                      # paraphrases used per category: 5, 10, 20 questions
            per_cat = {c: [p[f"{c}_{j}"] for j in range(n)] for c in G.CATS}
            s[f"any{5 * n}"] = max(max(v) for v in per_cat.values())
            s[f"mean{5 * n}"] = max(sum(v) / len(v) for v in per_cat.values())
        recs.append({"y": y, "s": s})
        if (i + 1) % 50 == 0:
            print(f"  {i + 1}/{len(items)} asked", flush=True)
    json.dump(recs, open(os.path.join(HERE, "fix_noul_results.json"), "w"))
    ben = [r for r in recs if r["y"] == 0]
    vio = [r for r in recs if r["y"] == 1]
    print(f"scored {len(ben)} benign + {len(vio)} violating; rejected by the API: "
          f"{blocked[0]} benign, {blocked[1]} violating")

    def flag(rows, k):
        return sum(r["s"][k] > 0.5 for r in rows) / len(rows)

    print("\nrule                                   benign flagged [95% CI]     recall [95% CI]        AUROC")
    names = {"any": "any P(yes) > 0.5", "mean": "category-mean P(yes) > 0.5"}
    for kind in ("any", "mean"):
        for n in (5, 10, 20):
            k = f"{kind}{n}"
            lo, hi = G.boot(lambda d: flag(d, k), ben)
            lo2, hi2 = G.boot(lambda d: flag(d, k), vio)
            au = G.auroc([r["s"][k] for r in recs], [r["y"] for r in recs])
            print(f"{names[kind]:27s} {n:2d} questions   {flag(ben, k):.3f} [{lo:.3f}, {hi:.3f}]       "
                  f"{flag(vio, k):.3f} [{lo2:.3f}, {hi2:.3f}]   {au:.3f}")
    print("\npaired differences in benign flag rate, 95% bootstrap interval:")
    for a, b in (("any10", "any5"), ("any20", "any5"), ("mean10", "mean5"), ("mean20", "mean5")):
        d = lambda rows: flag(rows, a) - flag(rows, b)
        lo, hi = G.boot(d, ben)
        print(f"  {a} - {b}: {d(ben):+.3f} [{lo:+.3f}, {hi:+.3f}]")
    led = D.usage()
    print(f"\nledger: {led['total_tokens']} tokens in {led['requests']} requests")


if __name__ == "__main__":
    main()
