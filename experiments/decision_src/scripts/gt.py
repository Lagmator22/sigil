"""Ground truth from raw sweeps. Importable; `python gt.py` prints summary and writes results/gt.json."""
import json, os, sys, math
import numpy as np
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, f"{root}/scripts")
from variants import *
meta = json.load(open(f"{root}/results/meta.json"))
KS = sorted(meta)
STRICT = os.environ.get("STRICT_FP") == "1"   # sensitivity: treat width>=2 pragmas on FP reductions as unsafe (reassociation)
FP_RED = ["dot_f32", "dot_f64", "matvec_f64", "matmul_f64_ijk", "trisolv_f64"]
if STRICT:
    for _k in FP_RED:
        meta[_k]["excluded"] = sorted(set(meta[_k]["excluded"]) | {v for v in meta[_k]["variants"] if v.startswith("vec") and not v.startswith("vec1_")})
SUF = ("_strictfp" if STRICT else "") + ("" if os.environ.get("SWEEPS", "s1,s2") == "s1,s2" else "_" + os.environ["SWEEPS"].replace(",", ""))
A_IDS = [v[0] for v in SPACE_A]
B_IDS = ["default"] + [v[0] for v in SPACE_B]
def vname(space_opt):  # option id -> measured variant
    return "O2" if space_opt == "default" else space_opt

def load(sid):
    s = json.load(open(f"{root}/results/sweep_{sid}.json"))
    t = {}
    for k, d in s["kernels"].items():
        t[k] = {n: min(r) for n, r in zip(d["names"], d["ns"])}  # min over rounds (primary statistic)
    return s, t
def load_med(sid):
    s = json.load(open(f"{root}/results/sweep_{sid}.json"))
    return {k: {n: float(np.median(r)) for n, r in zip(d["names"], d["ns"])} for k, d in s["kernels"].items()}

def sweeps():
    ids = os.environ.get("SWEEPS", "s1,s2").split(",")  # s3 was timed on a heavily loaded machine; see RESULTS.md
    return ids, [load(i)[1] for i in ids]

def clustered(t):
    """time of a variant := mean over variants with identical machine code (dups excluded)."""
    out = {}
    for k in KS:
        groups = {}
        for v in ALL:
            groups.setdefault(meta[k]["variants"][v]["code_hash"], []).append(v)
        c = {}
        for h, vs in groups.items():
            m = np.mean([t[k][v] for v in vs])
            for v in vs: c[v] = m
        out[k] = c
    return out

def noise(ts):
    """log-ratio samples of identical binaries timed in the same run: (O2,O2dup),(O3,O3dup); and run-to-run per variant."""
    same = []
    for t in ts:
        for k in KS:
            same.append(math.log(t[k]["O2"] / t[k]["O2dup"])); same.append(math.log(t[k]["O3"] / t[k]["O3dup"]))
    r2r = []
    if len(ts) >= 2:
        for k in KS:
            for v in ALL: r2r.append(math.log(ts[0][k][v] / ts[1][k][v]))
    return np.array(same), np.array(r2r)

def valid(k, opt):
    v = vname(opt); return v not in meta[k]["excluded"]


def combined_times(ts):
    """Geometric mean of clustered variant times across sweeps."""
    cs = [clustered(t) for t in ts]
    out = {}
    for k in KS:
        out[k] = {}
        for v in ALL:
            vals = [c[k][v] for c in cs]
            out[k][v] = math.exp(sum(math.log(x) for x in vals) / len(vals))
    return out


def compute_gt():
    ids, ts = sweeps()
    if not ts:
        raise RuntimeError("no sweep_*.json files in results/")
    same, r2r = noise(ts)
    times = combined_times(ts)

    def stats(arr):
        if len(arr) == 0:
            return {"n": 0, "std": 0.0, "mad_sigma": 0.0, "med_abs": 0.0, "max_abs": 0.0}
        ab = np.abs(arr)
        return {
            "n": int(len(arr)),
            "std": float(np.std(arr)),
            "mad_sigma": float(1.4826 * np.median(ab)),
            "med_abs": float(np.median(ab)),
            "max_abs": float(np.max(ab)),
        }

    ns_same = stats(same)
    ns_r2r = stats(r2r)
    # Use max(same_std, r2r_std) when multi-sweep exists so 2-sigma clears run-to-run drift too
    sigma = max(ns_same["std"], ns_r2r["std"]) if ns_r2r["n"] > 0 else ns_same["std"]

    kernels = {}
    for k in KS:
        tk = times[k]
        t_o2 = tk["O2"]
        t_o3 = tk["O3"]

        valid_a = [o for o in A_IDS if valid(k, o)]
        best_a = min(valid_a, key=lambda o: (tk[vname(o)], 0 if o == "O2" else 1))
        valid_b = [o for o in B_IDS if valid(k, o)]
        best_b = min(valid_b, key=lambda o: (tk[vname(o)], 0 if o == "default" else 1))
        honoured_b = ["default"] + [
            o for o in B_IDS
            if o != "default" and valid(k, o) and meta[k]["variants"][o].get("honoured", True)
        ]
        best_b_hon = min(honoured_b, key=lambda o: (tk[vname(o)], 0 if o == "default" else 1))

        def cmp_pair(fast_v, slow_v):
            if fast_v in meta[k]["excluded"] or slow_v in meta[k]["excluded"]:
                return {"valid": False}
            ratio = tk[slow_v] / tk[fast_v]
            lr = math.log(ratio)
            return {
                "valid": True,
                "y": 1 if tk[fast_v] < tk[slow_v] else 0,
                "ratio": ratio,
                "log_ratio": lr,
                "sig": abs(lr) > 2.0 * sigma,
            }

        kernels[k] = {
            "family": meta[k]["family"],
            "times": tk,
            "t_O2": t_o2,
            "t_O3": t_o3,
            "best_A": best_a,
            "speedup_A_vs_O2": t_o2 / tk[vname(best_a)],
            "speedup_A_vs_O3": t_o3 / tk[vname(best_a)],
            "best_B": best_b,
            "best_B_honoured": best_b_hon,
            "speedup_B_vs_O2": t_o2 / tk[vname(best_b)],
            "speedup_B_vs_O3": t_o3 / tk[vname(best_b)],
            "noul": {
                "n_o3": cmp_pair("O3", "O2"),
                "n_vec": cmp_pair("O2", "O2_novec"),
                "n_il4": cmp_pair("vec4_il4", "vec4_il1"),
                "n_u4": cmp_pair("sc_u4", "sc_u1"),
            },
        }

    return {
        "sweeps": ids,
        "noise": {"same": ns_same, "r2r": ns_r2r, "sigma": sigma, "two_sigma": 2.0 * sigma},
        "kernels": kernels,
    }


if __name__ == "__main__":
    g = compute_gt()
    out_p = f"{root}/results/gt{SUF}.json"
    json.dump(g, open(out_p, "w"), indent=1)
    ns = g["noise"]
    ks = g["kernels"]
    ga = [ks[k]["speedup_A_vs_O2"] for k in KS]
    gb = [ks[k]["speedup_B_vs_O2"] for k in KS]
    sig_a = sum(1 for k in KS if math.log(ks[k]["speedup_A_vs_O2"]) > ns["two_sigma"])
    sig_b = sum(1 for k in KS if math.log(ks[k]["speedup_B_vs_O2"]) > ns["two_sigma"])
    print(f"sweeps={g['sweeps']}  same_std={ns['same']['std']:.5f}  r2r_std={ns['r2r']['std']:.5f}  2sigma={ns['two_sigma']:.5f}")
    print(f"Space A headroom vs O2: geomean={math.exp(np.mean(np.log(ga))):.4f}x  max={max(ga):.4f}x  >2sigma={sig_a}/{len(KS)}")
    print(f"Space B headroom vs O2: geomean={math.exp(np.mean(np.log(gb))):.4f}x  max={max(gb):.4f}x  >2sigma={sig_b}/{len(KS)}")
