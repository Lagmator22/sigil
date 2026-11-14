#!/usr/bin/env python3
"""
SIGIL3 static recompiler: lifted .sg3 micro-op program -> C++ source header.

Reads a SIGIL3 binary (.sg3) produced by analyzer/lift_x64.py and emits one
specialized C++ function per kernel entry (aot_<entry>), calling the exact same
`sg_op_*` functions from interp/sigil_semantics.h with constant `sg_insn`
records. Compiling the emitted C++ with clang++ -O2 performs partial evaluation
of the SIGIL interpreter over each guest function (eliminating dispatch overhead,
materializing registers/flags in host registers, and enabling dead-flag
elimination and loop optimization), with zero executable memory created at run
time.

Usage:
  aot_emit.py <input.sg3> -o <output.h>
"""
import argparse
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OPS_DEF = os.path.join(HERE, "..", "interp", "sigil_ops.def")


def load_ops():
    src = open(OPS_DEF).read()
    src = re.sub(r"/\*.*?\*/", "", src, flags=re.S)
    ops = []
    for m in re.finditer(r"\b(SG[WC]?)\((\w+)\)", src):
        ops.append((m.group(1), m.group(2)))
    return ops


class Insn:
    __slots__ = ("op", "w", "w2", "cc", "d", "s", "base", "idx", "scale", "flags", "tgt", "disp", "imm")

    def __init__(self, tup):
        (self.op, self.w, self.w2, self.cc, self.d, self.s,
         self.base, self.idx, self.scale, self.flags, _pad,
         self.tgt, self.disp, self.imm) = tup


class Reader:
    def __init__(self, data):
        self.data = data
        self.pos = 0

    def unpack(self, fmt):
        sz = struct.calcsize(fmt)
        if self.pos + sz > len(self.data):
            raise ValueError("truncated .sg3 file")
        val = struct.unpack_from(fmt, self.data, self.pos)
        self.pos += sz
        return val

    def bytes(self, n):
        if self.pos + n > len(self.data):
            raise ValueError("truncated .sg3 file")
        b = self.data[self.pos:self.pos + n]
        self.pos += n
        return b


def load_sg3(path):
    r = Reader(open(path, "rb").read())
    if r.bytes(8) != b"SIGIL3\0\0":
        raise ValueError(f"{path}: bad SIGIL3 magic")
    ver, n, nent, nseg, ntab, nstr, nmap = r.unpack("<IIIIIII")
    if ver != 3:
        raise ValueError(f"{path}: unsupported version {ver}")
    _lo, _hi, _text_lo, _text_hi = r.unpack("<QQQQ")
    insns = [Insn(r.unpack("<HBBBBBBBBBBiqq")) for _ in range(n)]
    addrs = list(r.unpack(f"<{n}Q")) if n else []
    entries = {}
    for _ in range(nent):
        (elen,) = r.unpack("<I")
        name = r.bytes(elen).decode()
        (eidx,) = r.unpack("<I")
        entries[name] = eidx
    for _ in range(nseg):
        _va, _msz, fsz = r.unpack("<QQQ")
        r.bytes(fsz)
    (nrb,) = r.unpack("<I")
    r.bytes(nrb * 8)
    (nb,) = r.unpack("<I")
    r.bytes(nb * 12)
    tables = []
    for _ in range(ntab):
        (c,) = r.unpack("<I")
        tables.append(list(r.unpack(f"<{c}I")) if c else [])
    strs = []
    for _ in range(nstr):
        (slen,) = r.unpack("<I")
        strs.append(r.bytes(slen).decode(errors="replace"))
    codemap = {}
    for _ in range(nmap):
        va, idx = r.unpack("<QI")
        codemap[va] = idx
    return insns, addrs, entries, tables, strs, codemap


def u64_lit(v):
    return f"0x{v & 0xffffffffffffffff:x}ull"


def i64_expr(v, reloc, delta_var="delta"):
    if reloc:
        return f"((int64_t)({u64_lit(v)} + {delta_var}))"
    if v == -(1 << 63):
        return "INT64_MIN"
    return f"{v}ll"


def insn_init(in_, ops, add_reloc=True):
    _kind, name = ops[in_.op]
    disp_c = i64_expr(in_.disp, add_reloc and (in_.flags & 1))
    imm_c = i64_expr(in_.imm, add_reloc and (in_.flags & 2))
    return (f"{{ OP_{name}, {in_.w}, {in_.w2}, {in_.cc}, {in_.d}, {in_.s}, "
            f"{in_.base}, {in_.idx}, {in_.scale}, {in_.flags}, 0, {in_.tgt}, "
            f"{disp_c}, {imm_c} }}")


def direct_reach(roots, insns, ops, tables):
    n = len(insns)
    seen = set()
    st = list(roots)
    has_unrec_ind = False
    while st:
        i = st.pop()
        if i in seen or not (0 <= i < n):
            continue
        seen.add(i)
        r = insns[i]
        _k, nm = ops[r.op]
        if nm == "JMP":
            st.append(r.tgt)
        elif nm == "JCC":
            st.append(r.tgt)
            st.append(i + 1)
        elif nm == "CALL_D":
            st.append(r.tgt)
            st.append(i + 1)
        elif nm in ("JMP_IND_R", "JMP_IND_M"):
            if r.tgt >= 0:
                st.extend(tables[r.tgt])
            else:
                has_unrec_ind = True
        elif nm in ("CALL_IND_R", "CALL_IND_M"):
            has_unrec_ind = True
            st.append(i + 1)
        elif nm in ("RET", "UNSUP"):
            pass
        else:
            st.append(i + 1)
    return seen, has_unrec_ind


def emit(sg3_path, out_path):
    ops = load_ops()
    insns, addrs, entries, tables, _strs, codemap = load_sg3(sg3_path)
    n = len(insns)

    # Precompute direct reachability per entry so functions with unrecovered
    # indirect branches pull in orphan blocks/helpers without duplicating all
    # unrelated sibling kernels (e.g., in isa.sg3).
    entry_reach = {}
    for ename, eidx in entries.items():
        entry_reach[ename] = direct_reach([eidx], insns, ops, tables)

    all_other_cache = {}
    for ename in entries:
        other = set()
        for oname, (oreach, _) in entry_reach.items():
            if oname != ename:
                other |= oreach
        all_other_cache[ename] = other

    lines = []
    w = lines.append
    w("// Auto-generated by recompiler/aot_emit.py. Do not edit.")
    w("#ifndef SG_AOT_HELPERS")
    w("#define SG_AOT_HELPERS")
    w("static uint64_t g_aot_fault_va = 0;")
    w("static void __attribute__((noreturn)) sg_aot_unsup(uint64_t msg_idx) {")
    w("    fprintf(stderr, \"sigil-aot: UNSUP executed (str %llu)\\n\", (unsigned long long)msg_idx);")
    w("    _exit(2);")
    w("}")
    w("static void __attribute__((noreturn)) sg_aot_bad_target(uint64_t va) {")
    w("    fprintf(stderr, \"sigil-aot: FATAL: indirect transfer to unknown guest address 0x%llx\\n\", (unsigned long long)va);")
    w("    _exit(70);")
    w("}")
    w("#endif")
    w("")

    sorted_entries = sorted(entries.items(), key=lambda kv: kv[1])
    for ename, eidx in sorted_entries:
        reach, has_unrec_ind = entry_reach[ename]
        if has_unrec_ind:
            # Exclude the trailing sentinel guard at n - 1 unless directly reached;
            # include any non-entry helper / label blocks not owned by other entries.
            orphans = {i for i in range(max(0, n - 1)) if i not in all_other_cache[ename]}
            reach, _ = direct_reach(list(reach | orphans), insns, ops, tables)

        sorted_reach = sorted(reach)
        labels = {eidx}
        ret_map = {}   # guest ret VA -> target micro-op index

        for i in sorted_reach:
            r = insns[i]
            _k, nm = ops[r.op]
            if nm in ("JMP", "JCC", "CALL_D"):
                labels.add(r.tgt)
            if nm in ("CALL_D", "CALL_IND_R", "CALL_IND_M"):
                ret_va = r.imm & 0xffffffffffffffff
                ret_idx = codemap.get(ret_va, i + 1)
                if ret_idx in reach:
                    ret_map[ret_va] = ret_idx
                    labels.add(ret_idx)
                elif i + 1 in reach:
                    labels.add(i + 1)
            if nm in ("JMP_IND_R", "JMP_IND_M") and r.tgt >= 0:
                for t in tables[r.tgt]:
                    labels.add(t)

        # Map of all valid instruction starts inside this function's reachable set
        reach_codemap = {}
        if has_unrec_ind:
            for va, idx in sorted(codemap.items()):
                if idx in reach and idx < n - 1:
                    reach_codemap[va] = idx
                    labels.add(idx)

        w(f"static uint64_t aot_{ename}(uint8_t *buf, uint64_t n, uint64_t seed, const uint64_t delta, uint64_t stack_top) {{")
        w("    sg_state S;")
        w("    memset(&S, 0, sizeof S);")
        w("    S.r[7] = (uint64_t)buf; S.r[6] = n; S.r[2] = seed;")
        w("    S.r[4] = stack_top;")
        w("    sg_push(&S, 0xDEAD0000DEAD0000ull);")
        w(f"    goto L_{eidx};")

        for pos, i in enumerate(sorted_reach):
            r = insns[i]
            kind, nm = ops[r.op]
            if i in labels:
                w(f"L_{i}: ;")

            if nm == "NOP":
                pass
            elif nm == "UNSUP":
                w(f"    sg_aot_unsup({u64_lit(r.imm)});")
            elif nm == "JMP":
                w(f"    goto L_{r.tgt};")
            elif nm == "JCC":
                w(f"    if (sg_cond(&S, {r.cc})) goto L_{r.tgt};")
            elif nm == "CALL_D":
                push_v = f"((uint64_t)({u64_lit(r.imm)} + delta))" if (r.flags & 2) else u64_lit(r.imm)
                w(f"    sg_push(&S, {push_v}); goto L_{r.tgt};")
            elif nm in ("CALL_IND_R", "CALL_IND_M"):
                push_v = f"((uint64_t)({u64_lit(r.imm)} + delta))" if (r.flags & 2) else u64_lit(r.imm)
                if nm == "CALL_IND_R":
                    w(f"    {{ uint64_t v_ = S.r[{r.s}]; sg_push(&S, {push_v}); uint64_t va_ = v_ - delta; switch (va_) {{")
                else:
                    w(f"    {{ const sg_insn in_ = {insn_init(r, ops)}; uint64_t v_ = sg_ld(sg_ea(&S, &in_), 8); sg_push(&S, {push_v}); uint64_t va_ = v_ - delta; switch (va_) {{")
                for va, tidx in sorted(reach_codemap.items()):
                    w(f"        case {u64_lit(va)}: goto L_{tidx};")
                w("        default: sg_aot_bad_target(va_);")
                w("    } }")
            elif nm in ("JMP_IND_R", "JMP_IND_M"):
                if r.tgt >= 0 and not has_unrec_ind:
                    tmap = {addrs[t]: t for t in tables[r.tgt] if t in reach}
                else:
                    tmap = reach_codemap
                if nm == "JMP_IND_R":
                    w(f"    {{ uint64_t va_ = S.r[{r.s}] - delta; switch (va_) {{")
                else:
                    w(f"    {{ const sg_insn in_ = {insn_init(r, ops)}; uint64_t va_ = sg_ld(sg_ea(&S, &in_), 8) - delta; switch (va_) {{")
                for va, tidx in sorted(tmap.items()):
                    w(f"        case {u64_lit(va)}: goto L_{tidx};")
                w("        default: sg_aot_bad_target(va_);")
                w("    } }")
            elif nm == "RET":
                w("    { uint64_t v_ = sg_pop(&S); if (v_ == 0xDEAD0000DEAD0000ull) return S.r[0];")
                w("      uint64_t va_ = v_ - delta; switch (va_) {")
                for va, tidx in sorted(ret_map.items()):
                    w(f"        case {u64_lit(va)}: goto L_{tidx};")
                w("        default: sg_aot_bad_target(va_);")
                w("    } }")
            else:
                if nm in ("DIV_R", "DIV_M", "IDIV_R", "IDIV_M"):
                    w(f"    g_aot_fault_va = {u64_lit(addrs[i])};")
                init = insn_init(r, ops)
                if kind == "SGW":
                    w(f"    {{ const sg_insn in_ = {init}; sg_op_{nm}(&S, &in_, {r.w}); }}")
                else:
                    w(f"    {{ const sg_insn in_ = {init}; sg_op_{nm}(&S, &in_); }}")

            # Fall through if next reachable record isn't i + 1
            if nm not in ("JMP", "RET", "UNSUP", "JMP_IND_R", "JMP_IND_M", "CALL_D", "CALL_IND_R", "CALL_IND_M"):
                nxt = sorted_reach[pos + 1] if pos + 1 < len(sorted_reach) else -1
                if nxt != i + 1 and (i + 1) in reach:
                    w(f"    goto L_{i + 1};")

        w("}")
        w("")

    w("typedef uint64_t (*aot_fn)(uint8_t *, uint64_t, uint64_t, uint64_t, uint64_t);")
    w("struct aot_ent { const char *name; aot_fn fn; };")
    w("static const struct aot_ent AOT_ENTRIES[] = {")
    for ename, _ in sorted_entries:
        w(f'    {{ "{ename}", aot_{ename} }},')
    w("};")
    w(f"#define N_AOT_ENTRIES {len(sorted_entries)}")

    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with open(out_path, "w") as f:
        f.write("\n".join(lines) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("sg3", help="input SIGIL3 .sg3 binary")
    ap.add_argument("-o", "--out", required=True, help="output C++ header path")
    a = ap.parse_args()
    emit(a.sg3, a.out)


if __name__ == "__main__":
    main()
