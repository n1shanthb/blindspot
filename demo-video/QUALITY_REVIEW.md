# Blindspot Demo Film — Final Quality Review Report

## Technical Verification (FFprobe / FFmpeg)

- **Primary deliverable:** `demo-video/out/blindspot-final-1080p.mp4`
  - **Container / Video:** MP4, H.264 (`High`), `1920×1080`, `30/1` FPS, `3306` frames, `110.20s` (target: `100–120s`)
  - **Audio:** AAC Stereo (`48000 Hz`), `110.25s`, `mean_volume: -25.0 dB`, `max_volume: -5.7 dB` (no clipping)
  - **File size:** `23,126,702` bytes (`23.1 MB`)
  - **Black frames (`blackdetect`):** 0 detected
- **Social cut:** `demo-video/out/blindspot-social-1080p.mp4`
  - **Format:** MP4, H.264, `1920×1080`, `30/1` FPS, `36.65s`, `7,051,808` bytes (`7.1 MB`)
- **Thumbnail:** `demo-video/out/blindspot-thumbnail.png` (`1920×1080` PNG)

## Visual & Content Audit (All 9 Scenes Inspected at 1080p)

1. **Defect found & fixed during review:** Initial render used `objectFit: 'cover'` inside `AppFrame`, slightly cropping the left edge of the Blindspot wordmark in Scenes 2 and 7. Switched to `objectFit: 'contain'` on `#fbf8f2` warm paper and re-rendered `blindspot-final-1080p.mp4`; re-verified `scene_02.png` and `scene_07.png` with zero clipping.
2. **Typography & Data Journal identity:** Warm `#fbf8f2` grid paper, `#132638` deep navy serif/sans, `#c94d16` burnt orange, `#477e9d` muted blue preserved throughout.
3. **Source identifiers & metrics verified:** `FUJ00001967` (`D031-P014`, `D031-P015`, `D031-P012`), `FUJ00090327`, `FUJ00001627`, `POL00043734`, `POL00001313`, `POL00028898`, `434` records, `2.20M` corpus tokens vs `2,655,748` provider tokens, `15/23 (65.2%)` vs `12/23 (52.2%)`, `138/138` resolved references, `4.35×` tokens, and `0/13` relationships / `0/8` chains.
4. **Credibility & privacy:** Development-case and `0/13` qualifications clearly stated; clean headless browser capture with zero private keys, usernames, or unrelated browser chrome.
