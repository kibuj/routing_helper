"""Проходить інтерфейс у Chromium (Playwright), збирає помилки консолі й робить скріншоти в docs/screenshots.

Запуск:  python scripts/screenshots.py
"""
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "screenshots"
PORT = int(os.environ.get("PORT", "8765"))
URL = f"http://127.0.0.1:{PORT}"


def wait_up():
    for _ in range(50):
        try:
            urllib.request.urlopen(URL + "/api/health", timeout=1)
            return
        except Exception:
            time.sleep(0.2)
    raise RuntimeError("сервер не запустився")


def run():
    from playwright.sync_api import sync_playwright
    OUT.mkdir(parents=True, exist_ok=True)
    env = {**os.environ, "ROUTING_DATA_DIR": tempfile.mkdtemp(), "PYTHONPATH": str(ROOT)}
    srv = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(PORT)], cwd=ROOT, env=env,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    errors = []
    try:
        wait_up()
        with sync_playwright() as p:
            b = p.chromium.launch()
            page = b.new_page(viewport={"width": 1360, "height": 900}, device_scale_factor=1)
            page.on("console", lambda m: errors.append(f"console.{m.type}: {m.text}") if m.type in ("error", "warning") else None)
            page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
            page.goto(URL)
            page.wait_for_selector("svg.net")
            page.screenshot(path=OUT / "1-network.png")
            page.click('[data-act="go"][data-step="2"]')
            page.fill('[data-ui="centPct"]', "15")
            page.click('[data-act="trustCent"]')
            page.wait_for_selector("svg.net circle[fill='#E02020']")
            page.screenshot(path=OUT / "2-trust-traffic.png", full_page=True)
            page.click('[data-act="go"][data-step="3"]')
            page.screenshot(path=OUT / "3-methods.png", full_page=True)
            page.click('[data-act="run"]')
            page.wait_for_selector("#chart-line svg", timeout=60000)
            page.wait_for_selector("#chart-radar svg")
            page.wait_for_selector("svg.net line[stroke='#3E9B2F'], svg.net line[stroke='#E02020']", timeout=20000)
            page.wait_for_timeout(600)
            page.screenshot(path=OUT / "4-results.png", full_page=True)
            page.screenshot(path=OUT / "4-results-top.png")
            b.close()
    finally:
        srv.terminate()
    for e in errors:
        print(e)
    print("помилок у консолі:", len(errors))
    return len(errors)


if __name__ == "__main__":
    sys.exit(1 if run() else 0)
