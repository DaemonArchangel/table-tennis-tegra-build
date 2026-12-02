#!/usr/bin/env python3
"""007C: skip update of absent backing object, matching adjacent update guard."""
import hashlib
from pathlib import Path
import sys

def main(folder):
    p = folder / "tabletennis_recomp.20.cpp"
    data = p.read_bytes()
    if hashlib.sha256(data).hexdigest() != "2843e8274972ca119c86372cb35c7f6d1743f3f7901a1c8ec528bd911c65487b":
        raise ValueError("Unexpected 007C source file hash")
    start = data.index(b"DEFINE_REX_FUNC(sub_824145E0) {")
    end = data.index(b"\n}", start) + 2
    body = data[start:end]
    anchor = b"\t// lwz r3,4(r23)\n\tctx.r3.u64 = REX_LOAD_U32(ctx.r23.u32 + 4);\n\t// lwz r11,24(r3)"
    if body.count(anchor) != 1 or body.count(b"loc_82414B70:") != 1:
        raise ValueError("007C anchor/epilogue mismatch")
    new = anchor.replace(b"\n\t// lwz r11,24(r3)", b"""
\t// 007C: the sibling update already handles an absent backing object.
\tif (ctx.r3.u32 == 0) {
\t\tstatic std::atomic<unsigned> tt_null_updates{0};
\t\tif (tt_null_updates.fetch_add(1, std::memory_order_relaxed) < 16)
\t\t\tREXLOG_WARN("TT_007C missing-backing object={:08X} skip update", ctx.r23.u32);
\t\tgoto loc_82414B70;
\t}
\t// lwz r11,24(r3)""")
    p.write_bytes(data[:start] + body.replace(anchor, new, 1) + data[end:])
    print("TT_GAME PASS 007C guarded update")

if __name__ == "__main__":
    main(Path(sys.argv[1]))
