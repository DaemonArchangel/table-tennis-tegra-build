#!/usr/bin/env python3
"""007B: narrowly diagnose the observed premature resource flag read.
Run only on a fresh, verified private generated tree. Do not modify the ZIP.
"""
import hashlib
from pathlib import Path
import sys

EDITS = (
    (
        "tabletennis_recomp.65.cpp",
        "1452df320ef482f343c3226810fce94aab5781ab71ddc996c0262e000d6bfedb",
        b"\t// lbz r7,179(r8)\n\tctx.r7.u64 = REX_LOAD_U8(ctx.r8.u32 + 179);",
        b"""\t// 007B: the preallocated object is constructed before its source pointer is bound.
\t// Preserve the pointer and the real load for all other values. Only the observed
\t// allocation poison selects the default (false) transform flag.
\tif (ctx.r8.u32 == 0xCDCDCDCDu) {
\t\tctx.r7.u64 = 0;
\t\tREXLOG_WARN("TT_007B constructor-unbound object={:08X} field={:08X} flag=0", ctx.r31.u32, ctx.r8.u32);
\t} else {
\t\tctx.r7.u64 = REX_LOAD_U8(ctx.r8.u32 + 179);
\t}""",
    ),
    (
        "tabletennis_recomp.62.cpp",
        "81c5138f7e65b066e062184902fd977114dcfe5d600fea0d794559e5372f78c3",
        b"\tREX_STORE_U32(ctx.r6.u32 + 824, ctx.r31.u32);",
        b"""\tREX_STORE_U32(ctx.r6.u32 + 824, ctx.r31.u32);
\t// Trace only the first 16 bindings; original stores are unchanged.
\t{
\t\tstatic std::atomic<unsigned> tt_binding_count{0};
\t\tif (tt_binding_count.fetch_add(1, std::memory_order_relaxed) < 16)
\t\t\tREXLOG_INFO("TT_007B source-bound object={:08X} source={:08X}", ctx.r6.u32, ctx.r31.u32);
\t}""",
    ),
)


def apply(folder):
    prepared = []
    for filename, expected, old, new in EDITS:
        path = folder / filename
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != expected:
            raise ValueError(f"Refusing to patch unexpected input: {filename}")
        if data.count(old) != 1:
            raise ValueError(f"Expected one instruction anchor: {filename}")
        prepared.append((path, data.replace(old, new, 1)))
    for path, data in prepared:
        path.write_bytes(data)
        print(f"TT_GAME PASS 007B patch {path.name} {hashlib.sha256(data).hexdigest()}")


if __name__ == "__main__":
    apply(Path(sys.argv[1]))
