"""Multi-viewport visual & functional verification of refined Blindspot Data Journal UI."""
import subprocess
import sys
import time
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE = Path(r"e:\avent\blindspot_gate")
SHOTS = BASE / "screenshots_v3"
SHOTS.mkdir(parents=True, exist_ok=True)


def main():
    srv = subprocess.Popen(
        [sys.executable, str(BASE / "blindspot" / "server.py"), "8769"],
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

            # 1. Overview (434-doc Evidence Atlas) at 1440x900
            page.goto("http://127.0.0.1:8769/#overview")
            page.wait_for_selector(".atlas-mark")
            atlas_rects = page.locator(".atlas-mark").count()
            page.screenshot(path=str(SHOTS / "01_overview_atlas_1440.png"))

            # 2. Workspace (Interactive Graph Canvas + Node Select)
            page.locator("button[data-view='workspace']").first.click()
            page.wait_for_selector(".canvas-node")
            page.locator(".canvas-node").nth(1).click()
            page.wait_for_timeout(200)
            page.screenshot(path=str(SHOTS / "02_workspace_graph_1440.png"))

            # 3. Flagship Walkthrough (Ch 2 + Ch 5 Map-Reduce compression trace)
            page.locator("button[data-wtab='walkthrough']").click()
            page.wait_for_selector(".walkthrough")
            page.locator("#wt-next").click()
            page.wait_for_timeout(200)
            page.screenshot(path=str(SHOTS / "03_walkthrough_1440.png"))
            page.locator("button[data-wt='4']").click()
            page.wait_for_timeout(200)
            page.screenshot(path=str(SHOTS / "03b_walkthrough_ch5_1440.png"))

            # 4. Structured 7D Certificate
            page.locator("button[data-wtab='certificate']").click()
            page.wait_for_selector("details.dim-acc")
            page.locator("details.dim-acc summary").first.click()
            page.wait_for_timeout(200)
            page.screenshot(path=str(SHOTS / "04_certificate_1440.png"))

            # 5. Archival Document Reader
            page.locator("button[data-view='documents']").click()
            page.wait_for_selector("#reader-body mark", timeout=10000)
            page.wait_for_timeout(200)
            page.screenshot(path=str(SHOTS / "05_reader_1440.png"))

            # 6. Benchmark Lab (bars + scatterplot)
            page.locator("button[data-view='benchmark']").click()
            page.wait_for_selector(".chart-grid")
            page.wait_for_timeout(200)
            page.screenshot(path=str(SHOTS / "06_benchmark_1440.png"))

            # 7. Report
            page.locator("button[data-view='report']").click()
            page.wait_for_selector("#export-md")
            page.wait_for_timeout(200)
            page.screenshot(path=str(SHOTS / "07_report_1440.png"))

            # 8. New / Live Investigation Setup
            page.locator("button[data-view='new']").click()
            page.wait_for_selector("#dropzone")
            page.locator("#live-paste").fill("POL00001313: Branch 106129 non-zero trading position +186.73 (PC0153498).")
            page.wait_for_timeout(200)
            page.screenshot(path=str(SHOTS / "08_new_live_1440.png"))

            # Multi-viewport overflow & screenshot checks (1920x1080, 1280x800, 390x844)
            overflow = {}
            for name, vp in [("1920x1080", (1920, 1080)), ("1280x800", (1280, 800)), ("390x844", (390, 844))]:
                page.set_viewport_size({"width": vp[0], "height": vp[1]})
                page.goto("http://127.0.0.1:8769/#overview")
                page.wait_for_selector(".atlas-mark")
                sw = page.evaluate("document.documentElement.scrollWidth")
                iw = page.evaluate("window.innerWidth")
                overflow[name] = {"scrollWidth": sw, "innerWidth": iw, "ok": sw <= iw}
                page.screenshot(path=str(SHOTS / f"09_overview_{name}.png"))

            print("atlas_rects:", atlas_rects)
            print("page_errors:", errs)
            print("overflow:", overflow)
            b.close()
    finally:
        srv.terminate()


if __name__ == "__main__":
    main()
