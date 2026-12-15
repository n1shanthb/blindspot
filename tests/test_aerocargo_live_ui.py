"""Uninterrupted browser E2E test on unfamiliar AeroCargo corpus (12 files, 6 formats)."""
import json
import subprocess
import sys
import time
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))
from blindspot import transport

CORPUS = BASE / "examples" / "aerocargo"
SHOTS = BASE / "screenshots_audit"
SHOTS.mkdir(parents=True, exist_ok=True)


def main():
    key = transport.getkey()
    upload_files = sorted(str(p) for p in CORPUS.iterdir() if p.name != "frozen_expected_outcomes.json")
    assert len(upload_files) == 12, f"Expected 12 upload files, got {len(upload_files)}"

    # Use DEVNULL so Windows pipe buffer never deadlocks during polling
    srv = subprocess.Popen(
        [sys.executable, str(BASE / "blindspot" / "server.py"), "8773"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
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

            page.goto("http://127.0.0.1:8773/#new")
            page.wait_for_selector("#dropzone")
            page.set_input_files("#files", upload_files)
            page.locator("#live-title").fill("AeroCargo Cold-Chain & Customs Audit (2024)")
            page.locator("#live-obj").fill(
                "Audit four claims: (1) Shipment AC-904 cold-chain temperature compliance (2.0C-8.0C) on 2024-08-15; "
                "(2) Customs bond CB-4412 Zurich clearance and CR-88 completion claim; "
                "(3) Shipment AC-919 +340kg discrepancy at Frankfurt hub (operator error vs ScaleFW v2.0.1 BUG-SC19); "
                "(4) Container RC-77 power outage at Rotterdam port on 2024-07-11."
            )
            page.locator("#live-key").fill(key)
            page.wait_for_timeout(300)

            t0 = time.time()
            page.locator("#live-start").click()

            # Uninterrupted wait for automatic transition into live Overview!
            page.wait_for_selector("#mode-badge.live, aside.inspector .notice", timeout=420000)
            if page.locator("#mode-badge.live").count() == 0:
                raise RuntimeError(f"Live UI error: {page.locator('aside.inspector .notice').inner_text()}")
            wall_s = round(time.time() - t0, 2)
            page.wait_for_selector(".atlas-mark", timeout=15000)
            page.wait_for_timeout(200)
            page.screenshot(path=str(SHOTS / "aero_01_overview_1440.png"))

            # Workspace Graph + Node select
            page.locator("button[data-view='workspace']").first.click()
            page.wait_for_selector(".canvas-node")
            page.locator(".canvas-node").first.click()
            page.wait_for_timeout(200)
            page.screenshot(path=str(SHOTS / "aero_02_workspace_graph_1440.png"))

            # Domain-Independent Assessment tab
            page.locator("button[data-wtab='certificate']").click()
            page.wait_for_selector("details.dim-acc")
            page.locator("details.dim-acc summary").first.click()
            page.wait_for_timeout(200)
            page.screenshot(path=str(SHOTS / "aero_03_assessment_1440.png"))

            # Document Reader
            page.locator("button[data-view='documents']").click()
            page.wait_for_selector("#reader-body .reader-section", timeout=10000)
            page.wait_for_timeout(200)
            page.screenshot(path=str(SHOTS / "aero_04_reader_1440.png"))

            # Report & Export
            page.locator("button[data-view='report']").click()
            page.wait_for_selector("#export-md")
            page.wait_for_timeout(200)
            page.screenshot(path=str(SHOTS / "aero_05_report_1440.png"))

            # Reload persistence check
            page.reload()
            page.wait_for_selector("#mode-badge.live", timeout=15000)
            reloaded_h1 = page.locator("h1").inner_text()

            invs = page.evaluate("fetch('/api/investigations').then(r => r.json())")
            latest_id = invs["investigations"][0]["id"]
            inv_full = page.evaluate(f"fetch('/api/investigation?id={latest_id}').then(r => r.json())")
            export_md = page.evaluate(f"fetch('/api/export?inv_id={latest_id}').then(r => r.text())")

            inv_str = json.dumps(inv_full)
            horizon_leaks = [w for w in ("POL00001313", "POL00028898", "PC0153498", "Horizon Online") if w in inv_str]

            print(json.dumps({
                "wall_s": wall_s,
                "page_errors": errs,
                "reloaded_h1": reloaded_h1,
                "latest_id": latest_id,
                "status": inv_full.get("status"),
                "horizon_leaks": horizon_leaks,
                "export_len": len(export_md),
                "run_usage": inv_full.get("run_usage"),
                "stage_cd_usage": inv_full.get("stage_cd_usage"),
                "elapsed_s": inv_full.get("elapsed_s"),
                "stage_cd_elapsed_s": inv_full.get("stage_cd_elapsed_s"),
                "certificates": [
                    {
                        "case_id": c.get("case_id"),
                        "claim_type": c.get("claim_type"),
                        "stage_a": c.get("final_epistemic_status"),
                        "reviewer": (c.get("stage_cd_review") or {}).get("reviewer_recommended_status"),
                        "final": (c.get("stage_cd_review") or {}).get("derived_status"),
                        "reason": (c.get("stage_cd_review") or {}).get("status_change_reason"),
                        "verified_quotes": sum(1 for q in (c.get("quotations_audit") or []) if q.get("verified")),
                    }
                    for c in (inv_full.get("certificates") or [])
                ],
            }, indent=2))
            b.close()
    finally:
        srv.terminate()


if __name__ == "__main__":
    main()
