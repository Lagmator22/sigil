"""Summarize measured ground truth per kernel for C2 in-context calibration examples."""
import json
import os
import sys

root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, f"{root}/scripts")
import gt  # noqa: E402


def load():
    p = f"{root}/results/gt.json"
    g = json.load(open(p)) if os.path.exists(p) else gt.compute_gt()
    out = {}
    for k, d in g["kernels"].items():
        t = d["times"]
        t_o2 = d["t_O2"]
        r_o3 = t_o2 / t["O3"]
        r_novec = t_o2 / t["O2_novec"]
        ba, sa = d["best_A"], d["speedup_A_vs_O2"]
        bb, sb = d["best_B"], d["speedup_B_vs_O2"]
        noul_str = ", ".join(
            f"{qn}={'yes' if qd.get('y') else 'no'}"
            for qn, qd in d["noul"].items() if qd.get("valid")
        )
        txt = (
            f"Space A fastest: {ba} ({sa:.2f}x vs O2; O3={r_o3:.2f}x, O2_novec={r_novec:.2f}x). "
            f"Space B fastest: {bb} ({sb:.2f}x vs O2). "
            f"Binary checks: {noul_str}."
        )
        out[k] = {"text": txt, "best_A": ba, "best_B": bb}
    return out
