#!/usr/bin/env python3
"""Disassemble a region and list every RIP-relative rodata string it references."""
import sys, struct
from capstone import Cs, CS_ARCH_X86, CS_MODE_64

BIN = r"C:\Users\11090\Documents\deepseek-harness\default-workspace\cd2-analysis\layers\L2\clouddrive\clouddrive"
b = open(BIN, "rb").read()
md = Cs(CS_ARCH_X86, CS_MODE_64)
md.detail = True
RODATA = (0x2408000, 0x273cdf0)


def cstr(addr):
    if not (0 <= addr < len(b)):
        return None
    e = b.find(b"\0", addr, addr + 400)
    if e < 0:
        return None
    s = b[addr:e]
    try:
        t = s.decode("utf-8")
    except UnicodeDecodeError:
        return None
    return t if len(t) >= 3 and t.isprintable() else None


def show(start, size, label):
    print(f"\n===== {label}  0x{start:x} .. 0x{start+size:x}")
    seen = set()
    for insn in md.disasm(b[start:start + size], start):
        ann = ""
        for op in insn.operands:
            if op.type == 3 and op.mem.base == 41:
                ea = insn.address + insn.size + op.mem.disp
                s = cstr(ea)
                if s:
                    ann = f"   ; {s[:120]!r}"
                else:
                    ann = f"   ; -> 0x{ea:x}"
        print(f"  0x{insn.address:x}: {insn.mnemonic:<8} {insn.op_str}{ann}")


for spec in sys.argv[1:]:
    a, sz, lbl = spec.split(",")
    show(int(a, 0), int(sz, 0), lbl)
