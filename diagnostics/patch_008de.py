#!/usr/bin/env python3
"""Build-separated, no-flag graphics workload tests on the pinned SDK.
008D: guest video mode 960x540 only; physical presenter remains unchanged.
008E: request the existing interlocked EDRAM backend, with normal capability
fallback. Never bypass transfers in the host-render-target implementation.
Both derive from 008B, with regular primary submission scheduling restored.
"""
from pathlib import Path
import sys

def one(s, old, new):
    if s.count(old) != 1:
        raise ValueError("Unexpected 008D/E anchor: " + old[:120])
    return s.replace(old, new, 1)

sdk = Path(sys.argv[1])
variant = sys.argv[2]
if variant not in ("008D", "008E", "008F"):
    raise ValueError("invalid graphics variant")

# Explicitly disable the unsuccessful batching experiment in both builds;
# old flag files cannot contaminate either result.
p = sdk / "src/ui/switch_perf.cpp"
s = p.read_text()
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
  g_tt_batch_mode.store(0, std::memory_order_relaxed);
  return false;
}""")
p.write_text(s)

if variant == "008D":
    p = sdk / "src/kernel/xboxkrnl/xboxkrnl_video.cpp"
    s = p.read_text()
    # Force only the guest's reported video mode, through the two common
    # getters; this also covers all exported video-mode and flags queries.
    # Preserve refresh rate, aspect computation and actual display dimensions.
    s = one(s, "return uint32_t(std::clamp(configured_width, 640, 0x0FFF));",
            "(void)configured_width;\n  return 960;")
    s = one(s, "return uint32_t(std::clamp(configured_height, 480, 0x0FFF));",
            "(void)configured_height;\n  return 540;")
    s = one(s, "  float refresh_rate_hz = GetConfiguredVideoModeRefreshRate();",
            """  float refresh_rate_hz = GetConfiguredVideoModeRefreshRate();
  static std::atomic<bool> tt_mode_reported{false};
  if (!tt_mode_reported.exchange(true)) {
    REXKRNL_WARN("TT_008D development guest video mode {}x{} @ {} Hz; host display unchanged",
                 display_width, display_height, refresh_rate_hz);
  }""")
    p.write_text(s)
elif variant == "008E":
    p = sdk / "src/graphics/vulkan/render_target_cache.cpp"
    s = p.read_text()
    s = one(s, '  if (REXCVAR_GET(render_target_path_vulkan) == "fsi") {',
            '  if (fsi_path_supported) {')
    s = one(s, "  // Format support.\n", """  REXGPU_WARN("TT_008E EDRAM path={} supported={}",
              path_ == Path::kPixelShaderInterlock ? "interlock" : "host-target-fallback",
              fsi_path_supported);

  // Format support.
""")
    p.write_text(s)
else:
    # Only change NVK's already-implemented narrow fragment dependency path;
    # set before Vulkan instance/device creation, without requiring a TOML flag.
    p = sdk / "src/ui/rex_app.cpp"
    s = p.read_text()
    s = one(s, "  OnPreSetup(config_);", """  OnPreSetup(config_);
#if REX_PLATFORM_SWITCH
  // The patched NVK driver checks stage/access/layout eligibility before
  // replacing a full graphics WFI. No Vulkan API barrier is removed.
  if (::setenv("NVK_SWITCH_FRAG_BARRIER", "1", 1) != 0) {
    REXLOG_ERROR("TT_008F failed to set NVK fragment barrier mode");
    return false;
  }
  REXLOG_INFO("TT_008F NVK_SWITCH_FRAG_BARRIER=1; host target path");
#endif""")
    p.write_text(s)
    p = sdk / "src/graphics/vulkan/render_target_cache.cpp"
    s = p.read_text()
    s = one(s, '  if (REXCVAR_GET(render_target_path_vulkan) == "fsi") {',
            '  if (false) {  // 008F controlled host-target reference')
    p.write_text(s)

    # Calibrate timestamps from the already-linked GM20B NVK driver.
    # Upstream mesa-switch 7b1eb23106e16a02b78e1bcdd65388062d5dcaaa:
    # PTIMER uses 31.25MHz units but runs from a 19.2MHz reference.
    # Restrict to the pinned Switch device and old erroneous 1ns report.
    p = sdk / "src/graphics/vulkan/command_processor.cpp"
    s = p.read_text()
    s = one(s, "        uint32_t count = 0;\n        ifn.vkGetPhysicalDeviceQueueFamilyProperties",
            """        if (props.vendorID == 0x10DE && props.deviceID == 0x0FE0 &&
            props.limits.timestampPeriod == 1.0f) {
          props.limits.timestampPeriod = 31250000.0f / 19200000.0f;
        }
        uint32_t count = 0;
        ifn.vkGetPhysicalDeviceQueueFamilyProperties""")
    p.write_text(s)
print("TT_GAME PASS", variant, "graphics workload patch; primary batching disabled")
