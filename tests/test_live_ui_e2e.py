"""Priority 6: End-to-end live browser UI test & screenshot capture."""
import subprocess
import sys
import time
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE = Path(__file__).resolve().parent.parent
SHOTS = BASE / "screenshots"
SHOTS.mkdir(parents=True, exist_ok=True)


def load_key() -> str:
    for line in Path(r"e:\avent\.env").read_text(encoding="utf-8").splitlines():
        if line.strip().startswith("SUBQ_API_KEY="):
            return line.split("=", 1)[1].strip()
    raise RuntimeError("SUBQ_API_KEY missing")


def main():
    key = load_key()
    srv = subprocess.Popen(
        [sys.executable, str(BASE / "blindspot" / "server.py"), "8767"],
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
            page = b.new_page(viewport={"width": 1366, "height": 900})
            errs = []
            page.on("pageerror", lambda e: errs.append(str(e)))
            page.goto("http://127.0.0.1:8767")
            page.wait_for_selector(".case-item")
            page.locator(".verified-link").first.click()
            page.wait_for_selector("mark.verified", timeout=10000)
            page.screenshot(path=str(SHOTS / "01_explorer_and_viewer.png"))

            page.get_by_role("button", name="Flagship C1 Walkthrough").click()
            page.wait_for_timeout(300)
            page.screenshot(path=str(SHOTS / "02_flagship_c1.png"))

            page.get_by_role("button", name="Benchmark (v1 & v2)").click()
            page.wait_for_timeout(300)
            page.screenshot(path=str(SHOTS / "03_benchmark_v1_v2.png"))

            page.get_by_role("button", name="Live Investigation").click()
            page.locator("#live-run-btn").click()
            err_msg = page.locator("#live-status").inner_text()

            page.locator("#live-key").fill(key)
            page.locator("#live-obj").fill(
                "Case LIVE_01: Determine whether Branch 106129 (PC0153498, 2008) was user error or documented software defect, "
                "and whether independent ledger causation is proven."
            )
            page.locator("#live-paste").fill(
                "DOCUMENT POL00001313 (18-Feb-2008, T80): Branch 106129 appears to have been affected by a known software problem "
                "(PC0153498) which causes a non-zero trading position (+186.73), a receipts and payments mismatch and an incorrect "
                "discrepancy. Defect cause updated to 14: Development - Code. Closed -- Advice after Investigation."
            )
            page.locator("#live-run-btn").click()
            page.wait_for_function(
                "() => document.querySelector('#live-status').innerText.includes('Completed')",
                timeout=180000,
            )
            live_status = page.locator("#live-status").inner_text()
            live_json = page.locator("#live-results").inner_text()
            page.screenshot(path=str(SHOTS / "04_live_investigation.png"))

            print("page_errors:", errs)
            print("empty_key_error_msg:", err_msg)
            print("live_status:", live_status)
            print("live_results_len:", len(live_json))
            b.close()
    finally:
        srv.terminate()


if __name__ == "__main__":
    main()
