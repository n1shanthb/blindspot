"""Synthesize 9-scene documentary narration via edge-tts, measure durations, and emit manifest + SRT."""
import json
import math
from pathlib import Path
import re
import subprocess
import wave
import struct

ROOT = Path(__file__).resolve().parent.parent
AUDIO_DIR = ROOT / "public" / "audio"
SFX_DIR = ROOT / "public" / "sfx"
MANIFEST_PATH = ROOT / "src" / "narration_manifest.json"
SRT_PATH = ROOT.parent / "demo-video" / "subtitles.srt"
SCRIPT_PATH = ROOT.parent / "demo-video" / "narration-script.md"

VOICE = "en-US-AndrewNeural"
FPS = 30

SCENES = [
    {
        "id": "s01",
        "title": "Scene 1 — The overlooked evidence",
        "min_sec": 9.0,
        "lead_in_sec": 0.9,
        "text": "When an investigation spans millions of tokens, a single overlooked document can change what the evidence establishes.",
    },
    {
        "id": "s02",
        "title": "Scene 2 — The real archive",
        "min_sec": 12.2,
        "lead_in_sec": 0.6,
        "text": "Blindspot brings 434 authentic records from the UK Post Office Horizon archive into a single long-context discovery workflow powered by SubQ Savant.",
    },
    {
        "id": "s03",
        "title": "Scene 3 — The investigation question",
        "min_sec": 9.6,
        "lead_in_sec": 0.6,
        "text": "Consider one question. Does a successful transaction correction log establish that the underlying accounts are financially sound?",
    },
    {
        "id": "s04",
        "title": "Scene 4 — The retrieval miss",
        "min_sec": 10.2,
        "lead_in_sec": 0.6,
        "text": "Adaptive retrieval selected 54 records, but missed the specification containing all three required passages.",
    },
    {
        "id": "s05",
        "title": "Scene 5 — The full-context discovery",
        "min_sec": 18.2,
        "lead_in_sec": 0.6,
        "text": "Full-context Savant recovered all three. The delivery procedure. The escalation requirement. And the crucial qualification: the POLMIS stream must not be used to verify financial integrity because it lacks formal reconciliation with POLFS.",
    },
    {
        "id": "s06",
        "title": "Scene 6 — What the evidence changes",
        "min_sec": 9.5,
        "lead_in_sec": 0.6,
        "text": "Finding the correction procedure is not enough. The qualification changes what a reviewer can responsibly conclude.",
    },
    {
        "id": "s07",
        "title": "Scene 7 — Beyond one document",
        "min_sec": 12.4,
        "lead_in_sec": 0.6,
        "text": "Reviewers can also follow technical findings across software releases, inspect original source passages and distinguish documented system defects from unproven individual causation.",
    },
    {
        "id": "s08",
        "title": "Scene 8 — Measured results",
        "min_sec": 20.5,
        "lead_in_sec": 0.6,
        "text": "Across eight development questions, full context recovered fifteen of twenty-three required passages, compared with twelve using adaptive retrieval. Every full-context passage reference resolved to original source text. Automated reconciliation remains unfinished, so Blindspot keeps human judgment in control.",
    },
    {
        "id": "s09",
        "title": "Scene 9 — Closing",
        "min_sec": 8.5,
        "lead_in_sec": 0.6,
        "text": "Blindspot doesn't replace investigators. It helps ensure important evidence reaches them.",
    },
]


def probe_duration(path: Path) -> float:
    out = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        text=True,
    ).strip()
    return float(out)


def fmt_srt_time(sec: float) -> str:
    ms = int(round(sec * 1000))
    h = ms // 3600000
    ms %= 3600000
    m = ms // 60000
    ms %= 60000
    s = ms // 1000
    ms %= 1000
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def make_restrained_sfx():
    """Generate subtle, royalty-free editorial audio cues (sine/harmonic envelopes)."""
    SFX_DIR.mkdir(parents=True, exist_ok=True)
    sr = 44100

    def write_tone(name: str, freqs: list[tuple[float, float]], dur: float, gain: float = 0.08):
        wav_path = SFX_DIR / f"{name}.wav"
        mp3_path = SFX_DIR / f"{name}.mp3"
        n = int(sr * dur)
        with wave.open(str(wav_path), "w") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sr)
            frames = bytearray()
            for i in range(n):
                t = i / sr
                env = math.sin(math.pi * min(1.0, t / 0.02)) * math.exp(-t / (dur * 0.35))
                val = 0.0
                for f, w in freqs:
                    val += w * math.sin(2 * math.pi * f * t)
                sample = max(-1.0, min(1.0, val * env * gain))
                frames.extend(struct.pack("<h", int(sample * 32767)))
            wf.writeframes(bytes(frames))
        subprocess.run(["ffmpeg", "-y", "-i", str(wav_path), "-b:a", "128k", str(mp3_path)], check=True, capture_output=True)
        wav_path.unlink(missing_ok=True)

    # Restrained editorial cues
    write_tone("transition", [(220, 0.7), (330, 0.3)], 0.35, gain=0.06)
    write_tone("highlight", [(523.25, 0.65), (783.99, 0.35)], 0.28, gain=0.07)
    write_tone("reveal", [(392.00, 0.6), (587.33, 0.4)], 0.32, gain=0.065)
    write_tone("benchmark", [(440.00, 0.55), (659.25, 0.45)], 0.30, gain=0.065)


def main():
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)

    make_restrained_sfx()

    scenes_out = []
    srt_blocks = []
    script_lines = [
        "# Blindspot — Competition Demo Film Narration Script",
        "",
        f"Voice: `{VOICE}` (local neural TTS via `edge-tts`) · Target: 100–120s @ {FPS} FPS",
        "",
    ]

    cursor_sec = 0.0
    srt_idx = 1

    for sc in SCENES:
        mp3_path = AUDIO_DIR / f"{sc['id']}.mp3"
        vtt_path = AUDIO_DIR / f"{sc['id']}.vtt"
        if not mp3_path.exists():
            subprocess.run(
                [
                    "edge-tts",
                    "--voice",
                    VOICE,
                    "--rate=-3%",
                    "--text",
                    sc["text"],
                    "--write-media",
                    str(mp3_path),
                    "--write-subtitles",
                    str(vtt_path),
                ],
                check=True,
                capture_output=True,
            )
        audio_dur = probe_duration(mp3_path)
        scene_dur = max(sc["min_sec"], sc["lead_in_sec"] + audio_dur + 0.9)
        scene_frames = int(round(scene_dur * FPS))
        scene_dur_exact = scene_frames / FPS
        start_sec = cursor_sec
        end_sec = start_sec + scene_dur_exact

        audio_start_sec = start_sec + sc["lead_in_sec"]
        audio_end_sec = audio_start_sec + audio_dur

        # Split long narration into clean 1-2 line SRT cues if needed
        sentences = [s.strip() for s in re.split(r"(?<=[.?!])\s+", sc["text"]) if s.strip()]
        total_chars = sum(len(s) for s in sentences)
        s_cursor = audio_start_sec
        for sent in sentences:
            frac = len(sent) / max(1, total_chars)
            sent_dur = audio_dur * frac
            srt_blocks.append(
                f"{srt_idx}\n{fmt_srt_time(s_cursor)} --> {fmt_srt_time(s_cursor + sent_dur)}\n{sent}\n"
            )
            srt_idx += 1
            s_cursor += sent_dur

        scenes_out.append({
            "id": sc["id"],
            "title": sc["title"],
            "text": sc["text"],
            "audioFile": f"audio/{sc['id']}.mp3",
            "audioDurationSec": round(audio_dur, 3),
            "leadInFrames": int(round(sc["lead_in_sec"] * FPS)),
            "startSec": round(start_sec, 3),
            "durationSec": round(scene_dur_exact, 3),
            "startFrame": int(round(start_sec * FPS)),
            "durationFrames": scene_frames,
        })

        script_lines.extend([
            f"## {sc['title']} ({start_sec:.1f}s – {end_sec:.1f}s · {scene_dur_exact:.1f}s)",
            "",
            f"- **Audio duration:** {audio_dur:.2f}s (lead-in {sc['lead_in_sec']:.1f}s)",
            f"- **Narration:** \"{sc['text']}\"",
            "",
        ])

        cursor_sec = end_sec

    total_frames = sum(s["durationFrames"] for s in scenes_out)
    manifest = {
        "fps": FPS,
        "totalFrames": total_frames,
        "totalDurationSec": round(total_frames / FPS, 3),
        "voice": VOICE,
        "scenes": scenes_out,
    }
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    SRT_PATH.write_text("\n".join(srt_blocks), encoding="utf-8")
    SCRIPT_PATH.write_text("\n".join(script_lines), encoding="utf-8")
    print(f"Generated {len(scenes_out)} narration clips. Total duration: {manifest['totalDurationSec']}s ({total_frames} frames)")


if __name__ == "__main__":
    main()
