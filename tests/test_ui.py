"""Інтерфейсні тести (Playwright + Chromium). Пропускаються, якщо браузер недоступний: pytest -m ui."""
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

import pytest

pw = pytest.importorskip("playwright.sync_api")
ROOT = Path(__file__).resolve().parent.parent
PORT = 8791
URL = f"http://127.0.0.1:{PORT}"
pytestmark = pytest.mark.ui


@pytest.fixture(scope="module")
def server():
    env = {**os.environ, "ROUTING_DATA_DIR": tempfile.mkdtemp(), "PYTHONPATH": str(ROOT)}
    p = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(PORT)], cwd=ROOT, env=env,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(60):
        try:
            urllib.request.urlopen(URL + "/api/health", timeout=1)
            break
        except Exception:
            time.sleep(0.2)
    yield
    p.terminate()


@pytest.fixture
def page(server):
    with pw.sync_playwright() as p:
        try:
            b = p.chromium.launch()
        except Exception:
            pytest.skip("Chromium недоступний (playwright install chromium)")
        pg = b.new_context(accept_downloads=True, viewport={"width": 1360, "height": 900}).new_page()
        pg.errors = []
        pg.on("pageerror", lambda e: pg.errors.append(str(e)))
        pg.on("console", lambda m: pg.errors.append(m.text) if m.type == "error" and "status of 422" not in m.text else None)  # 422 — очікувана відповідь на хибний файл
        pg.goto(URL)
        pg.wait_for_selector("svg.net")
        yield pg
        assert not pg.errors, pg.errors
        b.close()


def to_results(page, central=True):
    page.click('[data-act="go"][data-step="2"]')
    if central:
        page.fill('[data-ui="centPct"]', "15")
        page.click('[data-act="trustCent"]')
    page.click('[data-act="go"][data-step="3"]')
    page.click('[data-act="run"]')
    page.wait_for_selector("#chart-line svg", timeout=60000)


def test_wizard_to_results_and_tooltips(page):
    to_results(page)
    assert page.locator(".big").inner_text().endswith("%")
    assert page.locator("#chart-radar svg").count() == 1
    page.hover('.hero [data-glossary="grade"]')
    assert "F — нижче 60" in page.inner_text("#pop")
    page.click('.hero button.bd.lg')
    assert page.locator("dialog[open] table").count() == 1
    page.click('[data-act="closeDlg"]')


def test_draw_network_and_import_errors(page):
    page.click('[data-act="tab"][data-v="draw"]')
    page.click('[data-act="emptyNet"]')
    page.click('[data-act="editMode"][data-v="node"]')
    box = page.locator("svg.net").bounding_box()
    for fx, fy in ((.2, .3), (.7, .3), (.45, .75), (.8, .8)):
        page.mouse.click(box["x"] + box["width"] * fx, box["y"] + box["height"] * fy)
    assert page.locator("svg.net circle[data-node]").count() == 4
    page.click('[data-act="editMode"][data-v="link"]')
    nodes = page.locator("svg.net circle[data-node]")
    for a, b in ((0, 1), (1, 2), (2, 0), (2, 3)):
        nodes.nth(a).click()
        nodes.nth(b).click()
    assert page.locator(".scroll tr").count() == 5  # заголовок + 4 канали
    page.click('[data-act="tab"][data-v="upload"]')
    page.set_input_files('input[type=file]', {"name": "bad.csv", "mimeType": "text/csv",
                                              "buffer": b"a,b,delay,capacity\nA,B,1,1\nB,C,1,-3\n"})
    page.wait_for_selector(".err")
    assert "Рядок 3" in page.inner_text(".err") and "capacity" in page.inner_text(".err")


def test_template_custom_flows_hotspot_whatif_and_history(page):
    page.click('[data-act="tab"][data-v="templates"]')
    page.click('[data-act="template"][data-id="training_8"]')
    page.wait_for_function("document.querySelectorAll('svg.net circle').length === 8")
    page.click('[data-act="go"][data-step="2"]')
    page.locator("svg.net circle[data-node]").nth(1).click()
    page.select_option('[data-bind="scn.traffic.model"]', "hotspot")
    page.select_option('[data-bind="scn.traffic.model"]', "custom")
    assert page.locator("[data-flow]").count() >= 2
    page.select_option('[data-bind="scn.traffic.model"]', "uniform")
    page.click('[data-act="go"][data-step="3"]')
    page.click('[data-act="run"]')
    page.wait_for_selector("#chart-line svg", timeout=60000)
    # що, якщо
    wi = page.locator("section:has-text('Що, якщо') svg.net circle[data-node]")
    wi.nth(4).click()
    page.click('[data-act="whatifApply"]')
    page.wait_for_selector("text=Змінилось записів таблиць")
    assert "Стабільність" in page.inner_text("table")
    # історія
    page.fill('[data-bind="scn.name"]', "Навчальний прогін")
    page.click('[data-act="saveHistory"]')
    page.click('[data-act="nav"][data-v="history"]')
    page.wait_for_selector('[data-hname]')
    assert page.input_value('[data-hname]') == "Навчальний прогін"
    page.click('[data-act="histOpen"]')
    page.wait_for_selector(".big")
    assert page.locator(".big").count() == 1


def test_exports_and_glossary_search(page, tmp_path):
    to_results(page)
    for which, fmt, ext in (("line", "svg", ".svg"), ("radar", "png", ".png"), ("line", "png", ".png")):
        with page.expect_download() as d:
            page.click(f'[data-act="exportChart"][data-which="{which}"][data-f="{fmt}"]')
        dl = d.value
        assert dl.suggested_filename.endswith(ext)
        p = tmp_path / dl.suggested_filename
        dl.save_as(p)
        head = p.read_bytes()[:8]
        assert (head.startswith(b"\x89PNG") if ext == ".png" else b"<svg" in p.read_bytes()[:400])
    with page.expect_download() as d:
        page.click('[data-act="exportCSV"]')
    assert d.value.suggested_filename.endswith(".csv")
    with page.expect_download() as d:
        page.click('[data-act="exportReport"]')
    assert d.value.suggested_filename.endswith(".html")
    page.click('[data-act="nav"][data-v="glossary"]')
    page.fill("[data-search]", "ECMP")
    assert page.locator(".gl").count() == 1


def _ids(page):
    return set(page.eval_on_selector_all("[data-glossary]", "els => els.map(e => e.dataset.glossary)"))


def test_every_glossary_entry_is_shown_somewhere_and_every_field_has_tip(page):
    import json
    glossary = {e["id"] for e in json.loads((ROOT / "app" / "glossary.uk.json").read_text(encoding="utf-8"))}
    seen = set()

    def collect(check_fields=True):
        seen.update(_ids(page))
        if check_fields:
            bare = page.eval_on_selector_all(".f", "els => els.filter(e => !e.querySelector('[data-glossary]')).map(e => e.innerText.slice(0, 40))")
            assert not bare, f"поля без підказки ⓘ: {bare}"

    for tab in ("generate", "upload", "draw", "templates"):
        page.click(f'[data-act="tab"][data-v="{tab}"]')
        collect()
    page.click('[data-act="tab"][data-v="templates"]')
    page.click('[data-act="template"][data-id="training_8"]')
    page.wait_for_function("document.querySelectorAll('svg.net circle').length === 8")
    page.click('[data-act="go"][data-step="2"]')
    page.select_option('[data-ui="tool"]', "zone")
    collect()
    for model in ("hotspot", "custom"):
        page.select_option('[data-bind="scn.traffic.model"]', model)
        collect()
    page.select_option('[data-bind="scn.traffic.model"]', "uniform")
    page.check('[data-ui="randomEach"]')
    page.click('[data-act="trustRandom"]')
    page.click('[data-act="go"][data-step="3"]')
    page.fill('[data-bind="scn.repeats"]', "4")
    collect()
    page.click('[data-act="run"]')
    page.wait_for_selector("#chart-line svg", timeout=60000)
    page.wait_for_selector("svg.net line[stroke='#3E9B2F'], svg.net line[stroke='#E02020']")
    collect()
    page.locator("section:has-text('Що, якщо') svg.net circle[data-node]").nth(2).click()
    page.click('[data-act="whatifApply"]')
    page.wait_for_selector("text=Змінилось записів таблиць")
    page.wait_for_selector("#chart-line svg")
    page.click('.hero button.bd.lg')
    collect(check_fields=False)
    missing = glossary - seen
    assert not missing, f"записи глосарія, яких немає в інтерфейсі: {sorted(missing)}"
    assert seen <= glossary


def test_tooltip_has_glossary_link_and_esc_closes(page):
    page.hover('[data-glossary="seed"]')
    assert "Усі пояснення" in page.inner_text("#pop")
    page.keyboard.press("Escape")
    assert not page.is_visible("#pop")
    page.focus('[data-glossary="nodes_count"]')
    page.click('#pop .link')
    page.wait_for_selector("#g-nodes_count")


def test_no_horizontal_overflow_at_1024(page):
    page.set_viewport_size({"width": 1024, "height": 800})
    to_results(page)
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
    page.click('[data-act="go"][data-step="1"]')
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")


def test_random_zone_repeats_and_text_paths(page):
    page.click('[data-act="tab"][data-v="templates"]')
    page.click('[data-act="template"][data-id="paper_fig2"]')
    page.wait_for_function("document.querySelectorAll('svg.net circle').length === 9")
    page.click('[data-act="go"][data-step="2"]')
    page.fill('[data-ui="zone"]', "1")
    page.check('[data-ui="randomEach"]')
    page.click('[data-act="trustRandZone"]')
    page.click('[data-act="go"][data-step="3"]')
    page.fill('[data-bind="scn.repeats"]', "5")
    page.click('[data-act="run"]')
    page.wait_for_selector("#chart-line svg", timeout=60000)
    page.wait_for_selector("details:has-text('Шляхи від кореня текстом') table")
    assert page.locator("details:has-text('Шляхи від кореня текстом') tr").count() == 9  # заголовок + 8 призначень
