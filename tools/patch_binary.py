#!/usr/bin/env python3
"""Apply the CloudDrive2 v1.2.0 unlock patch to the official linux-x86_64 binary.

    python3 tools/patch_binary.py official/clouddrive out/clouddrive

The patch table (patches/patch_table.json) is a byte-for-byte record of what the
shipped `imjix/clouddrive2-unlocked` image changed relative to the official build:

  * 13 sites inside one licence/membership function cluster in .text
  * 1 byte inside a .rodata string (disables the self-update check)

Every entry carries the original bytes, so the script refuses to write a file when
the input is not the exact build the patch was made for (SHA-256 is checked too).
"""
import argparse
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TABLE = os.path.join(HERE, "..", "patches", "patch_table.json")


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("input", help="official clouddrive binary (1.2.0 linux x86_64)")
    ap.add_argument("output", help="where to write the patched binary")
    ap.add_argument("--table", default=TABLE)
    ap.add_argument("--force", action="store_true", help="skip the base SHA-256 check")
    args = ap.parse_args()

    table = json.load(open(args.table, encoding="utf-8"))
    data = open(args.input, "rb").read()
    print(f"input  : {args.input}  ({len(data)} bytes)")
    print(f"sha256 : {sha256(data)}")

    if not args.force and sha256(data) != table["base_sha256"]:
        print(f"[!] input does not match the expected official build\n"
              f"    expected {table['base_sha256']}\n"
              f"    pass --force to patch anyway (offsets will very likely be wrong)")
        return 2

    buf = bytearray(data)
    for p in table["patches"]:
        off = int(p["offset"], 16)
        orig = bytes.fromhex(p["original"])
        new = bytes.fromhex(p["patched"])
        cur = bytes(buf[off:off + len(orig)])
        if cur != orig:
            print(f"[!] 0x{off:x}: bytes do not match the table ({cur.hex()} != {orig.hex()})")
            return 3
        buf[off:off + len(new)] = new
        print(f"  patched 0x{off:x}  {orig.hex()} -> {new.hex()}   ; {p['note']}")

    out = bytes(buf)
    print(f"output : {sha256(out)}")
    expected = table["patched_sha256"]
    if sha256(out) != expected:
        print(f"[!] result hash differs from the recorded patched build ({expected})")
        return 4
    if os.path.exists(args.output) and not args.force:
        print(f"[!] {args.output} exists; pass --force to overwrite")
        return 5
    with open(args.output, "wb") as f:
        f.write(out)
    print(f"written: {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
