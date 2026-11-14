#!/usr/bin/env python3
"""Minimal Mach-O (x86_64 / arm64, 64-bit, thin) reader: segments, sections, symbols."""
import struct

LC_SEGMENT_64 = 0x19
LC_SYMTAB = 0x2
LC_DYLD_CHAINED_FIXUPS = 0x80000034
MH_MAGIC_64 = 0xfeedfacf


class Segment:
    def __init__(self, name, vmaddr, vmsize, fileoff, filesize, prot, sections):
        self.name, self.vmaddr, self.vmsize = name, vmaddr, vmsize
        self.fileoff, self.filesize, self.prot, self.sections = fileoff, filesize, prot, sections


class MachO:
    def __init__(self, path):
        self.path = path
        d = self.data = open(path, "rb").read()
        magic, cputype, _, _, ncmds, _, _, _ = struct.unpack_from("<IiiIIIII", d, 0)
        if magic != MH_MAGIC_64:
            raise ValueError("not a thin 64-bit little-endian Mach-O")
        self.cputype = cputype
        self.segments, self.symbols = [], {}
        off = 32
        symtab = None
        self.fixups_cmd = None
        for _ in range(ncmds):
            cmd, size = struct.unpack_from("<II", d, off)
            if cmd == LC_SEGMENT_64:
                name = d[off + 8:off + 24].split(b"\0")[0].decode()
                vmaddr, vmsize, fileoff, filesize, _, initprot, nsects, _ = struct.unpack_from("<QQQQiiII", d, off + 24)
                secs = []
                so = off + 72
                for _ in range(nsects):
                    sn = d[so:so + 16].split(b"\0")[0].decode()
                    addr, ssize, soff = struct.unpack_from("<QQI", d, so + 32)
                    secs.append((sn, addr, ssize, soff))
                    so += 80
                self.segments.append(Segment(name, vmaddr, vmsize, fileoff, filesize, initprot, secs))
            elif cmd == LC_DYLD_CHAINED_FIXUPS:
                self.fixups_cmd = struct.unpack_from("<II", d, off + 8)
            elif cmd == LC_SYMTAB:
                symtab = struct.unpack_from("<IIII", d, off + 8)
            off += size
        if symtab:
            symoff, nsyms, stroff, strsize = symtab
            for i in range(nsyms):
                n_strx, n_type, n_sect, n_desc, n_value = struct.unpack_from("<IBBHQ", d, symoff + 16 * i)
                if n_type & 0xe0 or (n_type & 0xe) != 0xe:   # stab / not defined-in-section
                    continue
                nm = d[stroff + n_strx:stroff + strsize].split(b"\0")[0].decode()
                self.symbols[nm] = n_value

    def loadable(self):
        """Segments that must exist in memory (everything but __PAGEZERO/__LINKEDIT)."""
        return [s for s in self.segments if s.name not in ("__PAGEZERO", "__LINKEDIT")]

    def seg_bytes(self, seg):
        b = bytearray(seg.vmsize)
        fs = min(seg.filesize, seg.vmsize)
        b[:fs] = self.data[seg.fileoff:seg.fileoff + fs]
        return bytes(b)

    def text_section(self):
        for s in self.segments:
            for (sn, addr, size, off) in s.sections:
                if s.name == "__TEXT" and sn == "__text":
                    return addr, size
        raise KeyError("__text")

    # ---- dyld chained fixups -------------------------------------------------
    def chained_fixups(self):
        """Parse LC_DYLD_CHAINED_FIXUPS (pointer formats 2 and 6, as emitted for x86_64).
        Returns (rebases, binds): rebases = [(slot_va, target_va)], binds = [(slot_va, ordinal)]."""
        if not self.fixups_cmd:
            return [], []
        d = self.data
        dataoff, datasize = self.fixups_cmd
        hdr = d[dataoff:dataoff + datasize]
        _, starts_off, _, _, _, _, _ = struct.unpack_from("<IIIIIII", hdr, 0)
        seg_count = struct.unpack_from("<I", hdr, starts_off)[0]
        base = min(s.vmaddr for s in self.segments if s.name != "__PAGEZERO")
        rebases, binds = [], []
        for si in range(seg_count):
            so = struct.unpack_from("<I", hdr, starts_off + 4 + 4 * si)[0]
            if so == 0:
                continue
            o = starts_off + so
            size, page_size, fmt, seg_off, maxp, page_count = struct.unpack_from("<IHHQIH", hdr, o)
            if fmt not in (2, 6):
                raise ValueError(f"unsupported chained pointer format {fmt}")
            starts = struct.unpack_from(f"<{page_count}H", hdr, o + 22)
            for pg, st in enumerate(starts):
                if st == 0xFFFF:
                    continue
                if st & 0x8000:
                    raise ValueError("multi-start chained fixup pages unsupported")
                slot = base + seg_off + pg * page_size + st
                while True:
                    foff = self.va_to_fileoff(slot)
                    v = struct.unpack_from("<Q", d, foff)[0]
                    nxt = (v >> 51) & 0xFFF
                    if (v >> 63) & 1:
                        binds.append((slot, v & 0xFFFFFF))
                    else:
                        target = v & 0xFFFFFFFFF
                        high8 = (v >> 36) & 0xFF
                        if high8:
                            raise ValueError("chained rebase with high8 tag unsupported")
                        rebases.append((slot, target if fmt == 2 else base + target))
                    if nxt == 0:
                        break
                    slot += nxt * 4
        return rebases, binds

    def va_to_fileoff(self, va):
        for s in self.segments:
            if s.vmaddr <= va < s.vmaddr + s.filesize and s.name != "__PAGEZERO":
                return s.fileoff + (va - s.vmaddr)
        raise ValueError(f"va 0x{va:x} not file-backed")
