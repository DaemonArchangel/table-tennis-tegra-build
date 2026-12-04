#!/usr/bin/env python3
"""008C: explicit build-time treatment, independent of flag files.

Only OnPrimaryBufferEnd's optional auto-submit is bypassed. All mandatory
submission and completion paths are unchanged. 008B is the reference build.
"""
from pathlib import Path
import sys

def one(text, old, new):
    if text.count(old) != 1:
        raise ValueError("Unexpected 008C anchor: " + old[:100])
    return text.replace(old, new, 1)

p = Path(sys.argv[1])
s = p.read_text()
s = one(s, "std::atomic<int> g_tt_gpu_mode{-1}, g_tt_batch_mode{-1};",
"""std::atomic<int> g_tt_gpu_mode{-1}, g_tt_batch_mode{-1};
std::atomic<u64> g_tt_primary_end_skipped{0};""")
s = one(s, """bool TtBatchPrimaryEnabled() {
  static const bool enabled = [] {
    const auto path = std::string(RexSwitchLogDir()) + "tt_batch_primary.flag";
    FILE* f = std::fopen(path.c_str(), "r");
    const bool enabled = f != nullptr;
    if (f) std::fclose(f);
    g_tt_batch_mode.store(enabled ? 1 : 0, std::memory_order_relaxed);
    return enabled;
  }();
  return enabled;
}""", """bool TtBatchPrimaryEnabled() {
  static const bool enabled = [] {
    g_tt_batch_mode.store(1, std::memory_order_relaxed);
    std::fprintf(stderr, "TT_008C primary batching forced on (no flag required)\\n");
    return true;
  }();
  g_tt_primary_end_skipped.fetch_add(1, std::memory_order_relaxed);
  return enabled;
}""")
s = one(s, "  ApplyExclusiveCore(f, order);", """  ApplyExclusiveCore(f, order);
  {
    static u64 last_skipped = 0;
    const u64 total = g_tt_primary_end_skipped.load(std::memory_order_relaxed);
    std::fprintf(f, "TT_008C forced_batch=1 primary_end_bypasses=%llu cumulative=%llu\\n",
        (unsigned long long)(total - last_skipped), (unsigned long long)total);
    last_skipped = total;
  }""")
p.write_text(s)
print("TT_GAME PASS 008C forced batching treatment with callback count")
