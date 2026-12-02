#!/usr/bin/env python3
"""007D: do not dispatch a network service update when required service is absent.
Private experiment, not a fake successful service or a generic null-read bypass.
"""
import hashlib
from pathlib import Path
import sys

def apply(folder):
    specs = [
        ("tabletennis_recomp.30.cpp",
         "eaac8df607529da596b069f19b4a02c7bb792d2014faa6fbdaa3df90efe18334",
         "sub_8236A7D8",
         "\t// mr r28,r3\n\tctx.r28.u64 = ctx.r3.u64;\n\t// lbz r9,84(r28)",
         """\t// mr r28,r3
\tctx.r28.u64 = ctx.r3.u64;
\t// The service-mode flag may survive failed initialization or shutdown.
\t// Do not execute either service-dependent dispatch path without its object.
\tif ((REX_LOAD_U8(ctx.r28.u32 + 84) & 0x80u) &&
\t    REX_LOAD_U32(ctx.r28.u32 + 72) == 0) {
\t\tstatic std::atomic<unsigned> tt_unavailable{0};
\t\tif (tt_unavailable.fetch_add(1, std::memory_order_relaxed) < 16)
\t\t\tREXLOG_WARN("TT_007D unavailable-network-update manager={:08X} socket={:08X} state={:08X} flags={:02X}", ctx.r28.u32, REX_LOAD_U32(ctx.r28.u32 + 64), REX_LOAD_U32(ctx.r28.u32 + 68), unsigned(REX_LOAD_U8(ctx.r28.u32 + 84)));
\t\tgoto loc_8236AD24;
\t}
\t// lbz r9,84(r28)"""),
        ("tabletennis_recomp.84.cpp",
         "9b8c44c58429a797e94565eb731a8cc390aba7809f37a70771fb611d73eef6ed",
         "sub_8236A4D0",
         "\tctx.lr = 0x8236A66C;\n\tsub_8256BA00(ctx, base);",
         """\tctx.lr = 0x8236A66C;
\tsub_8256BA00(ctx, base);
\tREXLOG_INFO("TT_007D network-service-create result={:08X} manager={:08X} service={:08X} auxiliary={:08X}", ctx.r3.u32, ctx.r31.u32, REX_LOAD_U32(ctx.r31.u32 + 72), REX_LOAD_U32(ctx.r31.u32 + 76));"""),
    ]
    prepared = []
    for filename, expected, function, old, new in specs:
        path = folder / filename
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != expected:
            raise ValueError("Unexpected source hash: " + filename)
        start = data.index(("DEFINE_REX_FUNC(" + function + ") {").encode())
        end = data.index(b"\n}", start) + 2
        body = data[start:end]
        if body.count(old.encode()) != 1:
            raise ValueError("Unexpected function anchor: " + function)
        if function == "sub_8236A7D8" and body.count(b"loc_8236AD24:") != 1:
            raise ValueError("Missing verified stack restoration epilogue")
        prepared.append((path, data[:start] + body.replace(old.encode(), new.encode(), 1) + data[end:]))
    for path, data in prepared:
        path.write_bytes(data)
        print("TT_GAME PASS 007D " + path.name)

if __name__ == "__main__":
    apply(Path(sys.argv[1]))
