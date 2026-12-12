"""Verify Data Journal UI across 1440x900, 1280x800, and 390x844, capturing all major screens."""
import subprocess
import sys
import time
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE = Path(r"e:\avent\blindspot_gate")
SHOTS = BASE / "screenshots_v2"
SHOTS.mkdir(parents=True, exist_ok=True)


def main():
    srv = subprocess.Popen(
        [sys.executable, str(BASE / "blindspot" / "server.py"), "8768"],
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

            # 1. Overview
            page.goto("http://127.0.0.1:8768/#overview")
            page.wait_for_selector("h1")
            page.wait_for_timeout(300)
            page.screenshot(path=str(SHOTS / "01_overview_1440.png"))

            # 2. Workspace (Narrative & Graph)
            page.locator("button[data-view='workspace']").first.click()
            page.wait_for_selector(".workspace")
            page.wait_for_timeout(300)
            page.screenshot(path=str(SHOTS / "02_workspace_1440.png"))

            # 3. Certificate (7D)
            page.locator("button[data-wtab='certificate']").click()
            page.wait_for_selector(".dim-grid")
            page.wait_for_timeout(200)
            page.screenshot(path=str(SHOTS / "03_certificate_1440.png"))

            # 4. Documents (Source Viewer with verified span)
            page.locator("button[data-wtab='narrative']").click()
            page.wait_for_selector("button[data-docid]")
            page.locator("button[data-docid]").first.click()
            page.wait_for_selector("#source-sheet mark", timeout=10000)
            page.wait_for_timeout(300)
            page.screenshot(path=str(SHOTS / "04_documents_1440.png"))

            # 5. Benchmark
            page.locator("button[data-view='benchmark']").click()
            page.wait_for_selector(".bars")
            page.wait_for_timeout(200)
            page.screenshot(path=str(SHOTS / "05_benchmark_1440.png"))

            # 6. Report
            page.locator("button[data-view='report']").click()
            page.wait_for_selector("#export-md")
            page.wait_for_timeout(200)
            page.screenshot(path=str(SHOTS / "06_report_1440.png"))

            # 7. New / Live Investigation
            page.locator("button[data-view='new']").click()
            page.wait_for_selector("#live-start")
            page.locator("#live-start").click()
            empty_err = page.locator("#live-status").inner_text()
            page.wait_for_timeout(200)
            page.screenshot(path=str(SHOTS / "07_new_live_1440.png"))

            # Check horizontal overflow at 1440x900, 1280x800, 390x844
            overflow = {}
            for vp in [(1440, 900), (1280, 800), (390, 844)]:
                page.set_viewport_size({"width": vp[0], "height": vp[1]})
                page.goto("http://127.0.0.1:8768/#workspace")
                page.wait_for_selector(".workspace")
                sw = page.evaluate("document.documentElement.scrollWidth")
                iw = page.evaluate("window.innerWidth")
                overflow[f"{vp[0]}x{vp[1]}"] = {"scrollWidth": sw, "innerWidth": iw, "ok": sw <= iw}

            print("page_errors:", errs)
            print("empty_key_err:", empty_err)
            print("overflow:", overflow)
            b.close()
    finally:
        srv.terminate()


if __name__ == "__main__":
    main()
