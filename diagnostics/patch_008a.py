#!/usr/bin/env python3
"""008A: native, bounded delay between genuine guest GPU progress checks.
Keep original countdown selectable at launch; no change to completion predicates.
Also time CPU-side deferred replay and vkQueueSubmit separately from GPU duration.
"""
import hashlib
from pathlib import Path
import sys

def replace_once(s, old, new):
    if s.count(old) != 1:
        raise ValueError("Expected one anchor: " + old[:100])
    return s.replace(old, new, 1)

def main(generated, sdk):
    guest = generated / "tabletennis_recomp.45.cpp"
    raw = guest.read_bytes()
    expected = "82dcf7dedf2cec29c688eeba263bafe46bc3c4fde594b3f661084b5d7aacc2b4"
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("Unexpected 008A generated source hash")
    s = raw.decode()
    start = s.index("DEFINE_REX_FUNC(sub_82359DC0) {")
    end = s.index("\n}", start) + 2
    body = s[start:end]
    old = """\t// li r11,100
\tctx.r11.s64 = 100;
\t// stw r11,80(r1)
\tREX_STORE_U32(ctx.r1.u32 + 80, ctx.r11.u32);
loc_82359E30:
\t// db16cyc 
\t// lwz r11,80(r1)
\tctx.r11.u64 = REX_LOAD_U32(ctx.r1.u32 + 80);
\t// addi r11,r11,-1
\tctx.r11.s64 = ctx.r11.s64 + -1;
\t// stw r11,80(r1)
\tREX_STORE_U32(ctx.r1.u32 + 80, ctx.r11.u32);
\t// lwz r11,80(r1)
\tctx.r11.u64 = REX_LOAD_U32(ctx.r1.u32 + 80);
\t// cmplwi cr6,r11,0
\tctx.cr6.compare<uint32_t>(ctx.r11.u32, 0, ctx.xer);
\t// bne cr6,0x82359e30
\tif (!ctx.cr6.eq) goto loc_82359E30;"""
    # Exactly one incoming edge, from within the original countdown.
    if body.count("loc_82359E30") != 2 or s.count("loc_82359E30") != 2:
        raise ValueError("Unexpected countdown control flow")
    new = """\t// 008A: the original db16cyc delay becomes a real native bounded sleep.
\t// Preserve the original final scratch word, register and CR6 state.
\t// The surrounding GPU progress reads, timeout handling and returns are unchanged.
\tif (TtGpuPollPause()) {
\t\tctx.r11.u64 = 0;
\t\tREX_STORE_U32(ctx.r1.u32 + 80, ctx.r11.u32);
\t\tctx.cr6.compare<uint32_t>(ctx.r11.u32, 0, ctx.xer);
\t} else {
""" + old + "\n\t}"
    body = replace_once(body, old, new)
    s = s[:start] + body + s[end:]
    s = replace_once(s, '#include "tabletennis_funcs.45.h"\n', '#include "tabletennis_funcs.45.h"\nextern "C" bool TtGpuPollPause();\n')

    perf = sdk / "ui/switch_perf.cpp"
    p = perf.read_text()
    p = replace_once(p, "std::atomic<u64> g_counters[kCounterCount];", """std::atomic<u64> g_counters[kCounterCount];
// 008A: cumulative counters, no per-call disk I/O. CPU wall time, not GPU busy time.
struct TtPhase { std::atomic<u64> calls{0}, ticks{0}; };
TtPhase g_tt_phases[3];
std::atomic<int> g_tt_poll_mode{-1};
""")
    p = replace_once(p, "void RexSwitchPerfCount(unsigned id) {", """u64 TtPhaseStart() {
  return armGetSystemTick();
}
void TtPhaseEnd(unsigned phase, u64 start) {
  if (phase >= 3) return;
  const u64 elapsed = armGetSystemTick() - start;
  g_tt_phases[phase].ticks.fetch_add(elapsed, std::memory_order_relaxed);
  g_tt_phases[phase].calls.fetch_add(1, std::memory_order_relaxed);
}
bool TtGpuPollPause() {
  // Select once per process. Reference mode executes the unchanged guest countdown.
  static const bool native = [] {
    const auto path = std::string(RexSwitchLogDir()) + "spin_reference.flag";
    FILE* f = std::fopen(path.c_str(), "r");
    if (f) std::fclose(f);
    g_tt_poll_mode.store(f ? 0 : 1, std::memory_order_relaxed);
    return f == nullptr;
  }();
  if (!native) return false;
  const u64 start = TtPhaseStart();
  svcSleepThread(50000);  // requested 50 us; measure actual scheduler duration
  TtPhaseEnd(0, start);
  return true;
}

void RexSwitchPerfCount(unsigned id) {""")
    p = replace_once(p, "  ApplyExclusiveCore(f, order);", """  ApplyExclusiveCore(f, order);
  {
    static u64 last_calls[3]{}, last_ticks[3]{};
    const char* names[] = {"native_poll_sleep", "command_replay", "queue_submit"};
    const int mode = g_tt_poll_mode.load(std::memory_order_relaxed);
    std::fprintf(f, "TT_008A poll_mode=%s requested_us=50",
        mode < 0 ? "not-entered" : mode ? "native" : "reference");
    for (unsigned i = 0; i < 3; ++i) {
      const u64 calls = g_tt_phases[i].calls.load(std::memory_order_relaxed);
      const u64 ticks = g_tt_phases[i].ticks.load(std::memory_order_relaxed);
      const u64 n = calls - last_calls[i];
      const double ms = double(ticks - last_ticks[i]) * 1000.0 / double(tick_freq);
      last_calls[i] = calls;
      last_ticks[i] = ticks;
      std::fprintf(f, " | %s calls=%llu total_ms=%.3f mean_us=%.2f",
        names[i], (unsigned long long)n, ms, n ? ms*1000.0/double(n) : 0.0);
    }
    std::fprintf(f, "\\n");
  }""")

    cp = sdk / "graphics/vulkan/command_processor.cpp"
    c = cp.read_text()
    c = replace_once(c, "namespace rex::graphics::vulkan {", """#if REX_PLATFORM_SWITCH
extern "C" uint64_t TtPhaseStart();
extern "C" void TtPhaseEnd(unsigned phase, uint64_t start);
#endif

namespace rex::graphics::vulkan {""")
    c = replace_once(c, "    deferred_command_buffer_.Execute(command_buffer.buffer);", """#if REX_PLATFORM_SWITCH
    const uint64_t tt_replay_start = TtPhaseStart();
#endif
    deferred_command_buffer_.Execute(command_buffer.buffer);
#if REX_PLATFORM_SWITCH
    TtPhaseEnd(1, tt_replay_start);
#endif""")
    c = replace_once(c, "      submit_result = dfn.vkQueueSubmit(queue_acquisition.queue(), 1, &submit_info, fence);", """#if REX_PLATFORM_SWITCH
      const uint64_t tt_submit_start = TtPhaseStart();
#endif
      submit_result = dfn.vkQueueSubmit(queue_acquisition.queue(), 1, &submit_info, fence);
#if REX_PLATFORM_SWITCH
      TtPhaseEnd(2, tt_submit_start);
#endif""")
    # Validate every anchor before making any changes.
    guest.write_text(s)
    perf.write_text(p)
    cp.write_text(c)
    print("TT_GAME PASS 008A native wait and CPU-side submission phase instrumentation")

if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
