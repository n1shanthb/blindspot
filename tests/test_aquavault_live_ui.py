"""End-to-end live browser UI test on unfamiliar AquaVault corpus (19 docs, 6 formats)."""
import json
import subprocess
import sys
import time
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))
from blindspot import transport

CORPUS = BASE / "examples" / "aquavault"
SHOTS = BASE / "screenshots_audit"
SHOTS.mkdir(parents=True, exist_ok=True)


def main():
    key = transport.getkey()
    upload_files = sorted(str(p) for p in CORPUS.iterdir() if p.name != "frozen_expected_outcomes.json")
    assert len(upload_files) == 19, f"Expected 19 upload files, got {len(upload_files)}"

    srv = subprocess.Popen(
        [sys.executable, str(BASE / "blindspot" / "server.py"), "8771"],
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

            page.goto("http://127.0.0.1:8771/#new")
            page.wait_for_selector("#dropzone")
            page.set_input_files("#files", upload_files)
            page.locator("#live-title").fill("AquaVault Municipal Water Audit (2022-2025)")
            page.locator("#live-obj").fill(
                "Audit four claims across the supplied records: (1) Zone North-7 turbidity lockout compliance in March 2024; "
                "(2) Zone South-4 420-liter dosing variance in June 2024 (evaporation vs firmware bug FW-882); "
                "(3) Pump Station B-12 WO-9941 pressure-relief valve retrofit completion claim; "
                "(4) Zone West-9 Nov 2023 billing meter under-reads."
            )
            page.locator("#live-key").fill(key)
            page.wait_for_timeout(300)
            page.screenshot(path=str(SHOTS / "live_00_setup_1440.png"))

            t0 = time.time()
            page.locator("#live-start").click()

            # Wait for either live mode transition OR an error notice on #new
            page.wait_for_selector("#mode-badge.live, aside.inspector .notice", timeout=360000)
            if page.locator("aside.inspector .notice").count() > 0 and page.locator("#mode-badge.live").count() == 0:
                err_txt = page.locator("aside.inspector .notice").inner_text()
                raise RuntimeError(f"Live UI reported error: {err_txt}")
            wall_s = round(time.time() - t0, 2)
            page.wait_for_selector(".atlas-mark", timeout=15000)
            page.wait_for_timeout(300)
            page.screenshot(path=str(SHOTS / "live_01_overview_1440.png"))

            # Workspace Graph + Node select
            page.locator("button[data-view='workspace']").first.click()
            page.wait_for_selector(".canvas-node")
            page.locator(".canvas-node").first.click()
            page.wait_for_timeout(200)
            page.screenshot(path=str(SHOTS / "live_02_workspace_graph_1440.png"))

            # Assessment 7D + Adversarial Review
            page.locator("button[data-wtab='certificate']").click()
            page.wait_for_selector("details.dim-acc")
            page.locator("details.dim-acc summary").first.click()
            page.wait_for_timeout(200)
            page.screenshot(path=str(SHOTS / "live_03_certificate_1440.png"))

            # Document Reader (verify live doc text loads cleanly!)
            page.locator("button[data-view='documents']").click()
            page.wait_for_selector("#reader-body .reader-section", timeout=10000)
            page.wait_for_timeout(200)
            page.screenshot(path=str(SHOTS / "live_04_reader_1440.png"))

            # Report
            page.locator("button[data-view='report']").click()
            page.wait_for_selector("#export-md")
            page.wait_for_timeout(200)
            page.screenshot(path=str(SHOTS / "live_05_report_1440.png"))

            # Verify persistence across browser reload!
            page.reload()
            page.wait_for_selector("#mode-badge.live", timeout=15000)
            reloaded_title = page.locator("h1").inner_text()

            # Check saved investigations API
            invs = page.evaluate("fetch('/api/investigations').then(r => r.json())")
            latest_id = invs["investigations"][0]["id"]
            inv_full = page.evaluate(f"fetch('/api/investigation?id={latest_id}').then(r => r.json())")

            # Verify no Horizon leakage in live investigation
            inv_str = json.dumps(inv_full)
            horizon_leaks = [w for w in ("POL00001313", "POL00028898", "PC0153498", "Horizon Online", "Callendar Square") if w in inv_str]

            print(json.dumps({
                "wall_s": wall_s,
                "page_errors": errs,
                "reloaded_title": reloaded_title,
                "latest_id": latest_id,
                "status": inv_full.get("status"),
                "corpus_summary": {k: v for k, v in (inv_full.get("corpus_summary") or {}).items() if k != "documents_all"},
                "run_usage": inv_full.get("run_usage"),
                "stage_cd_usage": inv_full.get("stage_cd_usage"),
                "elapsed_s": inv_full.get("elapsed_s"),
                "stage_cd_elapsed_s": inv_full.get("stage_cd_elapsed_s"),
                "horizon_leaks": horizon_leaks,
                "certificates_summary": [
                    {
                        "case_id": c.get("case_id"),
                        "stage_a": c.get("final_epistemic_status"),
                        "stage_cd": (c.get("stage_cd_review") or {}).get("derived_status"),
                        "verified_quotes": sum(1 for q in (c.get("verified_exact_quotes") or []) if q.get("verified")),
                    }
                    for c in (inv_full.get("certificates") or [])
                ],
            }, indent=2))
            b.close()
    finally:
        srv.terminate()


if __name__ == "__main__":
    main()
