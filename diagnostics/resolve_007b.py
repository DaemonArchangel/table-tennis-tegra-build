#!/usr/bin/env python3
"""Check 007B instruction from original NRO and resolve retained ELF privately."""
from pathlib import Path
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
pc = 0x9baa68
if data[0x10:0x14] != b"NRO0" or struct.unpack_from("<I", data, pc)[0] != 0xb8604a82:
    raise ValueError("007B NRO fault instruction mismatch")
prefix = "/opt/devkitpro/devkitA64/bin/aarch64-none-elf-"
addresses = [pc, 0x9baa30] + [x-4 for x in (0x85a904,0x162957c,0x538214,0xa62f2c,0x6ebf00,0x646ea8,0xc94e50,0x606760,0x13857f8)]
print(subprocess.check_output([prefix+"addr2line","-a","-f","-C","-e",str(elf),*[hex(x) for x in addresses]],text=True))
dis = subprocess.check_output([prefix+"objdump","-d","--start-address="+hex(pc-0x40),"--stop-address="+hex(pc+0x20),str(elf)],text=True)
print(dis)
if "b8604a82" not in dis:
    raise ValueError("007B ELF instruction mismatch")
print("TT_SYMBOLS PASS 007B retained artifact instruction")
