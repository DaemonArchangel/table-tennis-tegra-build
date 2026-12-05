#!/usr/bin/env python3
"""008G: attribute existing retired timestamp pairs to recorded workloads.
No draw, barrier, resolve, fence, queue, clock or resolution changes.
Apply after 008F to the pinned Horizon SDK.
"""
from pathlib import Path
import sys

def one(s, old, new):
    if s.count(old) != 1:
        raise ValueError("Unexpected 008G anchor: " + old[:120])
    return s.replace(old, new, 1)

sdk = Path(sys.argv[1])
hp = sdk / "include/rex/graphics/vulkan/command_processor.h"
cp = sdk / "src/graphics/vulkan/command_processor.cpp"
rt = sdk / "src/graphics/vulkan/render_target_cache.cpp"
h, c, r = (p.read_text() for p in (hp, cp, rt))
h = one(h, "    bool tt_pending = false;", """    bool tt_pending = false;
    uint64_t tt_draws = 0, tt_pixels = 0, tt_copies = 0;
    uint64_t tt_barriers = 0, tt_buffer_barriers = 0, tt_image_barriers = 0;""")
h = one(h, "  bool submission_open_ = false;", """#if REX_PLATFORM_SWITCH
  uint64_t tt_draws_ = 0, tt_pixels_ = 0, tt_copies_ = 0;
  uint64_t tt_barriers_ = 0, tt_buffer_barriers_ = 0, tt_image_barriers_ = 0;
#endif
  bool submission_open_ = false;""")
c = one(c, "    submission_open_ = true;", """#if REX_PLATFORM_SWITCH
    tt_draws_ = tt_pixels_ = tt_copies_ = 0;
    tt_barriers_ = tt_buffer_barriers_ = tt_image_barriers_ = 0;
#endif
    submission_open_ = true;""")
c = one(c, "  RexSwitchPerfCount(5);", """  ++tt_draws_;
  tt_pixels_ += uint64_t(dynamic_scissor_.extent.width) * dynamic_scissor_.extent.height;
  RexSwitchPerfCount(5);""")
c = one(c, """  ReadbackResolveMode readback_mode = GetReadbackResolveMode(REXCVAR_GET(vulkan_readback_resolve));
  if (readback_mode == ReadbackResolveMode::kDisabled) {
    uint32_t written_address, written_length;""", """#if REX_PLATFORM_SWITCH
  ++tt_copies_;  // Guest copy requests, including clear-only or empty copies.
#endif
  ReadbackResolveMode readback_mode = GetReadbackResolveMode(REXCVAR_GET(vulkan_readback_resolve));
  if (readback_mode == ReadbackResolveMode::kDisabled) {
    uint32_t written_address, written_length;""")
c = one(c, """  EndRenderPass();
  for (auto it = pending_barriers_.cbegin(); it != pending_barriers_.cend(); ++it) {""", """  EndRenderPass();
#if REX_PLATFORM_SWITCH
  tt_barriers_ += pending_barriers_.size();
  tt_buffer_barriers_ += pending_barriers_buffer_memory_barriers_.size();
  tt_image_barriers_ += pending_barriers_image_memory_barriers_.size();
#endif
  for (auto it = pending_barriers_.cbegin(); it != pending_barriers_.cend(); ++it) {""")
c = one(c, """    if (command_buffer.tt_pending) {
      dfn.vkCmdResetQueryPool""", """    if (command_buffer.tt_pending) {
      command_buffer.tt_draws = tt_draws_;
      command_buffer.tt_pixels = tt_pixels_;
      command_buffer.tt_copies = tt_copies_;
      command_buffer.tt_barriers = tt_barriers_;
      command_buffer.tt_buffer_barriers = tt_buffer_barriers_;
      command_buffer.tt_image_barriers = tt_image_barriers_;
      dfn.vkCmdResetQueryPool""")
c = one(c, """      TtGpuTimingResult(valid, valid ? double(delta) * tt_retired.tt_period / 1000.0 : 0.0);""", """      TtGpuTimingResult(valid, valid ? double(delta) * tt_retired.tt_period / 1000.0 : 0.0);
      if (valid) {
        REXGPU_WARN("TT_008G sample sub={} span_ms={:.4f} draws={} scissor_px={} copies={} barrier_groups={} buffer_barriers={} image_barriers={}",
                    command_buffer_pair.first, double(delta) * tt_retired.tt_period / 1000000.0,
                    tt_retired.tt_draws, tt_retired.tt_pixels, tt_retired.tt_copies,
                    tt_retired.tt_barriers, tt_retired.tt_buffer_barriers, tt_retired.tt_image_barriers);
      }""")
r = one(r, """    assert_true(copy_group_count_x && copy_group_count_y);""", """    assert_true(copy_group_count_x && copy_group_count_y);
#if REX_PLATFORM_SWITCH
    // Bounded signature capture for the next exact direct-resolve candidate.
    // The GPU worker owns this path; no per-draw logging or query waits.
    static unsigned tt_resolve_signatures = 0;
    if (tt_resolve_signatures < 48) {
      ++tt_resolve_signatures;
      uint32_t tt_base, tt_width, tt_rows, tt_pitch;
      resolve_info.GetCopyEdramTileSpan(tt_base, tt_width, tt_rows, tt_pitch);
      REXGPU_WARN("TT_008G resolve sig={} shader={} width={} height={} groups={}x{} tiles_base={} tiles_width={} tiles_rows={} tiles_pitch={} dest_bytes={} clear_depth={} clear_color={} scaled={}",
                  tt_resolve_signatures, unsigned(copy_shader),
                  unsigned(resolve_info.coordinate_info.width_div_8) * 8,
                  unsigned(resolve_info.height_div_8) * 8,
                  copy_group_count_x, copy_group_count_y, tt_base, tt_width, tt_rows, tt_pitch,
                  resolve_info.copy_dest_extent_length, resolve_info.IsClearingDepth(),
                  resolve_info.IsClearingColor(), draw_resolution_scaled);
    }
#endif""")
for p, s in ((hp, h), (cp, c), (rt, r)):
    p.write_text(s)
print("TT_GAME PASS 008G retired GPU workload attribution and bounded resolve signatures")
