#!/usr/bin/env python3
"""Byte-level diff of two binaries: prints changed ranges with context and maps
the changed file offsets into ELF virtual addresses / function ranges."""
import sys, os, struct


def diff_ranges(a, b, maxranges=40):
    if len(a) != len(b):
        print(f"[!] size differs: {len(a)} vs {len(b)}")
    n = min(len(a), len(b))
    out = []
    i = 0
    while i < n and len(out) < maxranges:
        if a[i] != b[i]:
            s = i
            j = i
            # group changes separated by < 16 identical bytes
            last = i
            while j < n and (a[j] != b[j] or j - last < 16):
                if a[j] != b[j]:
                    last = j
                j += 1
            out.append((s, last + 1))
            i = last + 1
        else:
            i += 1
    return out


def fdes(path):
    """Parse .eh_frame_hdr -> list of (func_start, func_end) via FDE table."""
    b = open(path, "rb").read()
    e_shoff = struct.unpack_from("<Q", b, 0x28)[0]
    e_shentsize = struct.unpack_from("<H", b, 0x3A)[0]
    e_shnum = struct.unpack_from("<H", b, 0x3C)[0]
    e_shstrndx = struct.unpack_from("<H", b, 0x3E)[0]
    sh = []
    for k in range(e_shnum):
        o = e_shoff + k * e_shentsize
        sh.append(struct.unpack_from("<IIQQQQIIQQ", b, o))
    stroff = sh[e_shstrndx][4]
    names = {}
    for row in sh:
        nm, off = row[0], row[4]
        e = b.index(b"\0", stroff + nm)
        names[b[stroff + nm:e].decode()] = row
    if ".eh_frame_hdr" not in names:
        return []
    _, _, _, addr, off, size, _, _, _, _ = names[".eh_frame_hdr"]
    ver, enc = b[off], b[off + 1]
    ptr = struct.unpack_from("<i", b, off + 4)[0]
    cnt_ptr, cnt_data = struct.unpack_from("<ii", b, off + 8)
    table = off + 12
    out = []
    for k in range(cnt_data):
        p = table + 8 * k
        loc = struct.unpack_from("<i", b, p)[0] + off
        fde = struct.unpack_from("<i", b, p + 4)[0] + off
        try:
            # CIE pointer then range
            length = struct.unpack_from("<I", b, fde)[0]
            cie_ptr = struct.unpack_from("<I", b, fde + 4)[0]
            start = struct.unpack_from("<Q", b, fde + 8)[0]
            rng = struct.unpack_from("<Q", b, fde + 16)[0]
            out.append((start, start + rng))
        except Exception:
            continue
    out.sort()
    return out


def map_offsets(path, ranges):
    """Map file offset -> (vaddr, function range). For ET_EXEC here .text offset==vaddr."""
    b = open(path, "rb").read()
    secs = fdes(path)
    for s, e in ranges:
        print(f"\n=== file 0x{s:x}-0x{e:x}  ({e-s} bytes) ===")
        print(f"  orig: {b' '.join(b[s:min(e, s+64)].hex().encode().split())}")
        pa = open(sys.argv[2], "rb").read()
        print(f"  patc: {b' '.join(pa[s:min(e, s+64)].hex().encode().split())}")
        sec = secs[0] if secs else (0, 0)
        hit = [r for r in secs if r[0] <= s < r[1]]
        print(f"  function: {hit[0] if hit else 'unknown (not covered by FDE)'}")
        ctx = b[max(0, s - 32):min(len(b), e + 32)]
        print("  orig ctx:", ctx.decode("latin1").replace("\n", ".")[:160])


def main():
    p1, p2 = sys.argv[1], sys.argv[2]
    a, b = open(p1, "rb").read(), open(p2, "rb").read()
    print(f"A={p1} ({len(a)} bytes)\nB={p2} ({len(b)} bytes)")
    rs = diff_ranges(a, b)
    print(f"\n{len(rs)} diff range(s)")
    for s, e in rs:
        print(f"  0x{s:x} .. 0x{e:x}  ({e - s} bytes)")
    map_offsets(p1, rs)


if __name__ == "__main__":
    main()
