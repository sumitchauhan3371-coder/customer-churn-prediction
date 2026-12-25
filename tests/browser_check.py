"""Check the real Streamlit server using an installed Chrome browser."""
import csv
from pathlib import Path
import subprocess
import sys
import time
import urllib.request

from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8501"
ROOT = Path(__file__).resolve().parents[1]
HEADING, DOWNLOAD, ROWS = ('Outreach planner', 'Download shortlist', 100)
PREVIEW = ROOT / "preview.png"


def ready(process):
    for _ in range(100):
        if process.poll() is not None:
            raise RuntimeError("Streamlit exited during startup")
        try:
            with urllib.request.urlopen(BASE + "/_stcore/health", timeout=1) as response:
                if response.status == 200:
                    return
        except OSError:
            time.sleep(.15)
    raise TimeoutError("Streamlit did not start")


def check():
    with sync_playwright() as runner:
        browser = runner.chromium.launch(channel="chrome", headless=True)
        page = browser.new_page(viewport={"width": 1480, "height": 1030})
        page.set_default_timeout(20000)
        page.goto(BASE)
        page.get_by_role("heading", name=HEADING, exact=True).wait_for()
        chart = page.locator(".vega-embed canvas, .vega-embed svg.marks").first
        chart.wait_for()
        assert chart.bounding_box()["width"] > 200
        button = page.get_by_role("button", name=DOWNLOAD)
        button.wait_for()
        assert not page.get_by_test_id("stException").count()
        page.screenshot(path=str(PREVIEW), animations="disabled")
        with page.expect_download() as pending:
            button.click()
        download = pending.value
        with download.path().open(encoding="utf-8-sig", newline="") as handle:
            rows = list(csv.DictReader(handle))
        assert len(rows) == ROWS, (len(rows), ROWS)
        print(f"{HEADING} dashboard ready. Rendered chart and downloaded {len(rows)} rows.")
        page.set_viewport_size({"width": 390, "height": 844})
        page.reload()
        page.get_by_role("heading", name=HEADING, exact=True).wait_for()
        chart.wait_for()
        assert not page.get_by_test_id("stException").count()
        print("Mobile chart rendered.")
        browser.close()


if __name__=="__main__":
    server = subprocess.Popen([sys.executable,"-m","streamlit","run","app.py",
                               "--server.headless=true","--server.address=127.0.0.1",
                               "--server.port=8501"], cwd=ROOT)
    try:
        ready(server)
        check()
    finally:
        server.terminate()
        server.wait(timeout=15)
