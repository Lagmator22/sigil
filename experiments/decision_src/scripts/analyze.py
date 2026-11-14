#!/usr/bin/env python3
"""Analyze ground truth + Gemini Decision 1 + local gemma4:e2b results.
Writes results/summary.json and REPORT.md."""
import glob
import json
import math
import os
import sys
import numpy as np

root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, f"{root}/scripts")
import gt  # noqa: E402
from variants import *  # noqa: F403, E402


def geomean(xs):
    return math.exp(sum(math.log(x) for x in xs) / len(xs))


def load_cache(subdir, cond, ks):
    cdir = f"{root}/cache/{subdir}"
    out = {}
    for k in ks:
        matches = sorted(glob.glob(f"{cdir}/{cond}_{k}_*.json"), key=os.path.getmtime)
        if matches:
            out[k] = json.load(open(matches[-1]))
    return out


def eval_policy(ks, g, pick_fn, space="A"):
    """Evaluate a chooser pick_fn(k) -> option_id against O2 baseline and oracle."""
    two_sig = g["noise"]["two_sigma"]
    ratios_o2 = []
    oracle_ratios_o2 = []
    wins = losses = ties = 0
    invalid = 0
    for k in ks:
        kd = g["kernels"][k]
        t_o2 = kd["t_O2"]
        best_opt = kd["best_A"] if space == "A" else kd["best_B"]
        oracle_sp = kd["speedup_A_vs_O2"] if space == "A" else kd["speedup_B_vs_O2"]
        oracle_ratios_o2.append(oracle_sp)

        opt = pick_fn(k)
        if not gt.valid(k, opt):
            invalid += 1
            sp = 1.0
        else:
            sp = t_o2 / kd["times"][gt.vname(opt)]
        ratios_o2.append(sp)
        lr = math.log(sp)
        if lr > two_sig:
            wins += 1
        elif lr < -two_sig:
            losses += 1
        else:
            ties += 1

    gm = geomean(ratios_o2)
    gm_oracle = geomean(oracle_ratios_o2)
    # % of log-headroom above O2 captured
    log_cap = (math.log(gm) / math.log(gm_oracle) * 100.0) if gm_oracle > 1.0 else 0.0
    return {
        "geomean_vs_O2": gm,
        "median_vs_O2": float(np.median(ratios_o2)),
        "min_vs_O2": float(min(ratios_o2)),
        "max_vs_O2": float(max(ratios_o2)),
        "headroom_captured_pct": log_cap,
        "wins_gt_2sig": wins,
        "losses_gt_2sig": losses,
        "ties": ties,
        "invalid_raw_picks": invalid,
    }


def eval_uniform_random(ks, g, space="A"):
    """Exact expected log-speedup under uniform random choice over valid options."""
    ids = gt.A_IDS if space == "A" else gt.B_IDS
    mean_logs = []
    oracle_logs = []
    for k in ks:
        kd = g["kernels"][k]
        t_o2 = kd["t_O2"]
        opts = [o for o in ids if gt.valid(k, o)]
        lrs = [math.log(t_o2 / kd["times"][gt.vname(o)]) for o in opts]
        mean_logs.append(sum(lrs) / len(lrs))
        sp = kd["speedup_A_vs_O2"] if space == "A" else kd["speedup_B_vs_O2"]
        oracle_logs.append(math.log(sp))
    gm = math.exp(sum(mean_logs) / len(mean_logs))
    gm_oracle = math.exp(sum(oracle_logs) / len(oracle_logs))
    return {
        "geomean_vs_O2": gm,
        "headroom_captured_pct": (math.log(gm) / math.log(gm_oracle) * 100.0) if gm_oracle > 1.0 else 0.0,
    }


def rank_valid(ans_q, k, fallback):
    probs = ans_q.get("probabilities") or {}
    if probs:
        ranked = [o for o, _ in sorted(probs.items(), key=lambda kv: -kv[1]) if gt.valid(k, o)]
        if ranked:
            return ranked, probs
    ch = ans_q.get("choice", fallback)
    return ([ch] if gt.valid(k, ch) else [fallback]), probs


def eval_model_arm(ks, g, preds, space="A"):
    if len(preds) < len(ks):
        return {"missing": len(ks) - len(preds)}
    base_opt = "O2" if space == "A" else "default"
    raw_invalid = 0
    for k in ks:
        ch = preds[k]["answers"][space]["choice"]
        if not gt.valid(k, ch):
            raw_invalid += 1

    def pick_top1_valid(k):
        ranked, _ = rank_valid(preds[k]["answers"][space], k, base_opt)
        return ranked[0]

    def pick_top2_oracle(k):
        ranked, _ = rank_valid(preds[k]["answers"][space], k, base_opt)
        cands = ranked[:2]
        tk = g["kernels"][k]["times"]
        return min(cands, key=lambda o: tk[gt.vname(o)])

    res = {
        "top1": eval_policy(ks, g, pick_top1_valid, space),
        "raw_invalid_top1": raw_invalid,
        "top2_tournament": eval_policy(ks, g, pick_top2_oracle, space),
        "gated_by_conf": {},
        "gated_by_p_nonbase": {},
    }
    res["top1"]["invalid_raw_picks"] = raw_invalid

    for tau in (0.3, 0.4, 0.5, 0.6, 0.7):
        def pick_conf(k, t=tau):
            ans_q = preds[k]["answers"][space]
            ranked, _ = rank_valid(ans_q, k, base_opt)
            conf = float(ans_q.get("confidence", 0.0))
            return ranked[0] if conf >= t else base_opt

        def pick_nonbase(k, t=tau):
            ans_q = preds[k]["answers"][space]
            ranked, probs = rank_valid(ans_q, k, base_opt)
            p_base = float(probs.get(base_opt, 1.0 if ranked[0] == base_opt else 0.0))
            return ranked[0] if (1.0 - p_base) >= t else base_opt

        res["gated_by_conf"][f"{tau:.1f}"] = eval_policy(ks, g, pick_conf, space)
        res["gated_by_p_nonbase"][f"{tau:.1f}"] = eval_policy(ks, g, pick_nonbase, space)
    return res


def analyze_calibration(ks, g, preds):
    if len(preds) < len(ks):
        return {"missing": len(ks) - len(preds)}
    two_sig = g["noise"]["two_sigma"]
    qnames = ("n_o3", "n_vec", "n_il4", "n_u4")
    all_rows = []
    per_q = {}
    for qn in qnames:
        rows = []
        for k in ks:
            gtq = g["kernels"][k]["noul"][qn]
            if not gtq.get("valid"):
                continue
            p = float(preds[k]["answers"][qn]["noul"])
            y = int(gtq["y"])
            sig = bool(abs(gtq["log_ratio"]) > two_sig)
            rows.append((p, y, sig, k))
            all_rows.append((p, y, sig, qn, k))
        ys = [r[1] for r in rows]
        ps = [r[0] for r in rows]
        base_rate = sum(ys) / len(ys)
        brier = sum((p - y) ** 2 for p, y, _, _ in rows) / len(rows)
        brier_base = sum((base_rate - y) ** 2 for y in ys) / len(ys)
        acc = sum(1 for p, y, _, _ in rows if (p >= 0.5) == (y == 1)) / len(rows)
        sig_rows = [r for r in rows if r[2]]
        acc_sig = (sum(1 for p, y, _, _ in sig_rows if (p >= 0.5) == (y == 1)) / len(sig_rows)) if sig_rows else None
        per_q[qn] = {
            "n": len(rows),
            "base_rate": base_rate,
            "accuracy": acc,
            "n_sig": len(sig_rows),
            "accuracy_sig": acc_sig,
            "brier": brier,
            "brier_baserate": brier_base,
        }

    ys_all = [r[1] for r in all_rows]
    ps_all = [r[0] for r in all_rows]
    base_all = sum(ys_all) / len(ys_all)
    brier_all = sum((p - y) ** 2 for p, y, _, _, _ in all_rows) / len(all_rows)
    brier_base_all = sum((base_all - y) ** 2 for y in ys_all) / len(ys_all)
    acc_all = sum(1 for p, y, _, _, _ in all_rows if (p >= 0.5) == (y == 1)) / len(all_rows)
    sig_all = [r for r in all_rows if r[2]]
    acc_sig_all = sum(1 for p, y, _, _, _ in sig_all if (p >= 0.5) == (y == 1)) / len(sig_all)

    # Reliability bins (5 bins of width 0.2)
    bins = []
    ece = 0.0
    for b in range(5):
        lo, hi = b * 0.2, (b + 1) * 0.2
        sub = [r for r in all_rows if (lo <= r[0] < hi) or (b == 4 and r[0] == 1.0)]
        if sub:
            mp = sum(r[0] for r in sub) / len(sub)
            my = sum(r[1] for r in sub) / len(sub)
            ece += (len(sub) / len(all_rows)) * abs(mp - my)
            bins.append({"bin": f"[{lo:.1f},{hi:.1f}]", "n": len(sub), "mean_p": mp, "emp_freq": my})
        else:
            bins.append({"bin": f"[{lo:.1f},{hi:.1f}]", "n": 0, "mean_p": None, "emp_freq": None})

    return {
        "overall": {
            "n": len(all_rows),
            "base_rate": base_all,
            "accuracy": acc_all,
            "n_sig": len(sig_all),
            "accuracy_sig": acc_sig_all,
            "brier": brier_all,
            "brier_baserate": brier_base_all,
            "ece_5bin": ece,
        },
        "per_question": per_q,
        "reliability_bins": bins,
    }


def analyze_order_bias(ks, c0, c0rev):
    if len(c0) < len(ks) or len(c0rev) < len(ks):
        return {"missing": True}
    res = {}
    for space, ids in (("A", gt.A_IDS), ("B", gt.B_IDS)):
        agree = 0
        tvds = []
        pos_deltas = []  # mean P(C0) - P(C0rev) by index in C0 order
        per_idx = [[] for _ in ids]
        for k in ks:
            p0 = c0[k]["answers"][space]["probabilities"]
            p1 = c0rev[k]["answers"][space]["probabilities"]
            if c0[k]["answers"][space]["choice"] == c0rev[k]["answers"][space]["choice"]:
                agree += 1
            tvd = 0.5 * sum(abs(p0.get(o, 0.0) - p1.get(o, 0.0)) for o in ids)
            tvds.append(tvd)
            for idx, o in enumerate(ids):
                per_idx[idx].append(p0.get(o, 0.0) - p1.get(o, 0.0))
        res[space] = {
            "top1_agreement": agree / len(ks),
            "mean_tvd": float(np.mean(tvds)),
            "max_tvd": float(np.max(tvds)),
            "mean_prob_shift_by_c0_pos": [float(np.mean(xs)) for xs in per_idx],
        }
    return res


def main():
    g = json.load(open(f"{root}/results/gt.json"))
    ks = sorted(g["kernels"])
    two_sig = g["noise"]["two_sigma"]

    headroom = {}
    for sp, key_sp, key_o3 in (("A", "speedup_A_vs_O2", "speedup_A_vs_O3"),
                                ("B", "speedup_B_vs_O2", "speedup_B_vs_O3")):
        s_o2 = [g["kernels"][k][key_sp] for k in ks]
        s_o3 = [g["kernels"][k][key_o3] for k in ks]
        sig_o2 = sum(1 for x in s_o2 if math.log(x) > two_sig)
        headroom[sp] = {
            "geomean_vs_O2": geomean(s_o2),
            "median_vs_O2": float(np.median(s_o2)),
            "p90_vs_O2": float(np.percentile(s_o2, 90)),
            "max_vs_O2": float(max(s_o2)),
            "geomean_vs_O3": geomean(s_o3),
            "sig_gt_2sigma_vs_O2": sig_o2,
        }

    gemini = {c: load_cache("gemini", c, ks) for c in ("C0", "C1", "C2", "C0rev")}
    gemma = load_cache("gemma4_e2b", "C0", ks)

    policies = {"A": {}, "B": {}}
    for sp in ("A", "B"):
        policies[sp]["always_O2"] = eval_policy(ks, g, lambda k, s=sp: "O2" if s == "A" else "default", sp)
        if sp == "A":
            policies[sp]["always_O3"] = eval_policy(ks, g, lambda k: "O3", "A")
        policies[sp]["uniform_random"] = eval_uniform_random(ks, g, sp)
        for cond, preds in gemini.items():
            policies[sp][f"gemini_{cond}"] = eval_model_arm(ks, g, preds, sp)
        if len(gemma) == len(ks):
            policies[sp]["gemma4_e2b_C0"] = eval_model_arm(ks, g, gemma, sp)

    calib = {c: analyze_calibration(ks, g, preds) for c, preds in gemini.items() if len(preds) == len(ks)}
    if len(gemma) == len(ks):
        calib["gemma4_e2b_C0"] = analyze_calibration(ks, g, gemma)
    order_bias = analyze_order_bias(ks, gemini["C0"], gemini["C0rev"])

    summary = {
        "n_kernels": len(ks),
        "noise": g["noise"],
        "headroom": headroom,
        "policies": policies,
        "calibration": calib,
        "order_bias": order_bias,
    }
    json.dump(summary, open(f"{root}/results/summary.json", "w"), indent=1)

    # Human-readable report
    md = []
    md.append("# Decision-Model Compiler Chooser Evaluation\n")
    md.append(f"- Kernels: {len(ks)} | Sweeps: {g['sweeps']}")
    md.append(f"- Noise floor: same-binary std={g['noise']['same']['std']:.4f}, run-to-run std={g['noise']['r2r']['std']:.4f}, 2σ threshold={two_sig:.4f} ({(math.exp(two_sig)-1)*100:.2f}%)\n")
    md.append("## Headroom (Oracle vs -O2 / -O3)\n")
    md.append("| Space | Geomean vs O2 | Median vs O2 | p90 vs O2 | Max vs O2 | Geomean vs O3 | Kernels >2σ vs O2 |")
    md.append("|---|---:|---:|---:|---:|---:|---:|")
    for sp in ("A", "B"):
        h = headroom[sp]
        md.append(f"| {sp} | {h['geomean_vs_O2']:.4f}x | {h['median_vs_O2']:.4f}x | {h['p90_vs_O2']:.4f}x | {h['max_vs_O2']:.4f}x | {h['geomean_vs_O3']:.4f}x | {h['sig_gt_2sigma_vs_O2']}/{len(ks)} |")

    for sp in ("A", "B"):
        md.append(f"\n## Policy Capture — Space {sp}\n")
        md.append("| Policy | Geomean vs O2 | Headroom Captured | Wins (>2σ) | Losses (<-2σ) | Worst vs O2 | Top-2 Tournament |")
        md.append("|---|---:|---:|---:|---:|---:|---:|")
        p_o2 = policies[sp]["always_O2"]
        md.append(f"| Always O2 | {p_o2['geomean_vs_O2']:.4f}x | 0.0% | 0 | 0 | 1.000x | - |")
        if sp == "A":
            p_o3 = policies[sp]["always_O3"]
            md.append(f"| Always O3 | {p_o3['geomean_vs_O2']:.4f}x | {p_o3['headroom_captured_pct']:.1f}% | {p_o3['wins_gt_2sig']} | {p_o3['losses_gt_2sig']} | {p_o3['min_vs_O2']:.3f}x | - |")
        pr = policies[sp]["uniform_random"]
        md.append(f"| Uniform Random | {pr['geomean_vs_O2']:.4f}x | {pr['headroom_captured_pct']:.1f}% | - | - | - | - |")
        for name in ("gemini_C0", "gemini_C1", "gemini_C2", "gemini_C0rev", "gemma4_e2b_C0"):
            d = policies[sp].get(name)
            if not d or "top1" not in d:
                continue
            t1 = d["top1"]
            t2 = d["top2_tournament"]
            md.append(f"| {name} | {t1['geomean_vs_O2']:.4f}x | {t1['headroom_captured_pct']:.1f}% | {t1['wins_gt_2sig']} | {t1['losses_gt_2sig']} | {t1['min_vs_O2']:.3f}x | {t2['geomean_vs_O2']:.4f}x ({t2['headroom_captured_pct']:.1f}%) |")

    md.append("\n## Binary (noul) Calibration\n")
    md.append("| Condition | Accuracy (all) | Accuracy (>2σ) | Brier | Base-rate Brier | 5-bin ECE |")
    md.append("|---|---:|---:|---:|---:|---:|")
    for cname, cd in calib.items():
        ov = cd["overall"]
        md.append(f"| {cname} | {ov['accuracy']*100:.1f}% | {ov['accuracy_sig']*100:.1f}% ({ov['n_sig']}) | {ov['brier']:.4f} | {ov['brier_baserate']:.4f} | {ov['ece_5bin']:.4f} |")

    md.append("\n## Positional / Order Sensitivity (C0 vs C0rev)\n")
    for sp in ("A", "B"):
        ob = order_bias.get(sp, {})
        if ob:
            md.append(f"- Space {sp}: top-1 agreement = {ob['top1_agreement']*100:.1f}%, mean TVD = {ob['mean_tvd']:.4f}, max TVD = {ob['max_tvd']:.4f}")

    open(f"{root}/REPORT.md", "w").write("\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main()
