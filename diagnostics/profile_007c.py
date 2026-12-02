#!/usr/bin/env python3
"""Diagnostic-only SDK overlay; exact anchors and no renderer/clock changes."""
from pathlib import Path
import sys

def replace_once(s, old, new):
    if s.count(old) != 1:
        raise ValueError("Expected one profiling anchor: " + old[:100])
    return s.replace(old, new, 1)

def main(sdk, cmake):
    s = sdk.read_text()
    s = replace_once(s, 'bool sample_stacks = false;\n  if (FILE* flag = std::fopen(StackFlagPath().c_str(), "r")) {\n    sample_stacks = true;',
        'bool sample_stacks = true;\n  // TT diagnostic builds sample by default; explicit opt-out for clean A/B.\n  if (FILE* flag = std::fopen((std::string(RexSwitchLogDir()) + "passive_profile.flag").c_str(), "r")) {\n    sample_stacks = false;')
    s = replace_once(s, "std::atomic<u64> g_counters[kCounterCount];", """std::atomic<u64> g_counters[kCounterCount];
/* Intervals between guest swaps, not GPU execution time or display FPS.
 * Fixed atomic histogram, no per-frame allocation, lock or file I/O.
 * Cumulative buckets avoid reset races; the report computes interval deltas.
 */
constexpr unsigned kTtBucketCount = 10;
constexpr u64 kTtBoundsMs[kTtBucketCount-1] = {16, 20, 25, 33, 50, 100, 200, 500, 1000};
std::atomic<u64> g_tt_last_swap{0};
std::atomic<u64> g_tt_swap_hist[kTtBucketCount]{};
std::atomic<u64> g_tt_swap_us{0};
""")
    s = replace_once(s, "  if (id == 0) {\n    // Counter 0 is presents.", """  if (id == 0) {
    const u64 now = armGetSystemTick();
    const u64 prev = g_tt_last_swap.exchange(now, std::memory_order_relaxed);
    if (prev && now > prev) {
      const u64 freq = armGetSystemTickFreq();
      const u64 us = (now - prev) * 1000000ULL / freq;
      unsigned b = 0;
      while (b + 1 < kTtBucketCount && us > kTtBoundsMs[b] * 1000ULL) ++b;
      g_tt_swap_us.fetch_add(us, std::memory_order_relaxed);
      g_tt_swap_hist[b].fetch_add(1, std::memory_order_relaxed);
    }
    // Counter 0 is presents.""")
    s = replace_once(s, "  ApplyExclusiveCore(f, order);", """  ApplyExclusiveCore(f, order);
  {
    static u64 last[kTtBucketCount]{}, last_us = 0;
    u64 count = 0, hist[kTtBucketCount]{};
    for (unsigned i = 0; i < kTtBucketCount; ++i) {
      const u64 now = g_tt_swap_hist[i].load(std::memory_order_relaxed);
      hist[i] = now - last[i];
      last[i] = now;
      count += hist[i];
    }
    const u64 now_us = g_tt_swap_us.load(std::memory_order_relaxed);
    const u64 us = now_us - last_us;
    last_us = now_us;
    std::fprintf(f, "TT_FRAME guest-swap intervals=%llu mean_ms=%.2f buckets_ms [<=16,20,25,33,50,100,200,500,1000,>1000]:",
                 (unsigned long long)count, count ? double(us)/double(count)/1000.0 : 0.0);
    for (unsigned i = 0; i < kTtBucketCount; ++i)
      std::fprintf(f, " %llu", (unsigned long long)hist[i]);
    std::fprintf(f, "\\n");
  }""")
    c = cmake.read_text()
    c = replace_once(c, "-O1 -g0 -ffp-contract=off", "-O1 -g1 -ffp-contract=off")
    sdk.write_text(s)
    cmake.write_text(c)
    print("TT_GAME PASS 007C default stack sampling, guest swap histogram, generated line tables")

if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
