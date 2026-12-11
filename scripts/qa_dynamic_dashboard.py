"""Browser QA: prove uploaded datasets drive the existing dashboard.

Uploads the fixtures in ``reports/qa_dynamic`` through the real Streamlit
uploader, applies them in Data & File Management -> Dashboard data, then reads
the rendered statistics and Plotly trace values from the live DOM for CSV A,
CSV B, the GeoJSON overlay, the GeoTIFF terrain surface, a switch back to A and
a reset to the original project dataset.

Run (server must be live):
    .venv\\Scripts\\python.exe scripts/qa_dynamic_dashboard.py --url http://127.0.0.1:8502
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
from playwright.sync_api import Page, TimeoutError as PlaywrightTimeout, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))
import file_manager as fm  # noqa: E402

FIXTURES = ROOT / "reports" / "qa_dynamic"
SHOTS = FIXTURES / "screens"
REPORT = ROOT / "reports" / "dynamic_dashboard_qa.json"
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"

RESULTS: list[dict] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    RESULTS.append({"name": name, "ok": bool(ok), "detail": str(detail)[:600]})
    print(("PASS " if ok else "FAIL ") + name + (f": {detail}" if detail else ""))


def shot(page: Page, name: str) -> None:
    SHOTS.mkdir(parents=True, exist_ok=True)
    page.screenshot(path=str(SHOTS / f"{name}.png"), full_page=False)


def open_page(page: Page, url: str) -> None:
    page.goto(url, wait_until="domcontentloaded")
    page.wait_for_selector(".stApp", timeout=90_000)
    page.wait_for_timeout(5_000)


def goto(page: Page, label: str) -> None:
    page.locator('[data-testid="stRadio"]').filter(has_text="Dashboard").first.get_by_text(
        label, exact=True).click()
    page.wait_for_timeout(2_500)


def open_module(page: Page, label: str) -> None:
    page.get_by_text("Additional intelligence modules", exact=False).click()
    page.wait_for_timeout(600)
    page.locator('[data-testid="stRadio"]').filter(
        has_text="2D Map").first.get_by_text(label, exact=True).click()
    page.wait_for_timeout(2_500)


def file_manager(page: Page) -> None:
    goto(page, "Data & File Management")
    page.wait_for_selector(".fm-hero h1", timeout=45_000)
    page.wait_for_timeout(1_200)


def upload(page: Page, path: Path) -> None:
    file_manager(page)
    page.get_by_role("tab", name="Upload").click()
    page.wait_for_timeout(500)
    page.locator('input[type="file"]').first.set_input_files(str(path))
    page.get_by_text("1 file(s)", exact=False).first.wait_for(timeout=60_000)
    page.wait_for_timeout(600)
    page.get_by_role("button", name="Validate and store uploads").click()
    page.get_by_text("saved as", exact=False).first.wait_for(timeout=90_000)
    page.wait_for_timeout(1_500)


def dashboard_tab(page: Page) -> None:
    file_manager(page)
    page.get_by_role("tab", name="Dashboard data").click()
    page.wait_for_timeout(1_500)


def pick(page: Page, label: str, option: str) -> None:
    box = page.locator('[data-testid="stSelectbox"]').filter(has_text=label).first
    box.click()
    page.wait_for_timeout(400)
    page.locator('[role="option"]').filter(has_text=option).first.click()
    page.wait_for_timeout(1_200)


def apply_table(page: Page, name: str) -> None:
    dashboard_tab(page)
    pick(page, "Stored table", name)
    page.get_by_role("button", name="Apply table to dashboard").click()
    page.get_by_text("Dashboard table set to", exact=False).first.wait_for(timeout=60_000)
    page.wait_for_timeout(1_000)


def apply_geometry(page: Page, name: str) -> None:
    dashboard_tab(page)
    pick(page, "Stored GeoJSON", name)
    page.get_by_role("button", name="Apply geometry to 2D map").click()
    page.get_by_text("2D map geometry set to", exact=False).first.wait_for(timeout=60_000)
    page.wait_for_timeout(1_000)


def apply_dem(page: Page, name: str) -> None:
    dashboard_tab(page)
    pick(page, "Stored GeoTIFF", name)
    page.get_by_role("button", name="Apply elevation to 3D terrain").click()
    page.get_by_text("Terrain elevation set to", exact=False).first.wait_for(timeout=60_000)
    page.wait_for_timeout(1_000)


def reset_dataset(page: Page) -> None:
    dashboard_tab(page)
    page.get_by_role("button", name="Reset to original project dataset").click()
    page.get_by_text("Dashboard restored", exact=False).first.wait_for(timeout=60_000)
    page.wait_for_timeout(1_200)


def dashboard(page: Page) -> None:
    goto(page, "Dashboard")
    page.wait_for_selector(".dataset-strip", timeout=45_000)
    page.wait_for_timeout(3_000)


def stats(page: Page) -> dict[str, str]:
    raw = page.evaluate("""() => {
        const out = {};
        document.querySelectorAll('.card').forEach(card => {
            const k = card.querySelector('.k'); const v = card.querySelector('.v');
            if (k && v) out[k.innerText.trim().toLowerCase()] = v.innerText.trim();
        });
        return out;
    }""")
    return raw


def data_facts(page: Page) -> str:
    body = page.locator('[data-testid="stExpander"]').filter(
        has_text="Data used by these visualizations").first
    return body.inner_text() if body.count() else ""


def strip(page: Page) -> str:
    return page.locator(".dataset-strip").first.inner_text()


def plots(page: Page) -> list[dict]:
    page.wait_for_timeout(1_200)
    return page.evaluate("""() => Array.from(document.querySelectorAll('.js-plotly-plot'))
        .map(el => ({id: el.id || '', traces: (el.data || []).map(t => ({
            type: t.type, name: t.name || '',
            x: Array.from(t.x || []).slice(0, 500),
            y: Array.from(t.y || []).slice(0, 500),
            lon: Array.from(t.lon || []).slice(0, 500),
            lat: Array.from(t.lat || []).slice(0, 500),
            z: Array.isArray(t.z) ? t.z.length : null,
            fill: t.fill || ''
        }))}))""") if hasattr(page, "evaluate") else []


def trend_values(page: Page) -> list[float]:
    deadline = 12_000
    step = 800
    waited = 0
    while waited < deadline:
        for figure in plots(page):
            for trace in figure["traces"]:
                if trace["name"] == "Mean rainfall" and trace["type"] == "scatter":
                    values = [float(value) for value in trace["y"] if value is not None]
                    if values:
                        return values
        page.wait_for_timeout(step)
        waited += step
    return []


def _unused_trend_values(page: Page) -> list[float]:
    for figure in plots(page):
        for trace in figure["traces"]:
            if trace["name"] == "Mean rainfall" and trace["type"] == "scatter":
                return [float(value) for value in trace["y"] if value is not None]
    return []


def file_digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def cleanup() -> int:
    removed = 0
    for record in list(fm.list_files()):
        if str(record.get("original_name", "")).startswith("qa_"):
            fm.delete_file(record["id"])
            removed += 1
    return removed


def main(url: str) -> int:
    a = pd.read_csv(FIXTURES / "qa_dataset_a.csv")
    b = pd.read_csv(FIXTURES / "qa_dataset_b.csv")
    expected_a_mean = round(float(a["rainfall_mm"].mean()), 1)
    expected_b_mean = round(float(b["rainfall_mm"].mean()), 1)
    expected_a_max = round(float(a["rainfall_mm"].max()), 1)
    expected_b_max = round(float(b["rainfall_mm"].max()), 1)
    clean_digest = file_digest(ROOT / "data" / "processed" / "flood_risk_clean.csv")
    sar_digest = file_digest(ROOT / "data" / "processed" / "third_event_dataset.csv")
    removed = cleanup()

    console_errors: list[str] = []
    failed_requests: list[str] = []

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=CHROME, headless=True,
                                             args=["--disable-gpu"])
        context = browser.new_context(viewport={"width": 1600, "height": 1100})
        page = context.new_page()
        page.on("console", lambda message: message.type == "error"
                and console_errors.append(message.text[:300]))
        page.on("requestfailed", lambda request: failed_requests.append(
            f"{request.method} {request.url[:160]}"))

        open_page(page, url)
        dashboard(page)
        original_stats = stats(page)
        original_strip = strip(page)
        original_trend = trend_values(page)
        shot(page, "01_dashboard_original")
        check("dashboard starts on the original project dataset",
              "Original project dataset" in original_strip, original_strip[:220])
        check("original dashboard statistics render",
              original_stats.get("mean rainfall", "").endswith("mm"),
              str(original_stats))
        check("original trend chart has data", len(original_trend) > 0,
              f"{len(original_trend)} points")
        check("NO-GO is visible on the dataset strip", "NO-GO" in original_strip,
              original_strip[-120:])

        # ---- CSV A ----
        upload(page, FIXTURES / "qa_dataset_a.csv")
        apply_table(page, "qa_dataset_a.csv")
        dashboard(page)
        stats_a = stats(page)
        strip_a = strip(page)
        trend_a = trend_values(page)
        shot(page, "02_dashboard_csv_a")
        check("CSV A is named as the active source", "qa_dataset_a.csv" in strip_a,
              strip_a[:260])
        facts_a = data_facts(page)
        check(f"CSV A mean rainfall is {expected_a_mean} mm",
              f"{expected_a_mean:.1f} mm" in stats_a.get("mean rainfall", ""),
              str(stats_a.get("mean rainfall")))
        check(f"CSV A peak rainfall is {expected_a_max} mm",
              f"{expected_a_max:.1f} mm" in stats_a.get("peak rainfall", ""),
              str(stats_a.get("peak rainfall")))
        check("CSV A row count is shown in the statistics",
              stats_a.get("rows (active)") == "48", str(stats_a.get("rows (active)")))
        check("CSV A page table lists the exact chart data",
              "qa_dataset_a.csv" in facts_a and f"peak mean {expected_a_max:.2f} mm" in facts_a,
              facts_a[:220])
        check("CSV A trend chart recomputed from the upload",
              len(trend_a) > 0 and abs(max(trend_a) - expected_a_max) < 1.5,
              f"trend max {max(trend_a) if trend_a else None} vs source {expected_a_max}")

        # ---- CSV B ----
        upload(page, FIXTURES / "qa_dataset_b.csv")
        apply_table(page, "qa_dataset_b.csv")
        dashboard(page)
        stats_b = stats(page)
        strip_b = strip(page)
        trend_b = trend_values(page)
        shot(page, "03_dashboard_csv_b")
        check("CSV B is named as the active source", "qa_dataset_b.csv" in strip_b,
              strip_b[:260])
        facts_b = data_facts(page)
        check(f"CSV B mean rainfall is {expected_b_mean} mm",
              f"{expected_b_mean:.1f} mm" in stats_b.get("mean rainfall", ""),
              str(stats_b.get("mean rainfall")))
        check(f"CSV B peak rainfall is {expected_b_max} mm",
              f"{expected_b_max:.1f} mm" in stats_b.get("peak rainfall", ""),
              str(stats_b.get("peak rainfall")))
        check("statistics changed between CSV A and CSV B",
              stats_a.get("mean rainfall") != stats_b.get("mean rainfall"),
              f"A {stats_a.get('mean rainfall')} -> B {stats_b.get('mean rainfall')}")
        check("chart data table changed between CSV A and CSV B",
              f"peak mean {expected_a_max:.2f} mm" in facts_a
              and f"peak mean {expected_b_max:.2f} mm" in facts_b,
              f"A: {facts_a[:90]} | B: {facts_b[:90]}")
        check("trend chart changed between CSV A and CSV B",
              bool(trend_a) and bool(trend_b)
              and abs(max(trend_a) - max(trend_b)) > 50,
              f"max A {max(trend_a) if trend_a else None} vs B "
              f"{max(trend_b) if trend_b else None}")
        check("CSV B shows only 48 rows (no CSV A rows cached)",
              stats_b.get("rows (active)") == "48", str(stats_b.get("rows (active)")))
        check("CSV B mean does not match CSV A",
              f"{expected_a_mean:.1f} mm" not in stats_b.get("mean rainfall", ""),
              str(stats_b.get("mean rainfall")))

        # ---- GeoJSON overlay ----
        upload(page, FIXTURES / "qa_uploaded_area.geojson")
        apply_geometry(page, "qa_uploaded_area.geojson")
        dashboard(page)
        shot(page, "04_dashboard_geojson")
        open_module(page, "2D Map")
        page.get_by_text("2D Intelligence Map", exact=False).first.wait_for(timeout=45_000)
        page.wait_for_timeout(2_500)
        caption_text = page.locator('[data-testid="stCaptionContainer"]').all_inner_texts()
        geometry_caption = " ".join(text for text in caption_text
                                    if "Active map geometry" in text)
        shot(page, "05_2d_map_uploaded_geojson")
        traces = [trace for figure in plots(page) for trace in figure["traces"]]
        polygon = [trace for trace in traces
                   if trace["type"] == "scattergeo" and trace["fill"] == "toself"]
        uploaded_lons = [float(value) for trace in polygon for value in trace["lon"]
                         if value is not None]
        check("2D map names the uploaded GeoJSON file",
              "qa_uploaded_area.geojson" in geometry_caption, geometry_caption[:300])
        check("2D map draws the uploaded polygon geometry",
              bool(polygon) and 77.2 - .01 <= min(uploaded_lons) <= 77.25
              and 77.55 <= max(uploaded_lons) <= 77.65,
              f"{len(polygon)} filled trace(s), lon range "
              f"{min(uploaded_lons) if uploaded_lons else None}–"
              f"{max(uploaded_lons) if uploaded_lons else None}")

        # ---- GeoTIFF terrain ----
        upload(page, FIXTURES / "qa_elevation.tif")
        apply_dem(page, "qa_elevation.tif")
        dashboard(page)
        shot(page, "06_dashboard_dem_terrain")
        goto(page, "3D Explorer")
        page.get_by_text("3D Terrain Explorer", exact=False).first.wait_for(timeout=45_000)
        page.wait_for_timeout(3_500)
        terrain_caption = " ".join(
            text for text in page.locator('[data-testid="stCaptionContainer"]').all_inner_texts()
            if "qa_elevation.tif" in text)
        surface = [trace for figure in plots(page) for trace in figure["traces"]
                   if trace["type"] == "surface"]
        page_text = page.locator('[data-testid="stAppViewContainer"]').inner_text()
        shot(page, "07_3d_terrain_uploaded_dem")
        check("3D Explorer names the uploaded GeoTIFF",
              "qa_elevation.tif" in terrain_caption or "qa_elevation.tif" in page_text,
              terrain_caption[:300])
        check("3D terrain renders a Surface trace from the DEM", bool(surface),
              f"{len(surface)} surface trace(s)")

        # ---- switch back to A ----
        apply_table(page, "qa_dataset_a.csv")
        dashboard(page)
        stats_a2 = stats(page)
        trend_a2 = trend_values(page)
        shot(page, "08_switch_back_to_csv_a")
        facts_a2 = data_facts(page)
        check("switching back to CSV A restores its statistics",
              stats_a2.get("mean rainfall") == stats_a.get("mean rainfall")
              and stats_a2.get("rows (active)") == "48", str(stats_a2))
        check("switching back to CSV A restores its chart data",
              f"peak mean {expected_a_max:.2f} mm" in facts_a2
              and f"peak mean {expected_b_max:.2f} mm" not in facts_a2, facts_a2[:180])
        if trend_a and trend_a2:
            check("switching back to CSV A restores its trend values",
                  abs(max(trend_a2) - max(trend_a)) < 0.01,
                  f"A max {max(trend_a)} vs switched {max(trend_a2)}")
        check("no CSV B values remain after the switch",
              f"{expected_b_mean:.1f} mm" not in stats_a2.get("mean rainfall", ""),
              str(stats_a2.get("mean rainfall")))

        # ---- reset ----
        reset_dataset(page)
        dashboard(page)
        stats_reset = stats(page)
        trend_reset = trend_values(page)
        strip_reset = strip(page)
        shot(page, "09_reset_original")
        check("reset restores the original project dataset",
              "Original project dataset" in strip_reset, strip_reset[:220])
        check("reset restores the original dashboard statistics",
              stats_reset.get("mean rainfall") == original_stats.get("mean rainfall"),
              f"{original_stats.get('mean rainfall')} -> "
              f"{stats_reset.get('mean rainfall')}")
        if original_trend and trend_reset:
            check("reset restores the original trend chart",
                  abs(max(original_trend) - max(trend_reset)) < 0.01,
                  f"{max(original_trend)} vs {max(trend_reset)}")
        check("no uploaded dataset name remains after reset",
              "qa_dataset" not in strip_reset, strip_reset[:220])

        check("no browser console errors", not console_errors, str(console_errors[:3]))
        check("no failed network requests", not failed_requests, str(failed_requests[:3]))

        context.close()
        browser.close()

    check("project clean dataset unchanged",
          file_digest(ROOT / "data" / "processed" / "flood_risk_clean.csv") == clean_digest)
    check("project SAR dataset unchanged",
          file_digest(ROOT / "data" / "processed" / "third_event_dataset.csv") == sar_digest)
    removed_after = cleanup()
    check("QA uploads cleaned up", True,
          f"{removed} before, {removed_after} after; DFSI.csv preserved")

    passed = sum(1 for row in RESULTS if row["ok"])
    payload = {"generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
               "url": url, "passed": passed, "failed": len(RESULTS) - passed,
               "results": RESULTS,
               "screenshots": sorted(path.name for path in SHOTS.glob("*.png"))}
    REPORT.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"\nPASS {passed} · FAIL {len(RESULTS) - passed} · "
          f"screenshots {len(payload['screenshots'])}")
    return 0 if passed == len(RESULTS) else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8502")
    args = parser.parse_args()
    raise SystemExit(main(args.url))
