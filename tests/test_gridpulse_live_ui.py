"""Fresh 8-case GridPulse uninterrupted live browser E2E verification."""
import json
import subprocess
import sys
import time
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))
from blindspot import transport

CORPUS = BASE / "examples" / "gridpulse"
SHOTS = BASE / "screenshots_audit"
SHOTS.mkdir(parents=True, exist_ok=True)


def main():
    key = transport.getkey()
    upload_files = sorted(str(p) for p in CORPUS.iterdir() if p.name != "frozen_expected_outcomes.json")
    assert len(upload_files) == 16

    srv = subprocess.Popen(
        [sys.executable, str(BASE / "blindspot" / "server.py"), "8776"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    import urllib.request
    for _ in range(20):
        try:
            urllib.request.urlopen("http://127.0.0.1:8776/api/health", timeout=1)
            break
        except Exception:
            time.sleep(0.5)
    try:
        with sync_playwright() as p:
            b = p.chromium.launch(
                executable_path=r"C:\Users\Nishanth\AppData\Local\ms-playwright\chromium-1228\chrome-win64\chrome.exe",
                headless=True,
            )
            page = b.new_page(viewport={"width": 1440, "height": 900})
            errs = []
            page.on("pageerror", lambda e: errs.append(str(e)))

            page.goto("http://127.0.0.1:8776/#new")
            page.wait_for_selector("#dropzone")
            page.set_input_files("#files", upload_files)
            page.locator("#live-title").fill("GridPulse Substation Operations Audit (2024)")
            page.locator("#live-obj").fill(
                "Evaluate 8 claims: "
                "(V1) Substation North-4 logged transformer oil temperature <= 85.0C on 2024-04-12; "
                "(V2) North-4 SCADA snapshots on 2024-04-12 satisfy SLA Section 1.2 for that date; "
                "(V3) West-2 Breaker Bay B-09 grounding retrofit passed physical torque check and signed CS-44; "
                "(V4) East-7 Feeder F-12 trip on 2024-06-11 was caused solely by operator switching error (no firmware defect); "
                "(V5) South-1 standby generator weekly load-bank test actually operated in 2024; "
                "(V6) North-40 2021 dielectric test applies to North-4 2024 oil temperature SLA; "
                "(V7) Central-3 Feeder F-03 outage root cause on 2024-07-08 (tree contact on span 14 vs insulator flashover); "
                "(V8) Independent PMU/breaker event-recorder logs prove RLY-410 caused the East-7 F-12 trip."
            )
            page.locator("#live-key").fill(key)
            page.wait_for_timeout(300)

            t0 = time.time()
            page.locator("#live-start").click()
            page.wait_for_selector("#mode-badge.live, aside.inspector .notice", timeout=600000)
            if page.locator("#mode-badge.live").count() == 0:
                raise RuntimeError(f"Live UI error: {page.locator('aside.inspector .notice').inner_text()}")
            wall_s = round(time.time() - t0, 2)
            page.wait_for_selector(".atlas-mark", timeout=15000)
            page.screenshot(path=str(SHOTS / "grid_01_overview_1440.png"))

            page.locator("button[data-view='workspace']").first.click()
            page.wait_for_selector(".canvas-node")
            page.screenshot(path=str(SHOTS / "grid_02_workspace_1440.png"))

            page.locator("button[data-wtab='narrative']").click()
            page.wait_for_timeout(200)
            page.screenshot(path=str(SHOTS / "grid_03_contract_obligations_1440.png"))

            page.locator("button[data-view='report']").first.click()
            page.wait_for_selector("#export-md")
            page.screenshot(path=str(SHOTS / "grid_04_report_1440.png"))

            invs = page.evaluate("fetch('/api/investigations').then(r => r.json())")
            latest_id = invs["investigations"][0]["id"]
            inv_full = page.evaluate(f"fetch('/api/investigation?id={latest_id}').then(r => r.json())")

            print(json.dumps({
                "wall_s": wall_s,
                "page_errors": errs,
                "latest_id": latest_id,
                "status": inv_full.get("status"),
                "compile_usage": inv_full.get("run_usage"),
                "stage_cd_usage": inv_full.get("stage_cd_usage"),
                "compile_elapsed_s": inv_full.get("elapsed_s"),
                "stage_cd_elapsed_s": inv_full.get("stage_cd_elapsed_s"),
                "certificates": [
                    {
                        "case_id": c.get("case_id"),
                        "claim_type": c.get("claim_type"),
                        "stage_a": c.get("final_epistemic_status"),
                        "final": (c.get("stage_cd_review") or {}).get("derived_status"),
                        "reason": (c.get("stage_cd_review") or {}).get("status_change_reason"),
                        "drift_flags": (c.get("stage_cd_review") or {}).get("drift_flags"),
                        "verified_quotes": sum(1 for q in (c.get("quotations_audit") or []) if q.get("verified")),
                        "total_quotes": len(c.get("quotations_audit") or []),
                    }
                    for c in (inv_full.get("certificates") or [])
                ],
            }, indent=2))
            b.close()
    finally:
        srv.terminate()


if __name__ == "__main__":
    main()
