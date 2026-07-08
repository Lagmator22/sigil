#!/usr/bin/env python3
"""
SIGIL lifter: x86-64 machine code -> pure-data threaded gadget program.

This is the "sign the interpreter, not the code" step. We recursive-descend a
function (same discovery logic as coverage.py), map each x86 instruction to one
SIGIL micro-op, and resolve every branch target to a *program index* ahead of
time. The output (.stp) is pure data: no executable pages are ever created. The
signed interpreter (interp/sigil.cpp) owns all the machine code, as pre-compiled
gadgets it threads through this table.

Usage:
  lift.py TEXT.bin ENTRY_OFFSET [--name NAME] > program.stp

Scope: the integer subset emitted by the Phase-1 kernels (mov/add/sub/imul/idiv/
cltd/cmp/test/jcc/ret over 32-bit GPR operands, Win64 arg in rcx). Anything else
is emitted as UNSUP so the gap is visible rather than silently miscompiled.
"""
import sys

import capstone
from capstone import x86

# micro-op ids -- MUST match the enum in interp/sigil.cpp
OPS = {
    "NOP": 0, "MOV_RI": 1, "MOV_RR": 2, "ADD_RI": 3, "ADD_RR": 4,
    "SUB_RI": 5, "SUB_RR": 6, "IMUL_RR": 7, "CMP_RI": 8, "CMP_RR": 9,
    "TEST_RR": 10, "CLTD": 11, "IDIV_R": 12, "JMP": 13, "JE": 14,
    "JNE": 15, "JLE": 16, "JG": 17, "JL": 18, "JGE": 19, "RET": 20,
    "UNSUP": 21, "XOR_RR": 22, "AND_RR": 23, "OR_RR": 24, "LEA": 25,
    "INC_R": 26, "DEC_R": 27, "NEG_R": 28, "SHL_RI": 29, "SAR_RI": 30,
    "MOVZX_RR": 31, "MOVSXD_RR": 32,
    # Fused superinstructions (SIGIL2). Never emitted by the lifter -- only by
    # optimizer/superblock.py -- but numbered here as the single authority.
    # Operands come from the flag-setter, target from the absorbed jcc.
    "CMPRI_JE": 33, "CMPRI_JNE": 34, "CMPRI_JLE": 35, "CMPRI_JG": 36,
    "CMPRI_JL": 37, "CMPRI_JGE": 38,
    "CMPRR_JE": 39, "CMPRR_JNE": 40, "CMPRR_JLE": 41, "CMPRR_JG": 42,
    "CMPRR_JL": 43, "CMPRR_JGE": 44,
    "TESTRR_JE": 45, "TESTRR_JNE": 46, "DEC_JNZ": 47,
    # sign-flag conditional branches (surfaced by the flags_torture kernel:
    # compilers emit js/jns for `x < 0` / `x >= 0` after test)
    "JS": 48, "JNS": 49,
}

# canonical 64-bit register index, keyed by any capstone sub-register name
REG = {}
_NAMES = [
    ("rax", "eax", "ax", "al"), ("rcx", "ecx", "cx", "cl"),
    ("rdx", "edx", "dx", "dl"), ("rbx", "ebx", "bx", "bl"),
    ("rsp", "esp", "sp", "spl"), ("rbp", "ebp", "bp", "bpl"),
    ("rsi", "esi", "si", "sil"), ("rdi", "edi", "di", "dil"),
]
for i, names in enumerate(_NAMES):
    for n in names:
        REG[n] = i
for i in range(8, 16):
    for suf in ("", "d", "w", "b"):
        REG[f"r{i}{suf}"] = i

COND = {"je": "JE", "jz": "JE", "jne": "JNE", "jnz": "JNE",
        "jle": "JLE", "jng": "JLE", "jg": "JG", "jnle": "JG",
        "jl": "JL", "jnge": "JL", "jge": "JGE", "jnl": "JGE",
        "js": "JS", "jns": "JNS"}


def reg_idx(cs_reg, md):
    return REG.get(md.reg_name(cs_reg), -1)


def descend(text, entry, md):
    """Recursive-descent from `entry`; return instructions sorted by address."""
    seen, work, out = set(), [entry], []
    while work:
        off = work.pop()
        if off in seen or off < 0 or off >= len(text):
            continue
        # decode one straight-line block
        for ins in md.disasm(text[off:], off):
            if ins.address in seen:
                break
            seen.add(ins.address)
            out.append(ins)
            m = ins.mnemonic
            if m == "ret" or m in ("int3", "hlt", "ud2"):
                break
            if ins.group(capstone.CS_GRP_JUMP):
                op = ins.operands[0]
                if op.type == x86.X86_OP_IMM:
                    work.append(op.imm)
                if m == "jmp":
                    break  # unconditional: block ends
                # conditional: fall through to next instruction
            # calls/others fall through
        else:
            continue
    out.sort(key=lambda i: i.address)
    return out


def lift_one(ins, md, addr2idx):
    """Return (op_name, dst, src, imm, target_idx) for one instruction."""
    m = ins.mnemonic
    ops = ins.operands

    def R(o):
        return reg_idx(o.reg, md)

    if m in ("nop", "endbr64") or m.startswith("nop"):
        return ("NOP", 0, 0, 0, -1)
    if m == "ret":
        return ("RET", 0, 0, 0, -1)
    if m in ("cdq", "cltd"):
        return ("CLTD", 0, 0, 0, -1)

    if m in COND:
        tgt = addr2idx.get(ops[0].imm, -1)
        return (COND[m], 0, 0, 0, tgt)
    if m == "jmp" and ops[0].type == x86.X86_OP_IMM:
        return ("JMP", 0, 0, 0, addr2idx.get(ops[0].imm, -1))

    if m == "mov" and len(ops) == 2:
        if ops[1].type == x86.X86_OP_IMM:
            return ("MOV_RI", R(ops[0]), 0, ops[1].imm, -1)
        if ops[0].type == x86.X86_OP_REG and ops[1].type == x86.X86_OP_REG:
            return ("MOV_RR", R(ops[0]), R(ops[1]), 0, -1)
    if m == "movsxd" and ops[1].type == x86.X86_OP_REG:
        return ("MOVSXD_RR", R(ops[0]), R(ops[1]), 0, -1)
    if m in ("movzx",) and ops[1].type == x86.X86_OP_REG:
        # imm carries the source width in bits (8 or 16) so the interpreter
        # masks correctly; movzx r32, r/m16 was previously mis-masked to 8.
        return ("MOVZX_RR", R(ops[0]), R(ops[1]), ops[1].size * 8, -1)

    two_reg_alu = {"add": ("ADD_RR", "ADD_RI"), "sub": ("SUB_RR", "SUB_RI"),
                   "cmp": ("CMP_RR", "CMP_RI"), "imul": ("IMUL_RR", None),
                   "xor": ("XOR_RR", None), "and": ("AND_RR", None),
                   "or": ("OR_RR", None), "test": ("TEST_RR", None)}
    if m in two_reg_alu and len(ops) == 2:
        rr, ri = two_reg_alu[m]
        if ops[1].type == x86.X86_OP_IMM and ri:
            return (ri, R(ops[0]), 0, ops[1].imm, -1)
        if ops[0].type == x86.X86_OP_REG and ops[1].type == x86.X86_OP_REG:
            return (rr, R(ops[0]), R(ops[1]), 0, -1)

    if m in ("shl", "sal") and ops[1].type == x86.X86_OP_IMM:
        return ("SHL_RI", R(ops[0]), 0, ops[1].imm, -1)
    if m == "sar" and ops[1].type == x86.X86_OP_IMM:
        return ("SAR_RI", R(ops[0]), 0, ops[1].imm, -1)
    if m == "lea" and len(ops) == 2 and ops[1].type == x86.X86_OP_MEM:
        mem = ops[1].mem
        # rip-relative lea loads a code/data pointer (address of a global), not
        # register arithmetic -- that needs the memory model, so leave it UNSUP.
        if mem.base and md.reg_name(mem.base) == "rip":
            return ("UNSUP", 0, 0, 0, -1)
        base = reg_idx(mem.base, md) if mem.base else -1
        index = reg_idx(mem.index, md) if mem.index else -1
        # LEA carries two source regs + scale + disp: dst=out, src=base,
        # src2=index, scale=scale, imm=disp. Absent base/index encoded as -1.
        return ("LEA", R(ops[0]), base, mem.disp, -1, index, mem.scale or 1)
    if m in ("inc",):
        return ("INC_R", R(ops[0]), 0, 0, -1)
    if m in ("dec",):
        return ("DEC_R", R(ops[0]), 0, 0, -1)
    if m == "neg":
        return ("NEG_R", R(ops[0]), 0, 0, -1)
    if m == "idiv" and len(ops) == 1 and ops[0].type == x86.X86_OP_REG:
        # divisor is the single explicit operand; edx:eax are implicit. Emit the
        # divisor in `src` so the interpreter's IDIV_R gadget reads it there.
        return ("IDIV_R", 0, R(ops[0]), 0, -1)

    return ("UNSUP", 0, 0, 0, -1)


def main():
    argv = [a for a in sys.argv[1:] if not a.startswith("--")]
    name = "program"
    if "--name" in sys.argv:
        name = sys.argv[sys.argv.index("--name") + 1]
    if len(argv) < 2:
        sys.exit(__doc__)
    text = open(argv[0], "rb").read()
    entry = int(argv[1], 0)

    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    md.detail = True
    insns = descend(text, entry, md)
    addr2idx = {ins.address: i for i, ins in enumerate(insns)}

    def norm(rec):
        # every emitted line has 7 numeric fields; src2/scale default for the
        # non-LEA ops that don't use them (scale=1 so it's never a zero divisor).
        op, dst, src, imm, tgt = rec[0], rec[1], rec[2], rec[3], rec[4]
        src2 = rec[5] if len(rec) > 5 else 0
        scale = rec[6] if len(rec) > 6 else 1
        return (op, dst, src, imm, tgt, src2, scale)

    lifted = [norm(lift_one(ins, md, addr2idx)) for ins in insns]
    entry_idx = addr2idx[entry]
    unsup = sum(1 for op, *_ in lifted if op == "UNSUP")

    out = sys.stdout
    out.write(f"SIGIL1 {name}\n")
    out.write(f"entry {entry_idx}\n")
    out.write(f"count {len(lifted)}\n")
    for i, ((op, dst, src, imm, tgt, src2, scale), ins) in enumerate(zip(lifted, insns)):
        out.write(f"{OPS[op]} {dst} {src} {imm} {tgt} {src2} {scale}"
                  f"\t; {i:>3} {ins.mnemonic} {ins.op_str}\n")
    sys.stderr.write(
        f"[lift] {name}: {len(lifted)} micro-ops, entry idx {entry_idx}, "
        f"{unsup} unsupported\n")


if __name__ == "__main__":
    main()
