#!/usr/bin/env python3
"""Compare original and rebuilt NRO code, then resolve 007A fault and frames.
Private build diagnostics only. Never publish the resulting ELF or disassembly.
"""
from pathlib import Path
import hashlib
import struct
import subprocess
import sys

BASELINE = "1af7c4cd09559dc87c0d227d155fd158caec7de3"
PC = 0x13f0100
LR = 0x13eff30
INSN = 0x38604a80
FRAMES = [0xf26388, 0xdced38, 0xab132c, 0x1864fe4, 0x7cfe20,
          0x886640, 0x6eb480, 0x646ea8, 0xc94e50, 0x606760, 0x138571c,
          0x2df940, 0x2dbe78, 0x163900, 0x1f5d3b4, 0x1f4fa88]
BIN = Path("/opt/devkitpro/devkitA64/bin")


def code(path):
    b = path.read_bytes()
    if b[0x10:0x14] != b"NRO0":
        raise ValueError("Invalid NRO header")
    off, size = struct.unpack_from("<II", b, 0x20)
    if off != 0 or size < PC + 4 or size > len(b):
        raise ValueError("Unexpected NRO text layout")
    return b[off:off+size]


def tool(name, *args):
    return subprocess.check_output([str(BIN / ("aarch64-none-elf-" + name)),
                                    *map(str, args)], text=True)


def main():
    work = Path(sys.argv[1])
    ref = sys.argv[2]
    if ref != BASELINE:
        print("007A offsets only apply to the original baseline source. ELF retained for new faults.")
        return
    elf = work / "build/tt-tegra-game"
    rebuilt = code(work / "build/tt-tegra-game.nro")
    old = work / "original/tt-tegra-game.nro"
    rebuilt_word = struct.unpack_from("<I", rebuilt, PC)[0]
    print(f"007A expected word {INSN:08x}, rebuilt {rebuilt_word:08x}")
    exact = False
    if old.is_file():
        original = code(old)
        original_word = struct.unpack_from("<I", original, PC)[0]
        exact = original[0x80:] == rebuilt[0x80:] and original_word == INSN
        print(f"Original fault word {original_word:08x}")
        print("Original text SHA256:", hashlib.sha256(original[0x80:]).hexdigest())
        print("Rebuilt text SHA256:", hashlib.sha256(rebuilt[0x80:]).hexdigest())
    print("TT_SYMBOLS " + ("PASS exact-baseline-text" if exact else
                          "UNVERIFIED baseline-text; treat symbols as provisional"))
    if rebuilt_word != INSN:
        print("Fault instruction differs: do not use the rebuilt PC as an exact mapping.")
    for label, addr in [("PC", PC), ("LR", LR)] + [
            (f"frame {i} return-4", addr-4) for i, addr in enumerate(FRAMES)]:
        print(f"{label} {addr:#x}")
        print(tool("addr2line", "-f", "-C", "-i", "-e", elf, hex(addr)).rstrip())
    print("Fault neighborhood (private):")
    print(tool("objdump", "-d", "-C", "--start-address="+hex(PC-0x60),
               "--stop-address="+hex(PC+0x30), elf))
    print("Caller neighborhood (private):")
    print(tool("objdump", "-d", "-C", "--start-address="+hex(LR-0x40),
               "--stop-address="+hex(LR+0x20), elf))


if __name__ == "__main__":
    main()
