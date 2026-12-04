#!/usr/bin/env python3
"""008B: opt-out sampled GPU timestamps; no waits or lifetime changes.
One query pair per command buffer, only read after its existing submission fence
has retired. Retain 008A and never skip actual graphics work by default.
"""
from pathlib import Path
import sys

def one(s, old, new):
    if s.count(old) != 1:
        raise ValueError("Unexpected 008B anchor: " + old[:120])
    return s.replace(old, new, 1)

def main(sdk):
    hp = sdk / "include/rex/graphics/vulkan/command_processor.h"
    cp = sdk / "src/graphics/vulkan/command_processor.cpp"
    pp = sdk / "src/ui/switch_perf.cpp"
    h, c, p = [x.read_text() for x in (hp, cp, pp)]
    h = one(h, "    VkCommandBuffer buffer;\n  };", """    VkCommandBuffer buffer;
#if REX_PLATFORM_SWITCH
    VkQueryPool tt_query = VK_NULL_HANDLE;
    PFN_vkCmdWriteTimestamp tt_write = nullptr;
    PFN_vkGetQueryPoolResults tt_read = nullptr;
    uint32_t tt_bits = 0;
    float tt_period = 0;
    bool tt_pending = false;
#endif
  };""")
    c = one(c, 'extern "C" void TtPhaseEnd(unsigned phase, uint64_t start);', """extern "C" void TtPhaseEnd(unsigned phase, uint64_t start);
extern "C" bool TtGpuTimingEnabled();
extern "C" void TtGpuTimingResult(bool valid, double us);
extern "C" void TtGpuTimingCapability(unsigned bits, float period, bool usable);
extern "C" bool TtBatchPrimaryEnabled();""")
    c = one(c, "    command_buffers_writable_.push_back(command_buffer_pair.second);", """#if REX_PLATFORM_SWITCH
    CommandBuffer tt_retired = command_buffer_pair.second;
    if (tt_retired.tt_pending) {
      uint64_t values[4]{};
      // No WAIT_BIT. Each pool belongs to exactly this retired buffer.
      VkResult result = tt_retired.tt_read(device, tt_retired.tt_query, 0, 2,
          sizeof(values), values, 2 * sizeof(uint64_t),
          VK_QUERY_RESULT_64_BIT | VK_QUERY_RESULT_WITH_AVAILABILITY_BIT);
      const bool valid = result == VK_SUCCESS && values[1] && values[3];
      uint64_t delta = values[2] - values[0];
      if (tt_retired.tt_bits < 64) delta &= (uint64_t(1) << tt_retired.tt_bits) - 1;
      TtGpuTimingResult(valid, valid ? double(delta) * tt_retired.tt_period / 1000.0 : 0.0);
      tt_retired.tt_pending = false;
    }
    command_buffers_writable_.push_back(tt_retired);
#else
    command_buffers_writable_.push_back(command_buffer_pair.second);
#endif""")
    c = one(c, "      command_buffers_writable_.push_back(command_buffer);", """#if REX_PLATFORM_SWITCH
      if (TtGpuTimingEnabled()) {
        const auto& ifn = vulkan_device->vulkan_instance()->functions();
        VkPhysicalDeviceProperties props{};
        ifn.vkGetPhysicalDeviceProperties(vulkan_device->physical_device(), &props);
        uint32_t count = 0;
        ifn.vkGetPhysicalDeviceQueueFamilyProperties(vulkan_device->physical_device(), &count, nullptr);
        std::vector<VkQueueFamilyProperties> families(count);
        if (count) ifn.vkGetPhysicalDeviceQueueFamilyProperties(
            vulkan_device->physical_device(), &count, families.data());
        const uint32_t family = vulkan_device->queue_family_graphics_compute();
        const uint32_t bits = family < count ? families[family].timestampValidBits : 0;
        command_buffer.tt_write = reinterpret_cast<PFN_vkCmdWriteTimestamp>(
            ifn.vkGetDeviceProcAddr(device, "vkCmdWriteTimestamp"));
        command_buffer.tt_read = reinterpret_cast<PFN_vkGetQueryPoolResults>(
            ifn.vkGetDeviceProcAddr(device, "vkGetQueryPoolResults"));
        if (bits && bits <= 64 && props.limits.timestampPeriod > 0 &&
            command_buffer.tt_write && command_buffer.tt_read) {
          VkQueryPoolCreateInfo info{};
          info.sType = VK_STRUCTURE_TYPE_QUERY_POOL_CREATE_INFO;
          info.queryType = VK_QUERY_TYPE_TIMESTAMP;
          info.queryCount = 2;
          VkQueryPool pool = VK_NULL_HANDLE;
          if (dfn.vkCreateQueryPool(device, &info, nullptr, &pool) == VK_SUCCESS) {
            command_buffer.tt_query = pool;
            command_buffer.tt_bits = bits;
            command_buffer.tt_period = props.limits.timestampPeriod;
          }
        }
        TtGpuTimingCapability(bits, props.limits.timestampPeriod,
                              command_buffer.tt_query != VK_NULL_HANDLE);
      }
#endif
      command_buffers_writable_.push_back(command_buffer);""")
    c = one(c, "    const uint64_t tt_replay_start = TtPhaseStart();", """    // Prime-number sampling stride avoids always selecting the same pass
    // in common 2/3/4/5/6/8-submission frame patterns.
    command_buffer.tt_pending = command_buffer.tt_query != VK_NULL_HANDLE &&
                                GetCurrentSubmission() % 7 == 0;
    if (command_buffer.tt_pending) {
      dfn.vkCmdResetQueryPool(command_buffer.buffer, command_buffer.tt_query, 0, 2);
      command_buffer.tt_write(command_buffer.buffer, VK_PIPELINE_STAGE_TOP_OF_PIPE_BIT,
                              command_buffer.tt_query, 0);
    }
    const uint64_t tt_replay_start = TtPhaseStart();""")
    c = one(c, "    TtPhaseEnd(1, tt_replay_start);", """    TtPhaseEnd(1, tt_replay_start);
    if (command_buffer.tt_pending) {
      command_buffer.tt_write(command_buffer.buffer, VK_PIPELINE_STAGE_BOTTOM_OF_PIPE_BIT,
                              command_buffer.tt_query, 1);
    }""")
    c = one(c, "    dfn.vkDestroyCommandPool(device, command_buffer_pair.second.pool, nullptr);", """#if REX_PLATFORM_SWITCH
    if (command_buffer_pair.second.tt_query != VK_NULL_HANDLE)
      dfn.vkDestroyQueryPool(device, command_buffer_pair.second.tt_query, nullptr);
#endif
    dfn.vkDestroyCommandPool(device, command_buffer_pair.second.pool, nullptr);""")
    c = one(c, """  for (const CommandBuffer& command_buffer : command_buffers_writable_) {
    dfn.vkDestroyCommandPool(device, command_buffer.pool, nullptr);
  }""", """  for (const CommandBuffer& command_buffer : command_buffers_writable_) {
#if REX_PLATFORM_SWITCH
    if (command_buffer.tt_query != VK_NULL_HANDLE)
      dfn.vkDestroyQueryPool(device, command_buffer.tt_query, nullptr);
#endif
    dfn.vkDestroyCommandPool(device, command_buffer.pool, nullptr);
  }""")
    c = one(c, """      for (const CommandBuffer& command_buffer : command_buffers_writable_) {
        dfn.vkDestroyCommandPool(device, command_buffer.pool, nullptr);
      }""", """      for (const CommandBuffer& command_buffer : command_buffers_writable_) {
#if REX_PLATFORM_SWITCH
        if (command_buffer.tt_query != VK_NULL_HANDLE)
          dfn.vkDestroyQueryPool(device, command_buffer.tt_query, nullptr);
#endif
        dfn.vkDestroyCommandPool(device, command_buffer.pool, nullptr);
      }""")
    c = one(c, """    VkResult wait_result =
        dfn.vkWaitForFences(device, uint32_t(await_submission - submission_completed_),
                            submissions_in_flight_fences_.data(), VK_TRUE, UINT64_MAX);""", """#if REX_PLATFORM_SWITCH
    const uint64_t tt_wait_start = TtPhaseStart();
#endif
    VkResult wait_result =
        dfn.vkWaitForFences(device, uint32_t(await_submission - submission_completed_),
                            submissions_in_flight_fences_.data(), VK_TRUE, UINT64_MAX);
#if REX_PLATFORM_SWITCH
    TtPhaseEnd(3, tt_wait_start);
#endif""")
    # Explicit opt-in only: the SDK's existing primary-buffer submission knob,
    # not a new fence policy. Never modify required EndSubmission paths.
    c = one(c, """void VulkanCommandProcessor::OnPrimaryBufferEnd() {
  if (REXCVAR_GET(vulkan_submit_on_primary_buffer_end)""", """void VulkanCommandProcessor::OnPrimaryBufferEnd() {
#if REX_PLATFORM_SWITCH
  if (TtBatchPrimaryEnabled()) return;
#endif
  if (REXCVAR_GET(vulkan_submit_on_primary_buffer_end)""")
    p = one(p, "TtPhase g_tt_phases[3];", """TtPhase g_tt_phases[4];
std::atomic<u64> g_tt_gpu_samples{0}, g_tt_gpu_invalid{0}, g_tt_gpu_us{0};
std::atomic<u64> g_tt_gpu_pools{0}, g_tt_gpu_failed_pools{0};
std::atomic<unsigned> g_tt_gpu_bits{0};
std::atomic<u64> g_tt_gpu_period_ps{0};
std::atomic<int> g_tt_gpu_mode{-1}, g_tt_batch_mode{-1};""")
    p = one(p, "  if (phase >= 3) return;", "  if (phase >= 4) return;")
    p = one(p, "bool TtGpuPollPause() {", """bool TtGpuTimingEnabled() {
  static const bool enabled = [] {
    const auto path = std::string(RexSwitchLogDir()) + "tt_no_gpu_timestamps.flag";
    FILE* f = std::fopen(path.c_str(), "r");
    const bool enabled = !f;
    if (f) std::fclose(f);
    g_tt_gpu_mode.store(enabled ? 1 : 0, std::memory_order_relaxed);
    return enabled;
  }();
  return enabled;
}
bool TtBatchPrimaryEnabled() {
  static const bool enabled = [] {
    const auto path = std::string(RexSwitchLogDir()) + "tt_batch_primary.flag";
    FILE* f = std::fopen(path.c_str(), "r");
    const bool enabled = f != nullptr;
    if (f) std::fclose(f);
    g_tt_batch_mode.store(enabled ? 1 : 0, std::memory_order_relaxed);
    return enabled;
  }();
  return enabled;
}
void TtGpuTimingCapability(unsigned bits, float period, bool usable) {
  g_tt_gpu_bits.store(bits, std::memory_order_relaxed);
  if (period > 0 && period < 1000000.0f)
    g_tt_gpu_period_ps.store(u64(double(period)*1000.0), std::memory_order_relaxed);
  (usable ? g_tt_gpu_pools : g_tt_gpu_failed_pools).fetch_add(1, std::memory_order_relaxed);
}
void TtGpuTimingResult(bool valid, double us) {
  // Reject nonsensical results without blocking or fabricating timing.
  if (!valid || !(us >= 0.0 && us < 60000000.0)) {
    g_tt_gpu_invalid.fetch_add(1, std::memory_order_relaxed);
    return;
  }
  g_tt_gpu_us.fetch_add(u64(us), std::memory_order_relaxed);
  g_tt_gpu_samples.fetch_add(1, std::memory_order_relaxed);
}
bool TtGpuPollPause() {""")
    p = one(p, "  ApplyExclusiveCore(f, order);", """  ApplyExclusiveCore(f, order);
  {
    static u64 prior[5]{};
    const u64 now[5] = {g_tt_gpu_samples.load(), g_tt_gpu_invalid.load(), g_tt_gpu_us.load(),
        g_tt_phases[3].calls.load(), g_tt_phases[3].ticks.load()};
    u64 diff[5]{};
    for (unsigned i = 0; i < 5; ++i) {
      diff[i] = now[i] - prior[i];
      prior[i] = now[i];
    }
    std::fprintf(f, "TT_008B timestamps_mode=%d batch_primary=%d timestamp_bits=%u period_ps=%llu pools=%llu failed_pools=%llu samples=%llu invalid=%llu mean_gpu_span_ms=%.4f blocking_vk_fence_calls=%llu blocking_vk_fence_ms=%.3f\\n",
      g_tt_gpu_mode.load(), g_tt_batch_mode.load(), g_tt_gpu_bits.load(),
      (unsigned long long)g_tt_gpu_period_ps.load(),
      (unsigned long long)g_tt_gpu_pools.load(), (unsigned long long)g_tt_gpu_failed_pools.load(),
      (unsigned long long)diff[0], (unsigned long long)diff[1],
      diff[0] ? double(diff[2]) / double(diff[0]) / 1000.0 : 0.0,
      (unsigned long long)diff[3], double(diff[4]) * 1000.0 / double(tick_freq));
  }""")
    # The pre-existing 008A phase report remains exactly three phases;
    # the fourth (blocking fence) is reported only on TT_008B.
    for path, data in ((hp,h),(cp,c),(pp,p)):
        path.write_text(data)
    print("TT_GAME PASS 008B sampled GPU timestamps, blocking fence timing, optional primary batching")
if __name__ == "__main__":
    main(Path(sys.argv[1]))
