#!/usr/bin/env python3
"""
SIGIL offline optimizer: peephole + superinstruction pass over a .stp program.

This is where SIGIL's speed is *supposed* to come from: the on-device interpreter
is fixed signed code, so every optimization has to be baked into the pure-data
artifact ahead of time. This pass does the safe, baseline-preserving subset:

  * dead-NOP elimination        (drop op 0; rewrite every branch target + entry)
  * redundant-move elimination  (drop `MOV_RR d,d`)
  * cmp/test/dec + jcc fusion   EMITTED as fused superinstructions (ops 33-47,
                                see analyzer/lift.py OPS): one dispatch instead
                                of two on every compare-and-branch. A pair is
                                only fused when the jcc is not itself a branch
                                target. Output uses the SIGIL2 magic when any
                                fused op is present.

Correctness invariant: the output is always a valid .stp. Reindexing builds an
old->new index map and rewrites every branch target and the entry index through
it, then asserts every surviving target is in range. Fused gadgets write flags
exactly as the unfused pair would, so chained jcc off one cmp stays correct.

Usage:
  superblock.py program.stp            # optimized .stp to stdout, report to stderr
  superblock.py program.stp --report   # report only, no rewrite
  superblock.py program.stp --no-fuse  # peephole only (SIGIL1-compatible output)
"""
import sys

NOP, MOV_RR = 0, 2
CMP_RI, CMP_RR, TEST_RR, DEC_R = 8, 9, 10, 27
JE, JNE = 14, 15
BRANCH_OPS = set(range(13, 20)) | set(range(33, 50))   # JMP/Jcc + fused + JS/JNS
COND_JUMPS = set(range(14, 20)) | {48, 49}
FLAG_SETTERS = {CMP_RI, CMP_RR, TEST_RR}

# (flag-setter op, jcc op) -> fused op id. Ids must match lift.py / sigil.cpp.
FUSE = {}
for _j in range(6):                       # JE..JGE = 14..19
    FUSE[(CMP_RI, 14 + _j)] = 33 + _j     # CMPRI_Jcc
    FUSE[(CMP_RR, 14 + _j)] = 39 + _j     # CMPRR_Jcc
FUSE[(TEST_RR, JE)] = 45                  # TESTRR_JE
FUSE[(TEST_RR, JNE)] = 46                 # TESTRR_JNE
FUSE[(DEC_R, JNE)] = 47                   # DEC_JNZ (dec sets ZF; jnz = jne)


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
            if line.startswith("SIGIL1") or line.startswith("SIGIL2"):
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


def optimize(name, entry, insns, report_only=False, fuse=True):
    n = len(insns)

    # --- report: cmp/test immediately followed by a conditional jump ---------
    fusable = sum(1 for i in range(n - 1)
                  if insns[i].op in FLAG_SETTERS and insns[i + 1].op in COND_JUMPS)

    if report_only:
        stats = dict(orig=n, kept=n, nops=sum(1 for x in insns if x.op == NOP),
                     self_moves=sum(1 for x in insns
                                    if x.op == MOV_RR and x.dst == x.src),
                     fusable_cmp_jcc=fusable, fused=0)
        return name, entry, insns, stats

    # --- fusion: absorb a jcc into its preceding flag-setter ------------------
    # Legal only when the jcc is not itself a branch target (nothing may jump
    # into the middle of the fused pair). Jumping TO the flag-setter is fine:
    # the fused op does the same compare then branches, same semantics.
    targets = {ins.target for ins in insns if ins.op in BRANCH_OPS}
    survive = [True] * n
    fused = 0
    i = 0
    while fuse and i < n - 1:
        pair = (insns[i].op, insns[i + 1].op)
        if pair in FUSE and (i + 1) not in targets and (i + 1) != entry:
            insns[i].op = FUSE[pair]
            insns[i].target = insns[i + 1].target
            c1 = insns[i].comment.strip() if insns[i].comment else ""
            c2 = insns[i + 1].comment.strip() if insns[i + 1].comment else ""
            insns[i].comment = f" fused: {c1} + {c2}" if (c1 or c2) else ""
            survive[i + 1] = False
            fused += 1
            i += 2
            continue
        i += 1

    # --- mark removals: NOPs and self-moves ----------------------------------
    nops = self_moves = 0
    for i, ins in enumerate(insns):
        if not survive[i]:
            continue
        if ins.op == NOP:
            survive[i] = False; nops += 1
        elif ins.op == MOV_RR and ins.dst == ins.src:
            survive[i] = False; self_moves += 1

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
                 fusable_cmp_jcc=fusable, fused=fused)
    return name, new_entry, out, stats


def emit(name, entry, insns, fp):
    magic = "SIGIL2" if any(ins.op >= 33 for ins in insns) else "SIGIL1"
    fp.write(f"{magic} {name}\n")
    fp.write(f"entry {entry}\n")
    fp.write(f"count {len(insns)}\n")
    for ins in insns:
        fp.write(ins.line() + "\n")


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    report_only = "--report" in sys.argv
    fuse = "--no-fuse" not in sys.argv
    if not args:
        sys.exit(__doc__)
    name, entry, _, insns = load(args[0])
    name, new_entry, out, stats = optimize(name, entry, insns, report_only, fuse)

    sys.stderr.write(
        f"[superblock] {name}: {stats['orig']} -> {stats['kept']} ops "
        f"(-{stats['nops']} nop, -{stats['self_moves']} self-mov, "
        f"{stats['fused']}/{stats['fusable_cmp_jcc']} cmp/test+jcc fused)\n")
    if not report_only:
        emit(name, new_entry, out, sys.stdout)


if __name__ == "__main__":
    main()
