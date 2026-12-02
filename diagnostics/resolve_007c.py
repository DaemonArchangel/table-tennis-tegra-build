#!/usr/bin/env python3
"""Resolve captured 007C offsets against the actual retained build, not a rebuild."""
from pathlib import Path
import hashlib
import re
import struct
import subprocess
import sys

def one(root, name):
    paths = list(root.rglob(name))
    if len(paths) != 1:
        raise ValueError("Expected one " + name)
    return paths[0]

elf = one(Path(sys.argv[1]), "tt-tegra-game")
nro = one(Path(sys.argv[2]), "tt-tegra-game.nro")
data = nro.read_bytes()
pc = 0xc00dbc
if data[0x10:0x14] != b"NRO0" or struct.unpack_from("<I", data, pc)[0] != 0xb8614a80:
    raise ValueError("007C NRO instruction mismatch")
manifest = one(Path(sys.argv[1]), "nro-sha256.txt").read_text().split()[0]
if hashlib.sha256(data).hexdigest() != manifest:
    raise ValueError("007C NRO artifact hash mismatch")
prefix = "/opt/devkitpro/devkitA64/bin/aarch64-none-elf-"
def cmd(name, *args):
    return subprocess.check_output([prefix+name, *map(str,args)], text=True)
def disasm(start, end):
    return cmd("objdump", "-d", "-C", "--start-address="+hex(start), "--stop-address="+hex(end), elf)
fault = disasm(pc-0x40, pc+0x40)
if not re.search(r"(?m)^\s*c00dbc:\s+b8614a80\b", fault):
    raise ValueError("007C ELF fault word mismatch")
print("TT_SYMBOLS PASS 007C NRO hash and fault instruction")
groups = {
    "crash PC": [pc],
    "crash returns": [x-4 for x in (0xc00cec,0x85af30,0x1629660,0x538214,0xa63010,0x6ebf00,0x646ea8,0xc94f34,0x606760,0x13858dc)],
    "worker hot PCs": [0xf5f104,0xf5f0dc,0xf5f124,0xf5f110,0xf5f12c,0xf5f0f8,0xf5f134],
    "worker call chain": [x-4 for x in (0xf5f098,0x5ef7a0,0x16d5414,0x694dd4,0x6b5470,0x107c98c,0xd0e6b4,0x768bd4,0x15b3cb8,0x529c90,0xa4d668)],
    "movie main thread PCs": [0x134357c,0x11bbcf4,0x13434ec,0x776e98,0x12eb7ec,0x5eabcc,0x134353c,0x12eb8a4,0x168124,0x11491b0],
    "GPU wait chain": [x-4 for x in (0x1f4f1dc,0x1f5a684,0x18c3738,0x1bd7b74,0x1bd8154,0x1bd8c94,0x1bdaa30,0x1bcf7d4,0x1bcf87c,0x1bc8d5c)],
    "audio PCs": [0x142ab70,0x1429d58,0x142a3d4,0x1426268,0x1523630],
}
for label, addresses in groups.items():
    print("\n"+label)
    print(cmd("addr2line","-a","-f","-C","-i","-e",elf,*[hex(x) for x in addresses]))
print("\nCrash disassembly\n"+fault)
print("\nWorker hot loop disassembly\n"+disasm(0xf5f050,0xf5f1c0))
