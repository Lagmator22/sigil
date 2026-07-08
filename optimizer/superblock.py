#!/usr/bin/env python3
"""
SIGIL offline optimizer: peephole + superinstruction pass over a .stp program.

This is where SIGIL's speed is *supposed* to come from: the on-device interpreter
is fixed signed code, so every optimization has to be baked into the pure-data
artifact ahead of time. This pass does the safe, baseline-preserving subset:

  * dead-NOP elimination        (drop op 0; rewrite every branch target + entry)
  * redundant-move elimination  (drop `MOV_RR d,d`)
  * cmp/test + jcc fusion        REPORTED as candidates (a real fused
                                 compare-and-branch gadget would collapse two
                                 dispatches into one) -- not emitted, so the
                                 output stays runnable by the baseline interpreter.

Correctness invariant: the output is always a valid baseline .stp. Reindexing
builds an old->new index map and rewrites every branch target and the entry
index through it, then asserts every surviving target is in range.

Usage:
  superblock.py program.stp            # optimized .stp to stdout, report to stderr
  superblock.py program.stp --report   # report only, no rewrite
"""
import sys

NOP, MOV_RR = 0, 2
CMP_RI, CMP_RR, TEST_RR = 8, 9, 10
BRANCH_OPS = {13, 14, 15, 16, 17, 18, 19}   # JMP, JE, JNE, JLE, JG, JL, JGE
COND_JUMPS = {14, 15, 16, 17, 18, 19}
FLAG_SETTERS = {CMP_RI, CMP_RR, TEST_RR}


class Insn:
    __slots__ = ("op", "dst", "src", "imm", "target", "src2", "scale", "comment")

    def __init__(self, fields, comment):
        vals = [int(x) for x in fields]
        # pad short (5-field) lines: src2=0, scale=1
        while len(vals) < 7:
            vals.append(1 if len(vals) == 6 else 0)
        self.op, self.dst, self.src, self.imm, self.target, self.src2, self.scale = vals[:7]
        self.comment = comment

    def line(self):
        c = f"\t;{self.comment}" if self.comment else ""
        return f"{self.op} {self.dst} {self.src} {self.imm} {self.target} {self.src2} {self.scale}{c}"


def load(path):
    name, entry, count, insns = "program", 0, 0, []
    with open(path) as f:
        for raw in f:
            line = raw.rstrip("\n")
            if not line.strip():
                continue
            if line.startswith("SIGIL1"):
                parts = line.split(None, 1)
                name = parts[1] if len(parts) > 1 else "program"
                continue
            if line.startswith("entry "):
                entry = int(line.split()[1]); continue
            if line.startswith("count "):
                count = int(line.split()[1]); continue
            code, _, comment = line.partition(";")
            insns.append(Insn(code.split(), comment))
    return name, entry, count, insns


def optimize(name, entry, insns, report_only=False):
    n = len(insns)

    # --- report: cmp/test immediately followed by a conditional jump ---------
    fusable = sum(1 for i in range(n - 1)
                  if insns[i].op in FLAG_SETTERS and insns[i + 1].op in COND_JUMPS)

    # --- mark removals: NOPs and self-moves ----------------------------------
    def removable(ins):
        return ins.op == NOP or (ins.op == MOV_RR and ins.dst == ins.src)

    survive = [not removable(ins) for ins in insns]
    nops = sum(1 for ins in insns if ins.op == NOP)
    self_moves = sum(1 for ins in insns if ins.op == MOV_RR and ins.dst == ins.src)

    if report_only or (nops == 0 and self_moves == 0):
        stats = dict(orig=n, kept=sum(survive), nops=nops, self_moves=self_moves,
                     fusable_cmp_jcc=fusable)
        return name, entry, insns, survive, stats  # survive may be all-True

    # old->new index map: survivors before i. A removed index maps forward to
    # the next survivor, so branches that targeted it retarget correctly.
    new_of = [0] * (n + 1)
    c = 0
    for i in range(n):
        new_of[i] = c
        if survive[i]:
            c += 1
    new_of[n] = c
    new_count = c

    out = []
    for i, ins in enumerate(insns):
        if not survive[i]:
            continue
        if ins.op in BRANCH_OPS and ins.target >= 0:
            ins.target = new_of[ins.target]
        out.append(ins)
    new_entry = new_of[entry]

    # self-check: entry and every branch target land on a real instruction
    assert 0 <= new_entry < new_count, "entry out of range after reindex"
    for ins in out:
        if ins.op in BRANCH_OPS and ins.target >= 0:
            assert 0 <= ins.target < new_count, "branch target out of range after reindex"

    stats = dict(orig=n, kept=new_count, nops=nops, self_moves=self_moves,
                 fusable_cmp_jcc=fusable)
    return name, new_entry, out, [True] * len(out), stats


def emit(name, entry, insns, fp):
    fp.write(f"SIGIL1 {name}\n")
    fp.write(f"entry {entry}\n")
    fp.write(f"count {len(insns)}\n")
    for ins in insns:
        fp.write(ins.line() + "\n")


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    report_only = "--report" in sys.argv
    if not args:
        sys.exit(__doc__)
    name, entry, _, insns = load(args[0])
    name, new_entry, out, _, stats = optimize(name, entry, insns, report_only)

    sys.stderr.write(
        f"[superblock] {name}: {stats['orig']} -> {stats['kept']} ops "
        f"(-{stats['nops']} nop, -{stats['self_moves']} self-mov); "
        f"{stats['fusable_cmp_jcc']} cmp/test+jcc fusion candidate(s)\n")
    if not report_only:
        emit(name, new_entry, out, sys.stdout)


if __name__ == "__main__":
    main()
