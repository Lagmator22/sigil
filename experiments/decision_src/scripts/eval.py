#!/usr/bin/env python3
"""Evaluate models against measured ground truth. Reads results/gt.json (python gt.py), results/sweep_*.json
and cached model responses. Writes results/eval{SUF2}.json and prints markdown tables (RESULTS_tables.md)."""
import glob, json, math, os, re, sys
import numpy as np
from scipy.stats import rankdata
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, f"{root}/scripts")
import gt
from variants import *
g = json.load(open(f"{root}/results/gt{gt.SUF}.json")); DROP = [x for x in os.environ.get("DROP", "").split(",") if x]
KS = [k for k in sorted(g["kernels"]) if k not in DROP]; NK = len(KS)
SUF2 = gt.SUF + ("_drop" + "".join(DROP) if DROP else "")
TAU = g["noise"]["two_sigma"]                      # noise threshold (log units)
RNG = np.random.default_rng(12345); NB = 4000
ids, ts = gt.sweeps(); cts = [gt.clustered(t) for t in ts]
T = {k: {v: g["kernels"][k]["times"][v] for v in ALL} for k in KS}   # geomean over sweeps of clustered min-times
OPTS = {"A": gt.A_IDS, "B": gt.B_IDS}; DEF = {"A": "O2", "B": "default"}
def tv(k, o): return T[k][gt.vname(o)]
def val(k, o): return gt.valid(k, o)
def lsp(k, o, ref="O2"):  # log speedup of option o vs reference variant (invalid -> fallback to default => 0 vs O2)
    if not val(k, o): o = "O2"
    return math.log(T[k][ref] / tv(k, o))
def best(k, sp): return min([o for o in OPTS[sp] if val(k, o)], key=lambda o: tv(k, o))
def tied(k, sp):
    b = tv(k, best(k, sp)); return {o for o in OPTS[sp] if val(k, o) and tv(k, o) <= b * math.exp(TAU)}
def gm(xs): return math.exp(np.mean(xs))
def boot(xs):  # CI of geomean from per-function log values
    xs = np.asarray(xs); idx = RNG.integers(0, len(xs), (NB, len(xs))); m = xs[idx].mean(1)
    return math.exp(np.percentile(m, 2.5)), math.exp(np.percentile(m, 97.5))
def fmt(xs): lo, hi = boot(xs); return f"{gm(xs):.3f} [{lo:.3f}, {hi:.3f}]"

# honest oracle: choose best option on sweep i, score on sweep j != i
def honest_oracle_log(k, sp):
    vals = []
    for i in range(len(cts)):
        o = min([o for o in OPTS[sp] if val(k, o)], key=lambda o: cts[i][k][gt.vname(o)])
        for j in range(len(cts)):
            if j != i: vals.append(math.log(cts[j][k]["O2"] / cts[j][k][gt.vname(o)]))
    return float(np.mean(vals))

# ------------------------------------------------------------------ predictions
def load_gemini(cond):
    out = {}
    for k in KS:
        f = sorted(glob.glob(f"{root}/cache/gemini/{cond}_{k}_*.json"), key=os.path.getmtime)
        if f: out[k] = json.load(open(f[-1]))
    return out
def load_haiku(sp):
    out = {}
    for k in KS:
        f = sorted(glob.glob(f"{root}/cache/haiku/C0{sp}_{k}_*.json"), key=os.path.getmtime)
        if not f: continue
        d = json.load(open(f[-1])); ch, conf = None, None
        m = re.search(r"\{.*?\}", d["raw"], re.S)
        try:
            j = json.loads(m.group(0)); ch = j.get("choice"); conf = float(j.get("confidence", 50)) / 100
        except Exception: pass
        out[k] = {"choice": ch, "conf": conf, "lat": d["latency_s"], "ok": ch in OPTS[sp]}
    return out
def load_gemma():
    out = {}
    for k in KS:
        f = glob.glob(f"{root}/cache/gemma4_e2b/C0_{k}_*.json")
        if f: out[k] = json.load(open(f[0]))
    return out

PRED = {}   # name -> space -> k -> dict(choice, conf, probs)
NOUL = {}   # name -> qn -> k -> p
COST = {}
for c in ("C0", "C1", "C2", "C0rev"):
    G = load_gemini(c)
    if len(G) < NK: continue
    nm = f"gemini_{c}"; PRED[nm] = {}; NOUL[nm] = {q: {} for q in ("n_o3", "n_vec", "n_il4", "n_u4")}
    for sp in "AB":
        PRED[nm][sp] = {k: {"choice": G[k]["answers"][sp]["choice"], "conf": max(G[k]["answers"][sp]["probabilities"].values()),
                           "probs": G[k]["answers"][sp]["probabilities"]} for k in KS}
    for q in NOUL[nm]:
        for k in KS: NOUL[nm][q][k] = G[k]["answers"][q]["noul"]
    COST[nm] = {"requests": NK, "tokens": sum(G[k]["info"]["usage"].get("total_tokens", 0) for k in KS),
                "latency_mean_s": float(np.mean([G[k]["info"]["latency_s"] for k in KS])), "questions_per_request": 6}
Hh = {sp: load_haiku(sp) for sp in "AB"}
if all(len(Hh[sp]) == NK for sp in "AB"):
    PRED["haiku_C0"] = {sp: {k: {"choice": Hh[sp][k]["choice"] if Hh[sp][k]["ok"] else DEF[sp], "conf": Hh[sp][k]["conf"] if Hh[sp][k]["ok"] else None, "probs": None}
                             for k in KS} for sp in "AB"}
    COST["haiku_C0"] = {"requests": 2 * NK, "tokens": None, "latency_mean_s": float(np.mean([Hh[sp][k]["lat"] for sp in "AB" for k in KS])),
                        "unparsable": sum(1 for sp in "AB" for k in KS if not Hh[sp][k]["ok"])}
Gm = load_gemma()
if len(Gm) == NK:
    PRED["gemma4_e2b_C0"] = {sp: {k: {"choice": Gm[k]["answers"][sp]["choice"], "conf": None, "probs": None} for k in KS} for sp in "AB"}
    NOUL["gemma4_e2b_C0"] = {q: {k: Gm[k]["answers"][q]["noul"] for k in KS} for q in ("n_o3", "n_vec", "n_il4", "n_u4")}
    COST["gemma4_e2b_C0"] = {"requests": NK, "tokens": None, "latency_mean_s": float(np.mean([Gm[k]["latency_s"] for k in KS]))}

# ------------------------------------------------------------------ policies
def pol_stats(choice, sp):  # choice: k -> option
    l2 = [lsp(k, choice[k]) for k in KS]; l3 = [lsp(k, choice[k], "O3") for k in KS]
    inv = sum(1 for k in KS if not val(k, choice[k]))
    acc = np.mean([choice[k] in tied(k, sp) and val(k, choice[k]) for k in KS])
    regret = [math.log(tv(k, choice[k] if val(k, choice[k]) else "O2") / tv(k, best(k, sp))) for k in KS]
    slow = sum(1 for x in l2 if x < -TAU); fast = sum(1 for x in l2 if x > TAU)
    return {"gm_vs_O2": fmt(l2), "gm_vs_O3": fmt(l3), "gm_o2": gm(l2), "lo_o2": boot(l2)[0], "hi_o2": boot(l2)[1], "top1_tied": float(acc),
            "mean_regret_pct": (gm(regret) - 1) * 100, "slower_than_O2": slow, "faster_than_O2": fast, "worst_vs_O2": math.exp(min(l2)),
            "invalid_picks": inv, "l2": l2}
POL = {"A": {}, "B": {}}
for sp in "AB":
    POL[sp]["always O2 (default)"] = pol_stats({k: DEF[sp] for k in KS}, sp)
    if sp == "A": POL[sp]["always O3"] = pol_stats({k: "O3" for k in KS}, sp)
    # best single fixed option in hindsight (in-sample) and leave-one-out
    sc = {o: sum(lsp(k, o) for k in KS) for o in OPTS[sp]}
    bo = max(sc, key=sc.get); POL[sp][f"best fixed in hindsight ({bo}; in-sample)"] = pol_stats({k: bo for k in KS}, sp)
    loo = {}
    for k in KS:
        sc2 = {o: sum(lsp(j, o) for j in KS if j != k) for o in OPTS[sp]}; loo[k] = max(sc2, key=sc2.get)
    POL[sp]["best fixed, leave-one-out"] = pol_stats(loo, sp)
    # uniform random: expected log speedup over valid options
    rl = [np.mean([lsp(k, o) for o in OPTS[sp] if val(k, o)]) for k in KS]
    POL[sp]["uniform random (expected)"] = {"gm_vs_O2": fmt(rl), "gm_o2": gm(rl), "lo_o2": boot(rl)[0], "hi_o2": boot(rl)[1], "l2": rl}
    rl3 = [np.mean([lsp(k, o, "O3") for o in OPTS[sp] if val(k, o)]) for k in KS]; POL[sp]["uniform random (expected)"]["gm_vs_O3"] = fmt(rl3)
    ol = [max(lsp(k, o) for o in OPTS[sp] if val(k, o)) for k in KS]; ol3 = [max(lsp(k, o, "O3") for o in OPTS[sp] if val(k, o)) for k in KS]
    POL[sp]["oracle, in-sample (optimistic)"] = {"gm_vs_O2": fmt(ol), "gm_vs_O3": fmt(ol3), "gm_o2": gm(ol), "l2": ol}
    ho = [honest_oracle_log(k, sp) for k in KS]
    POL[sp]["oracle, cross-sweep (honest)"] = {"gm_vs_O2": fmt(ho), "gm_o2": gm(ho), "lo_o2": boot(ho)[0], "hi_o2": boot(ho)[1], "l2": ho}
    for nm in PRED:
        POL[sp][nm] = pol_stats({k: PRED[nm][sp][k]["choice"] for k in KS}, sp)
# LOO confidence-thresholding
THR = {}
for nm in PRED:
    for sp in "AB":
        P = PRED[nm][sp]
        if any(P[k]["conf"] is None for k in KS): continue
        chosen = []
        for k in KS:
            others = [j for j in KS if j != k]; cands = sorted({P[j]["conf"] for j in others}) + [2.0]
            def val_th(th): return np.mean([lsp(j, P[j]["choice"]) if P[j]["conf"] >= th else 0.0 for j in others])
            th = max(cands, key=lambda t: (val_th(t), t))  # ties -> higher threshold (more conservative)
            chosen.append(lsp(k, P[k]["choice"]) if P[k]["conf"] >= th else 0.0)
        THR[(nm, sp)] = {"gm_vs_O2": fmt(chosen), "gm_o2": gm(chosen), "lo": boot(chosen)[0], "hi": boot(chosen)[1], "frac_fallback": float(np.mean([c == 0.0 for c in chosen]))}

# ------------------------------------------------------------------ calibration (choice)
def calib_choice(nm, sp):
    P = PRED[nm][sp]
    if any(P[k]["conf"] is None for k in KS): return None
    rows = [(P[k]["conf"], int(P[k]["choice"] in tied(k, sp) and val(k, P[k]["choice"]))) for k in KS]
    bins = [(0, .2), (.2, .4), (.4, .6), (.6, .8), (.8, 1.0001)]; tab = []; ece = 0
    for lo, hi in bins:
        sub = [r for r in rows if lo <= r[0] < hi]
        if sub:
            mp, my = np.mean([r[0] for r in sub]), np.mean([r[1] for r in sub]); ece += len(sub) / NK * abs(mp - my)
            tab.append((f"[{lo:.1f},{min(hi,1):.1f})", len(sub), mp, my))
        else: tab.append((f"[{lo:.1f},{min(hi,1):.1f})", 0, None, None))
    out = {"ece": ece, "bins": tab, "mean_conf": float(np.mean([r[0] for r in rows])), "acc": float(np.mean([r[1] for r in rows])),
           "brier": float(np.mean([(r[0] - r[1]) ** 2 for r in rows]))}
    if P[KS[0]]["probs"]:
        mass = [sum(p for o, p in P[k]["probs"].items() if o in tied(k, sp)) for k in KS]
        out["mean_prob_mass_on_tied_set"] = float(np.mean(mass))
        # does confidence rank correct vs wrong? AUC
        y = np.array([r[1] for r in rows]); s = np.array([r[0] for r in rows])
        out["auc_conf_vs_correct"] = auc(s, y)
    return out
def auc(s, y):
    y = np.asarray(y); s = np.asarray(s)
    if y.sum() == 0 or y.sum() == len(y): return None
    r = rankdata(s); return float((r[y == 1].sum() - y.sum() * (y.sum() + 1) / 2) / (y.sum() * (len(y) - y.sum())))

# ------------------------------------------------------------------ yes/no
def noul_eval(nm):
    res = {}
    for q in ("n_o3", "n_vec", "n_il4", "n_u4"):
        p, y = [], []
        for k in KS:
            d = g["kernels"][k]["noul"][q]
            if d["valid"] and d["sig"]: p.append(NOUL[nm][q][k]); y.append(d["y"])
        y = np.array(y); p = np.array(p)
        if len(y) == 0: continue
        maj = max(y.mean(), 1 - y.mean())
        res[q] = {"n": len(y), "pos_rate": float(y.mean()), "acc": float(np.mean((p >= .5) == (y == 1))), "majority_acc": float(maj),
                  "auc": auc(p, y), "brier": float(np.mean((p - y) ** 2)), "brier_base": float(np.mean((y.mean() - y) ** 2))}
    return res

# ------------------------------------------------------------------ output
def main():
    L = []
    nsame, nr2r = g["noise"]["same"], g["noise"]["r2r"]
    L += ["## Noise floor", f"- sweeps used: {g['sweeps']} (rounds: " + ", ".join(str(json.load(open(f'{root}/results/sweep_{i}.json'))['rounds']) for i in g['sweeps']) + ")",
          f"- identical binary vs itself (O2 vs O2dup, O3 vs O3dup, per sweep, n={nsame['n']}): std of log-ratio {nsame['std']:.4f}, median |.| {nsame['med_abs']:.4f}, max |.| {nsame['max_abs']:.4f}",
          f"- run-to-run (same variant, sweep 1 vs 2, n={nr2r['n']}): std {nr2r['std']:.4f}, median |.| {nr2r['med_abs']:.4f}, max |.| {nr2r['max_abs']:.4f}",
          f"- tie threshold used everywhere: 2 x max(std_same, std_r2r) = {TAU:.4f} in log units = {100*(math.exp(TAU)-1):.2f}%", ""]
    L += ["## Oracle headroom (per-function best of valid variants)", "| space | oracle | gm vs -O2 [95% CI] | gm vs -O3 [95% CI] | #functions with best > O2 by more than the tie threshold |", "|---|---|---|---|---|"]
    for sp in "AB":
        for nme in ("oracle, in-sample (optimistic)", "oracle, cross-sweep (honest)"):
            d = POL[sp][nme]; n_sig = sum(1 for x in d["l2"] if x > TAU)
            L.append(f"| {sp} | {nme} | {d['gm_vs_O2']} | {d.get('gm_vs_O3','n/a')} | {n_sig}/{NK} |")
    for sp in "AB":
        l = POL[sp]["oracle, in-sample (optimistic)"]["l2"]; s = np.exp(l)
        L.append(f"\nSpace {sp} in-sample oracle speedup over -O2 distribution: min {s.min():.3f}, p25 {np.percentile(s,25):.3f}, median {np.median(s):.3f}, p75 {np.percentile(s,75):.3f}, p90 {np.percentile(s,90):.3f}, max {s.max():.3f}")
    # -O3 vs -O2
    r = [math.log(T[k]["O2"] / T[k]["O3"]) for k in KS]
    L.append(f"\n-O3 vs -O2 over functions: gm speedup of O3 {fmt(r)}; faster by >tau on {sum(1 for x in r if x>TAU)}, slower by >tau on {sum(1 for x in r if x<-TAU)}, same machine code on {sum(1 for k in KS if g['kernels'][k]['t_O2']==g['kernels'][k]['t_O3'])}")
    # LLVM default choice
    meta = json.load(open(f"{root}/results/meta.json")); from collections import Counter
    for o in ("O2", "O3"):
        c = Counter((meta[k]["variants"][o]["width"], meta[k]["variants"][o]["interleave"]) for k in KS)
        L.append(f"\nLLVM default hot-loop choice at -{o} (width, interleave) -> #functions (None = not vectorised/no remark): " + ", ".join(f"{a}:{b}" for a, b in sorted(c.items(), key=lambda x: -x[1])))
    nv = sum(1 for k in KS if meta[k]["variants"]["O2"]["width"] is None)
    hon = sum(1 for k in KS for v in meta[k]["variants"] if v.startswith("vec") and meta[k]["variants"][v]["honoured"]); tot = sum(1 for k in KS for v in meta[k]["variants"] if v.startswith("vec"))
    L.append(f"Vector pragmas honoured (remark matches requested W/I and code differs from -O2): {hon}/{tot}. Variants excluded for changing output: " + str({k: meta[k]["excluded"] for k in KS if meta[k]["excluded"]}))
    L.append(f"LLVM default (-O2/default) is within the tied-best set for A on {sum(1 for k in KS if 'O2' in tied(k,'A'))}/{NK} functions, for B on {sum(1 for k in KS if 'default' in tied(k,'B'))}/{NK}.")
    for sp in "AB":
        L += ["", f"## Space {sp}: policies (geomean speedup, 95% bootstrap CI over {NK} functions; >1 = faster)",
              "| policy | vs -O2 | vs -O3 | top-1 in tied-best | mean regret vs best | #slower than O2 (>tau) | #faster (>tau) | worst vs O2 | invalid picks |", "|---|---|---|---|---|---|---|---|---|"]
        for nme, d in POL[sp].items():
            if "top1_tied" in d:
                L.append(f"| {nme} | {d['gm_vs_O2']} | {d['gm_vs_O3']} | {d['top1_tied']:.2f} | {d['mean_regret_pct']:.1f}% | {d['slower_than_O2']} | {d['faster_than_O2']} | {d['worst_vs_O2']:.3f} | {d['invalid_picks']} |")
            else:
                L.append(f"| {nme} | {d['gm_vs_O2']} | {d.get('gm_vs_O3','')} | | | | | | |")
        orc = POL[sp]["oracle, cross-sweep (honest)"]["gm_o2"]
        L += ["", f"Fraction of (honest) oracle headroom captured, log scale (headroom = {orc:.3f}x):"]
        for nme in PRED:
            d = POL[sp][nme]; L.append(f"- {nme}: {100*math.log(d['gm_o2'])/math.log(orc):.1f}% (CI of speedup {d['lo_o2']:.3f}-{d['hi_o2']:.3f}; beats default beyond CI: {'YES' if d['lo_o2']>1 else 'no'})")
    L += ["", "## Calibration of the choice (P(choice in tied-best set))", "| model | space | mean conf | actual top-1 acc | ECE | Brier | AUC(conf->correct) | mean prob mass on tied-best set |", "|---|---|---|---|---|---|---|---|"]
    CAL = {}
    for nm in PRED:
        for sp in "AB":
            c = calib_choice(nm, sp); CAL[(nm, sp)] = c
            if c: L.append(f"| {nm} | {sp} | {c['mean_conf']:.3f} | {c['acc']:.3f} | {c['ece']:.3f} | {c['brier']:.3f} | {c.get('auc_conf_vs_correct')} | {c.get('mean_prob_mass_on_tied_set','')} |")
    L += ["", "Reliability tables (bin, n, mean confidence, empirical frequency in tied-best set):"]
    for (nm, sp), c in CAL.items():
        if c and nm in ("gemini_C0", "gemini_C1", "gemini_C2", "haiku_C0"): L.append(f"- {nm} / {sp}: " + "; ".join(f"{b} n={n} p={'-' if mp is None else f'{mp:.2f}'} freq={'-' if my is None else f'{my:.2f}'}" for b, n, mp, my in c["bins"]))
    L += ["", "## Confidence thresholding (fall back to default below threshold; threshold chosen leave-one-out)", "| model | space | gm vs -O2 [95% CI] | fraction falling back |", "|---|---|---|---|"]
    for (nm, sp), d in THR.items(): L.append(f"| {nm} | {sp} | {d['gm_vs_O2']} | {d['frac_fallback']:.2f} |")
    L += ["", "## Yes/no questions (labels only where the measured difference exceeds the tie threshold)", "| model | question | n | positive rate | accuracy | majority-class acc | AUC | Brier | Brier of base rate |", "|---|---|---|---|---|---|---|---|---|"]
    NE = {}
    for nm in NOUL:
        NE[nm] = noul_eval(nm)
        for q, d in NE[nm].items(): L.append(f"| {nm} | {q} | {d['n']} | {d['pos_rate']:.2f} | {d['acc']:.2f} | {d['majority_acc']:.2f} | {d['auc'] if d['auc'] is None else round(d['auc'],3)} | {d['brier']:.3f} | {d['brier_base']:.3f} |")
    L += ["", "## Cost", "| model | requests | tokens | mean latency/request (s) | notes |", "|---|---|---|---|---|"]
    for nm, c in COST.items(): L.append(f"| {nm} | {c['requests']} | {c['tokens']} | {c['latency_mean_s']:.2f} | {c.get('questions_per_request','')} {('unparsable='+str(c['unparsable'])) if 'unparsable' in c else ''} |")
    # order sensitivity
    if "gemini_C0" in PRED and "gemini_C0rev" in PRED:
        for sp in "AB":
            ag = np.mean([PRED["gemini_C0"][sp][k]["choice"] == PRED["gemini_C0rev"][sp][k]["choice"] for k in KS])
            tv_ = np.mean([0.5 * sum(abs(PRED["gemini_C0"][sp][k]["probs"][o] - PRED["gemini_C0rev"][sp][k]["probs"][o]) for o in OPTS[sp]) for k in KS])
            L.append(f"\nOption-order sensitivity, space {sp}: same top-1 in {ag:.2f} of functions between C0 and reversed option order; mean total-variation distance of probability vectors {tv_:.3f}")
    # distribution of choices
    for nm in PRED:
        for sp in "AB":
            c = Counter(PRED[nm][sp][k]["choice"] for k in KS); L.append(f"\nChoice histogram {nm}/{sp}: " + ", ".join(f"{o}:{n}" for o, n in c.most_common()))
    open(f"{root}/results/RESULTS_tables{SUF2}.md", "w").write("\n".join(L) + "\n")
    print("\n".join(L))
    json.dump({"tau": TAU, "policies": {sp: {n: {k: v for k, v in d.items() if k != "l2"} for n, d in POL[sp].items()} for sp in "AB"},
               "threshold": {f"{a}/{b}": v for (a, b), v in THR.items()}, "calib": {f"{a}/{b}": v for (a, b), v in CAL.items()},
               "noul": NE, "cost": COST}, open(f"{root}/results/eval{SUF2}.json", "w"), indent=1, default=str)
if __name__ == "__main__": main()
