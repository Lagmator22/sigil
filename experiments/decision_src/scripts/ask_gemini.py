#!/usr/bin/env python3
"""Ask Gemini Decision 1. Needs GEMINI_API_KEY (run via zsh -ic). Cached by hash of full request.
usage: ask_gemini.py C0|C1|C2|C0rev [kernel ...]"""
import concurrent.futures as cf
import json
import os
import random
import sys
import time

root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, f"{root}/scripts")
sys.path.insert(0, f"{root}/../../tools")
from prompts import *  # noqa: F403, E402
import decide as D  # noqa: E402

cond = sys.argv[1]
ks = sys.argv[2:] or KS
cdir = f"{root}/cache/gemini"
os.makedirs(cdir, exist_ok=True)

_GT_SUM = None
if cond == "C2":
    import gt_summary
    _GT_SUM = gt_summary.load()


def examples_for(k):
    others = [o for o in KS if meta[o]["family"] != meta[k]["family"]]
    rng = random.Random(k)
    ex = rng.sample(others, 8)
    out = []
    for o in ex:
        s = _GT_SUM[o]
        out.append("```c\n" + meta[o]["source"].strip() + "\n```\nMeasured: " + s["text"])
    return out


def ask_one(k):
    ex = examples_for(k) if cond == "C2" else None
    inp = base_input(k, "C1" if cond == "C1" else "C0", ex)
    q = questions(rev=(cond == "C0rev"))
    body = {"model": D.MODEL, "input": inp, "questions": q}
    h = req_hash(body)
    p = f"{cdir}/{cond}_{k}_{h}.json"
    if os.path.exists(p):
        return f"{cond} {k} (cached)"
    for attempt in range(8):
        try:
            ans, info = D.decide(inp, q)
            break
        except RuntimeError as e:
            if "429" in str(e) or "503" in str(e):
                time.sleep(min(60, 5 * 2 ** attempt))
                continue
            raise
    else:
        raise RuntimeError(f"failed after retries for {cond} {k}")
    with open(p, "w") as f:
        json.dump({"cond": cond, "kernel": k, "answers": ans, "info": info, "input_chars": len(inp)}, f)
    return f"{cond} {k} {info['usage']} {info['latency_s']:.2f}s"


with cf.ThreadPoolExecutor(4) as pool:
    for msg in pool.map(ask_one, ks):
        print(msg, flush=True)
