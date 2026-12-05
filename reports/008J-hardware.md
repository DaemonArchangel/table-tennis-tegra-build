# 008J hardware result — 2026-12-05

Capture: tabletennis_008.log, rex_profile(20261205-152223).log, rex_stderr(20261205-152223).log. 008I group=40x4 and 008J swap path=2 verified. Handheld 1020/307.2/1331.2 MHz. Four steady intro windows: 178.77,178.20,178.05,177.93 ms, median 178.125 (008I median 178.255; negligible difference). 42% CPU (100%=one core), 3 submissions, 4 resolves, 2 texture loads, ~1464 guest draws, ~30 transfer draws per frame. Queue submit ~49–50 ms/call. Video window 29.99 ms (33.35 fps by interval), two guest draws, 1 resolve, 4 texture loads. Later scene 174.86/174.99 ms (median 174.925), 75–84 draws, 4 resolves, 2 loads, 30 transfer draws, 34% CPU. Blocking Vulkan fence waits ~9.49–9.67 s per ten-second window. No full match or visual equivalence verified.

283/283 samples joined by submission ID. Group (draws,copies,loads,swap_path), n, median ms:
- (487,1,0,0) 36,19.32935
- (975,3,2,2) 36,71.86515
- (2,0,0,0) 68,83.0713 (range 82.4223–83.1282)
- (2,1,4,2) 75,29.3468 (movie)
- (27,1,0,0) 20,18.3796
- (55,3,2,2) 18,72.0365

The 83ms signature has 2 buffer and 6 image barriers, no attributed texture loads, guest resolves or swap gamma. Uncounted internal work/dependencies and timestamp placement remain possible. 93 emitted pressure warnings (logging suppresses repeats). GPU worker 85–86% kernel-waiting in first two steady windows. Native pressure is not proof of a driver bug. SaltyNX connection failures remain unrelated absent causal evidence. No additional speedup attributable to graphics gamma; retain 008I as reference. 008K (990fcf9, run 47486921945) passed CI, NRO 15918972310, ELF 15918862794. Test normal first, then separate optional L+R+ZL A/B lap during intro; send partial logs if hang. No additional speculative rendering changes until isolation results. Report stored outside diagnostics/** to avoid redundant build.
