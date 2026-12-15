"""Capture genuine 1920x1080 Blindspot Data Journal footage using a clean Playwright browser."""
from pathlib import Path
import shutil
import subprocess
import time
from playwright.sync_api import sync_playwright

BASE_URL = "http://127.0.0.1:8765"
OUT_DIR = Path(__file__).resolve().parent.parent / "public" / "captures"
RAW_DIR = Path(__file__).resolve().parent.parent / "raw_captures"


def smooth_scroll(page, target_y: int, steps: int = 24, delay_s: float = 0.03):
    current = page.evaluate("window.scrollY")
    for i in range(1, steps + 1):
        t = i / steps
        # easeInOutCubic
        eased = 4 * t * t * t if t < 0.5 else 1 - pow(-2 * t + 2, 3) / 2
        y = int(current + (target_y - current) * eased)
        page.evaluate(f"window.scrollTo(0, {y})")
        time.sleep(delay_s)


def transcode_to_mp4(webm_path: Path, mp4_path: Path):
    mp4_path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(webm_path),
            "-vf",
            "fps=30,scale=1920:1080:flags=lanczos",
            "-c:v",
            "libx264",
            "-preset",
            "medium",
            "-crf",
            "16",
            "-pix_fmt",
            "yuv420p",
            "-an",
            str(mp4_path),
        ],
        check=True,
        capture_output=True,
    )


def record_clip(p, name: str, fn):
    clip_raw = RAW_DIR / name
    if clip_raw.exists():
        shutil.rmtree(clip_raw)
    clip_raw.mkdir(parents=True, exist_ok=True)

    browser = p.chromium.launch(headless=True)
    context = browser.new_context(
        viewport={"width": 1920, "height": 1080},
        device_scale_factor=1,
        record_video_dir=str(clip_raw),
        record_video_size={"width": 1920, "height": 1080},
    )
    page = context.new_page()
    # Wait for initial app load before recording interactions
    page.goto(BASE_URL, wait_until="networkidle")
    page.wait_for_selector("h1", timeout=15000)
    time.sleep(0.6)
    fn(page)
    video_path = Path(page.video.path())
    context.close()
    browser.close()

    out_mp4 = OUT_DIR / f"{name}.mp4"
    transcode_to_mp4(video_path, out_mp4)
    print(f"Captured {out_mp4}")


def clip_overview(page):
    time.sleep(1.0)
    # Hover over a few atlas marks to show real interactive metadata tooltip
    marks = page.locator(".atlas-mark")
    if marks.count() > 20:
        marks.nth(10).hover()
        time.sleep(1.1)
        marks.nth(35).hover()
        time.sleep(1.1)
    smooth_scroll(page, 380, steps=28, delay_s=0.03)
    time.sleep(1.4)
    smooth_scroll(page, 0, steps=20, delay_s=0.025)
    time.sleep(0.8)


def clip_q007_walkthrough(page):
    page.click("#open-q007-wt")
    page.wait_for_selector(".walkthrough", timeout=10000)
    time.sleep(2.0)
    # Chapter 2: Delivery (D031-P014)
    page.click("#wt-next")
    time.sleep(2.4)
    # Chapter 3: Escalation (D031-P015)
    page.click("#wt-next")
    time.sleep(2.4)
    # Chapter 4: Verification limit (D031-P012)
    page.click("#wt-next")
    time.sleep(2.8)
    # Chapter 5: Adaptive retrieval miss & 0/13 disclosure
    page.click("#wt-next")
    time.sleep(2.8)


def clip_source_reader(page):
    page.click("#open-q007-wt")
    page.wait_for_selector(".walkthrough", timeout=10000)
    # Go to Chapter 4 (D031-P012) and click Inspect FUJ00001967
    page.click("#wt-next")
    time.sleep(0.4)
    page.click("#wt-next")
    time.sleep(0.4)
    page.click("#wt-next")
    time.sleep(0.6)
    page.locator("[data-docid='FUJ00001967']").click()
    page.wait_for_selector("#doc-search", timeout=10000)
    time.sleep(1.5)
    page.fill("#doc-search", "financial integrity")
    time.sleep(1.6)
    smooth_scroll(page, 260, steps=22, delay_s=0.03)
    time.sleep(1.5)


def clip_c1_walkthrough(page):
    page.click("#open-flagship-wt")
    page.wait_for_selector(".walkthrough", timeout=10000)
    time.sleep(1.5)
    # Chapter 2: 2008 POL00001313
    page.click("#wt-next")
    time.sleep(2.0)
    # Chapter 3: 2010 POL00028898
    page.click("#wt-next")
    time.sleep(2.0)
    # Chapter 4: Connect the evidence
    page.click("#wt-next")
    time.sleep(2.0)
    # Exit to Evidence Graph
    page.click("#wt-exit")
    page.wait_for_selector("#canvas-stage", timeout=10000)
    time.sleep(1.8)


def clip_benchmark(page):
    page.locator("nav button[data-view='benchmark']").click()
    page.wait_for_selector("h1", timeout=10000)
    time.sleep(2.2)
    smooth_scroll(page, 420, steps=26, delay_s=0.03)
    time.sleep(2.2)
    smooth_scroll(page, 820, steps=26, delay_s=0.03)
    time.sleep(2.0)


def clip_report(page):
    page.locator("nav button[data-view='report']").click()
    page.wait_for_selector("h1", timeout=10000)
    time.sleep(1.8)
    smooth_scroll(page, 360, steps=24, delay_s=0.03)
    time.sleep(1.8)


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        for name, fn in [
            ("01_overview", clip_overview),
            ("02_q007_walkthrough", clip_q007_walkthrough),
            ("03_source_reader", clip_source_reader),
            ("04_c1_walkthrough", clip_c1_walkthrough),
            ("05_benchmark", clip_benchmark),
            ("06_report", clip_report),
        ]:
            record_clip(p, name, fn)
    if RAW_DIR.exists():
        shutil.rmtree(RAW_DIR)
    print("All 6 Blindspot product clips captured cleanly.")


if __name__ == "__main__":
    main()
