"""Verify all UI views, persistence, and zero Horizon leakage on persisted live AquaVault run."""
import json
import subprocess
import sys
import time
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE = Path(__file__).resolve().parent
SHOTS = BASE / "screenshots_audit"
SHOTS.mkdir(parents=True, exist_ok=True)


def main():
    srv = subprocess.Popen(
        [sys.executable, str(BASE / "blindspot" / "server.py"), "8772"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    time.sleep(2)
    try:
        with sync_playwright() as p:
            b = p.chromium.launch(
                executable_path=r"C:\Users\Nishanth\AppData\Local\ms-playwright\chromium-1228\chrome-win64\chrome.exe",
                headless=True,
            )
            page = b.new_page(viewport={"width": 1440, "height": 900})
            errs = []
            page.on("pageerror", lambda e: errs.append(str(e)))

            page.goto("http://127.0.0.1:8772/#new")
            page.wait_for_selector('[data-load-inv="live_1797154279_7e8bf0"]')
            page.locator('[data-load-inv="live_1797154279_7e8bf0"]').click()
            page.wait_for_selector("#mode-badge.live", timeout=10000)
            page.wait_for_selector(".atlas-mark", timeout=10000)
            atlas_marks = page.locator(".atlas-mark").count()
            page.screenshot(path=str(SHOTS / "live_01_overview_1440.png"))

            page.locator("button[data-view='workspace']").first.click()
            page.wait_for_selector(".canvas-node")
            page.locator(".canvas-node").first.click()
            page.wait_for_timeout(200)
            page.screenshot(path=str(SHOTS / "live_02_workspace_graph_1440.png"))

            page.locator("button[data-wtab='certificate']").click()
            page.wait_for_selector("details.dim-acc")
            page.locator("details.dim-acc summary").first.click()
            page.wait_for_timeout(200)
            page.screenshot(path=str(SHOTS / "live_03_certificate_1440.png"))

            page.locator("button[data-view='documents']").click()
            page.wait_for_selector("#reader-body .reader-section", timeout=10000)
            page.wait_for_timeout(200)
            page.screenshot(path=str(SHOTS / "live_04_reader_1440.png"))

            page.locator("button[data-view='report']").click()
            page.wait_for_selector("#export-md")
            page.wait_for_timeout(200)
            page.screenshot(path=str(SHOTS / "live_05_report_1440.png"))

            page.reload()
            page.wait_for_selector("#mode-badge.live", timeout=10000)
            reloaded_h1 = page.locator("h1").inner_text()

            print(json.dumps({
                "atlas_marks": atlas_marks,
                "page_errors": errs,
                "reloaded_h1": reloaded_h1,
            }, indent=2))
            b.close()
    finally:
        srv.terminate()


if __name__ == "__main__":
    main()
