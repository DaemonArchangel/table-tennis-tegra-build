#!/usr/bin/env python3
"""008I: specialize host EDRAM dump shaders for known pitches and Maxwell warps."""
from pathlib import Path
import sys

def one(s, old, new):
    if s.count(old) != 1:
        raise ValueError("Unexpected 008I anchor: " + old[:100])
    return s.replace(old, new, 1)

sdk = Path(sys.argv[1])
h = sdk / "include/rex/graphics/vulkan/render_target_cache.h"
p = sdk / "src/graphics/vulkan/render_target_cache.cpp"
hs = h.read_text()
s = p.read_text()
hs = one(hs, """      uint32_t is_depth : 1;
    };

    DumpPipelineKey()""", """      uint32_t is_depth : 1;
      uint32_t source_pitch : xenos::kEdramPitchTilesBits;
      uint32_t dest_pitch : xenos::kEdramPitchTilesBits;
    };

    DumpPipelineKey()""")
hs = one(hs, """  static constexpr uint32_t kDumpSamplesPerGroupX = 8;
  static constexpr uint32_t kDumpSamplesPerGroupY = 16;""", """  // 008I GM20B: 5 full 32-lane warps, adjacent X samples per warp.
  // Both 80x16 and 40x16 tile dimensions divide exactly; no out-of-range lanes.
  static constexpr uint32_t kDumpSamplesPerGroupX = 40;
  static constexpr uint32_t kDumpSamplesPerGroupY = 4;""")
s = one(s, """    dump_pipeline_key.is_depth = render_target->key().is_depth;
    if (GetDumpPipeline""", """    dump_pipeline_key.is_depth = render_target->key().is_depth;
    dump_pipeline_key.source_pitch = render_target->key().GetPitchTiles();
    dump_pipeline_key.dest_pitch = dump_pitch;
    if (GetDumpPipeline""")
s = one(s, """    pipeline_key.is_depth = rt_key.is_depth;
    dump_invocations_.emplace_back""", """    pipeline_key.is_depth = rt_key.is_depth;
    pipeline_key.source_pitch = rt_key.GetPitchTiles();
    pipeline_key.dest_pitch = dump_pitch;
    dump_invocations_.emplace_back""")
s = one(s, """  spv::Id rectangle_tile_index = builder.createBinOp(
      spv::OpIAdd, type_uint,
      builder.createBinOp(spv::OpIMul, type_uint,
                          builder.createTriOp(spv::OpBitFieldUExtract, type_uint, pitches_constant,
                                              const_uint_0, const_edram_pitch_tiles_bits),
                          rectangle_tile_index_y),
      rectangle_tile_index_x);""", """  // 008I: resolve geometry is immutable for this pipeline key. Constant
  // folding can remove bit extracts, and NAK can strength-reduce integer math.
  spv::Id dest_pitch_tiles = key.dest_pitch
      ? builder.makeUintConstant(uint32_t(key.dest_pitch))
      : builder.createTriOp(spv::OpBitFieldUExtract, type_uint, pitches_constant,
                            const_uint_0, const_edram_pitch_tiles_bits);
  spv::Id rectangle_tile_index = builder.createBinOp(
      spv::OpIAdd, type_uint,
      builder.createBinOp(spv::OpIMul, type_uint, dest_pitch_tiles, rectangle_tile_index_y),
      rectangle_tile_index_x);""")
s = one(s, """  spv::Id source_pitch_tiles =
      builder.createTriOp(spv::OpBitFieldUExtract, type_uint, pitches_constant,
                          const_edram_pitch_tiles_bits, const_edram_pitch_tiles_bits);""", """  spv::Id source_pitch_tiles = key.source_pitch
      ? builder.makeUintConstant(uint32_t(key.source_pitch))
      : builder.createTriOp(spv::OpBitFieldUExtract, type_uint, pitches_constant,
                            const_edram_pitch_tiles_bits, const_edram_pitch_tiles_bits);""")
# Log only pipeline cache misses, not per dispatch. Existing cache key includes format/MSAA.
s = one(s, """VkPipeline VulkanRenderTargetCache::GetDumpPipeline(DumpPipelineKey key) {
  auto pipeline_it = dump_pipelines_.find(key);
  if (pipeline_it != dump_pipelines_.end()) {
    return pipeline_it->second;
  }""", """VkPipeline VulkanRenderTargetCache::GetDumpPipeline(DumpPipelineKey key) {
  auto pipeline_it = dump_pipelines_.find(key);
  if (pipeline_it != dump_pipelines_.end()) {
    return pipeline_it->second;
  }
  REXGPU_WARN("TT_008I dump pipeline source_pitch={} dest_pitch={} group=40x4 format={} depth={} msaa={}",
              uint32_t(key.source_pitch), uint32_t(key.dest_pitch),
              uint32_t(key.resource_format), bool(key.is_depth), uint32_t(key.msaa_samples));""")
h.write_text(hs)
p.write_text(s)
print("TT_GAME PASS 008I pitch-specialized EDRAM dump shaders and Maxwell workgroups")
