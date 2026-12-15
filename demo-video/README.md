# Blindspot Demo Video Workspace — Render Instructions

This workspace builds the **1920×1080, 30 FPS, H.264 MP4** competition demo film (`out/blindspot-final-1080p.mp4`), social cut (`out/blindspot-social-1080p.mp4`), and thumbnail (`out/blindspot-thumbnail.png`) using genuine Blindspot product captures, local neural TTS (`edge-tts`), and Remotion.

## Prerequisites

- Blindspot local server running in recorded (no-key) mode:
  ```bash
  python ../blindspot/server.py 8765
  ```
- Python 3.11+ with `playwright` and `edge-tts`
- Node.js 20+ with Remotion (`node_modules` linked from UltraDemo or installed locally)
- `ffmpeg` and `ffprobe` on `PATH`

## Reproducible Pipeline

1. **Capture genuine 1080p product footage:**
   ```bash
   python capture/record_blindspot.py
   ```
   Outputs 6 H.264 clips into `public/captures/`.

2. **Generate documentary narration, SFX, and synchronized SRT:**
   ```bash
   python tts/generate_narration.py
   ```
   Outputs `public/audio/s01.mp3`–`s09.mp3`, `public/sfx/*.mp3`, `src/narration_manifest.json`, `subtitles.srt`, and `narration-script.md`.

3. **Render the final deliverables:**
   ```bash
   npm run render
   npm run render:social
   npm run render:thumb
   ```
   Outputs:
   - `out/blindspot-final-1080p.mp4` (110.2s, 1920×1080, 30 FPS)
   - `out/blindspot-social-1080p.mp4` (36.6s, 1920×1080, 30 FPS)
   - `out/blindspot-thumbnail.png` (1920×1080 PNG)
