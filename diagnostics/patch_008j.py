#!/usr/bin/env python3
"""008J: preserve 008I, use existing graphics gamma when equivalent,
attribute texture loading and swap operations to retired GPU submissions."""
from pathlib import Path
import sys

def one(s, old, new):
    if s.count(old) != 1:
        raise ValueError("Unexpected 008J anchor: " + old[:100])
    return s.replace(old, new, 1)

sdk = Path(sys.argv[1])
hp = sdk / "include/rex/graphics/vulkan/command_processor.h"
cp = sdk / "src/graphics/vulkan/command_processor.cpp"
tp = sdk / "src/graphics/vulkan/texture_cache.cpp"
h, c, t = (p.read_text() for p in (hp, cp, tp))
h = one(h, """  DeferredCommandBuffer& deferred_command_buffer() {""", """#if REX_PLATFORM_SWITCH
  void TtRecordTextureLoad(uint64_t texels, uint32_t format) {
    ++tt_texture_loads_;
    tt_texture_texels_ += texels;
    tt_texture_format_ = format;
  }
#endif
  DeferredCommandBuffer& deferred_command_buffer() {""")
h = one(h, """    uint64_t tt_barriers = 0, tt_buffer_barriers = 0, tt_image_barriers = 0;""", """    uint64_t tt_barriers = 0, tt_buffer_barriers = 0, tt_image_barriers = 0;
    uint64_t tt_texture_loads = 0, tt_texture_texels = 0;
    uint32_t tt_texture_format = UINT32_MAX;
    uint32_t tt_swap_path = 0;""")
h = one(h, """  uint64_t tt_barriers_ = 0, tt_buffer_barriers_ = 0, tt_image_barriers_ = 0;""", """  uint64_t tt_barriers_ = 0, tt_buffer_barriers_ = 0, tt_image_barriers_ = 0;
  uint64_t tt_texture_loads_ = 0, tt_texture_texels_ = 0;
  uint32_t tt_texture_format_ = UINT32_MAX;
  // 0=none, 1=compute gamma, 2=graphics gamma, 3=compute FXAA.
  uint32_t tt_swap_path_ = 0;""")
c = one(c, """    tt_barriers_ = tt_buffer_barriers_ = tt_image_barriers_ = 0;""", """    tt_barriers_ = tt_buffer_barriers_ = tt_image_barriers_ = 0;
    tt_texture_loads_ = tt_texture_texels_ = 0;
    tt_texture_format_ = UINT32_MAX;
    tt_swap_path_ = 0;""")
c = one(c, """        bool use_compute_gamma = swap_apply_gamma_compute_pipeline != VK_NULL_HANDLE;""", """        bool use_compute_gamma = swap_apply_gamma_compute_pipeline != VK_NULL_HANDLE;
#if REX_PLATFORM_SWITCH
        // 008J: use the SDK's existing equivalent graphics gamma shader when
        // it is available and FXAA is not requested. Preserve channel swizzle,
        // LUT selection and the compute path for effects / unsupported cases.
        VkPipeline tt_graphics_gamma = use_pwl_gamma_ramp
            ? swap_apply_gamma_pwl_pipeline_ : swap_apply_gamma_256_entry_table_pipeline_;
        if (swap_source_requires_compute_rb_swap) {
          tt_graphics_gamma = use_pwl_gamma_ramp
              ? swap_apply_gamma_pwl_rb_swap_pipeline_
              : swap_apply_gamma_256_entry_table_rb_swap_pipeline_;
        }
        if (!use_fxaa && swap_apply_gamma_render_pass_ != VK_NULL_HANDLE &&
            tt_graphics_gamma != VK_NULL_HANDLE) {
          use_compute_gamma = false;
        }
        tt_swap_path_ = use_compute_gamma ? (use_fxaa ? 3u : 1u) : 2u;
        static uint32_t tt_reported_swap_paths = 0;
        if (!(tt_reported_swap_paths & (1u << tt_swap_path_))) {
          tt_reported_swap_paths |= 1u << tt_swap_path_;
          REXGPU_WARN("TT_008J swap path={} size={}x{} format={} fxaa={} pwl={}",
                      tt_swap_path_, guest_output_width, guest_output_height,
                      uint32_t(frontbuffer_format), use_fxaa, use_pwl_gamma_ramp);
        }
#endif""")
c = one(c, """      command_buffer.tt_image_barriers = tt_image_barriers_;""", """      command_buffer.tt_image_barriers = tt_image_barriers_;
      command_buffer.tt_texture_loads = tt_texture_loads_;
      command_buffer.tt_texture_texels = tt_texture_texels_;
      command_buffer.tt_texture_format = tt_texture_format_;
      command_buffer.tt_swap_path = tt_swap_path_;""")
c = one(c, """                    tt_retired.tt_barriers, tt_retired.tt_buffer_barriers, tt_retired.tt_image_barriers);""", """                    tt_retired.tt_barriers, tt_retired.tt_buffer_barriers, tt_retired.tt_image_barriers);
        REXGPU_WARN("TT_008J sample sub={} texture_loads={} base_texels={} last_format={} swap_path={}",
                    command_buffer_pair.first, tt_retired.tt_texture_loads,
                    tt_retired.tt_texture_texels, tt_retired.tt_texture_format,
                    tt_retired.tt_swap_path);""")
t = one(t, """  uint32_t depth_or_array_size = texture_key.GetDepthOrArraySize();
  uint32_t depth = is_3d ? depth_or_array_size : 1;""", """  uint32_t depth_or_array_size = texture_key.GetDepthOrArraySize();
#if REX_PLATFORM_SWITCH
  // Base-level logical extent, not a claim of bytes moved or exact GPU work.
  // Includes arrays / 3D, excludes additional mip/scale overhead.
  command_processor_.TtRecordTextureLoad(
      uint64_t(width) * height * depth_or_array_size, uint32_t(texture_key.format));
#endif
  uint32_t depth = is_3d ? depth_or_array_size : 1;""")
for p, s in ((hp,h),(cp,c),(tp,t)):
    p.write_text(s)
print("TT_GAME PASS 008J guarded graphics gamma, retired texture and swap attribution")
