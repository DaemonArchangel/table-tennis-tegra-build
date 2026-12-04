#!/usr/bin/env python3
"""Resolve 007D hot PCs and check retained NRO hash; 007D had no crash PC."""
from pathlib import Path
import hashlib
import subprocess
import sys
def one(root, name):
    found = list(root.rglob(name))
    if len(found) != 1:
        raise ValueError("Expected one "+name)
    return found[0]
elf_root, nro_root = map(Path,sys.argv[1:])
elf = one(elf_root, "tt-tegra-game")
nro = one(nro_root, "tt-tegra-game.nro")
data = nro.read_bytes()
if data[0x10:0x14] != b"NRO0" or hashlib.sha256(data).hexdigest() != one(elf_root,"nro-sha256.txt").read_text().split()[0]:
    raise ValueError("007D artifact hash/header mismatch")
if one(elf_root,"variant.txt").read_text().strip() != "007D":
    raise ValueError("Wrong variant")
prefix = "/opt/devkitpro/devkitA64/bin/aarch64-none-elf-"
groups = {
    "worker PC": [0xf5f254,0xf5f260,0xf5f27c,0xf5f274,0xf5f248,0xf5f22c,0xf5f284],
    "worker returns": [x-4 for x in (0xf5f1e8,0x5ef7a0,0x16d5564,0x694dd4,0x6b5470,0x107cadc,0xd0e804,0x768bd4,0x15b3e08,0x529c90)],
    "GPU wait returns": [x-4 for x in (0x1f4f6dc,0x1f5ab84,0x18c3c08,0x1bd8074,0x1bd8654,0x1bd9194,0x1bdaf30,0x1bcfcd4,0x1bcfd7c,0x1bc925c)],
}
for label, pcs in groups.items():
    print(label)
    print(subprocess.check_output([prefix+"addr2line","-a","-f","-C","-i","-e",str(elf),*[hex(x) for x in pcs]],text=True))
print(subprocess.check_output([prefix+"objdump","-d","-C","--start-address=0xf5f1a0","--stop-address=0xf5f310",str(elf)],text=True))
print("TT_SYMBOLS PASS 007D retained NRO hash and variant")
