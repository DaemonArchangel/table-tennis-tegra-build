#!/usr/bin/env python3
"""008H: change only the GM20B fragment subtile allocation preset.
Uses the existing pinned NVK driver knob. Retains all 008G instrumentation.
"""
from pathlib import Path
import sys

p = Path(sys.argv[1]) / "src/ui/rex_app.cpp"
s = p.read_text()
anchor = '  REXLOG_INFO("TT_008F NVK_SWITCH_FRAG_BARRIER=1; host target path");'
replacement = anchor + """
  // Existing NVK shader push-state tuning, not a clock or shader semantic change.
  // T210 default 0x087f6080 -> deko3d >=3-color-output preset 0x20806080.
  // Keep the experiment isolated from barrier-mode and resolution changes.
  if (::setenv("NVK_SUBTILING_KNOB", "0x20806080", 1) != 0) {
    REXLOG_ERROR("TT_008H failed to set fragment subtile allocation");
    return false;
  }
  REXLOG_INFO("TT_008H NVK_SUBTILING_KNOB=0x20806080 (Maxwell fragment experiment)");"""
if s.count(anchor) != 1:
    raise ValueError("Unexpected 008H anchor")
p.write_text(s.replace(anchor, replacement, 1))
print("TT_GAME PASS 008H fragment subtile allocation preset")
