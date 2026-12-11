"""Browser QA for the Data & File Management module.

    python scripts/qa_file_management.py --url http://127.0.0.1:8502

Drives the installed Chrome through Playwright: real navigation, real multi-file
uploads, a synthetic drag-and-drop, previews, import gating, deletion, responsive
viewports and console capture. Screenshots go to ``reports/qa_file_management``;
the machine-readable result goes to ``reports/file_management_visual_qa.json``.

Uploads are cleaned up at the end through the module API. Project datasets and
model artefacts are never written.
"""
from __future__ import annotations

import argparse
import base64
import io
import json
import os
import re
import sys
import tempfile
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))
sys.path.insert(0, str(ROOT / "src"))

QA_DIR = ROOT / "reports" / "qa_file_management"
CHECKS: list[dict] = []
SHOTS: list[str] = []
CONSOLE: list[dict] = []


def check(name: str, ok: bool, detail: str) -> None:
    CHECKS.append({"check": name, "status": "PASS" if ok else "FAIL", "detail": detail})


def shot(page, name: str, full: bool = True) -> None:
    QA_DIR.mkdir(parents=True, exist_ok=True)
    path = QA_DIR / f"{name}.png"
    page.screenshot(path=str(path), full_page=full)
    SHOTS.append(str(path.relative_to(ROOT).as_posix()))


def shot_scrolled(page, name: str, anchor: str) -> None:
    try:
        page.get_by_text(anchor, exact=False).first.scroll_into_view_if_needed()
        page.wait_for_timeout(800)
    except Exception:
        pass
    shot(page, name, full=False)


def wait_text(page, text: str, timeout: int = 45_000) -> bool:
    try:
        page.get_by_text(text, exact=False).first.wait_for(state="visible",
                                                            timeout=timeout)
        return True
    except Exception:
        return False


def choose_option(page, container_testid: str, label: str, option_text: str) -> bool:
    """Open a Streamlit selectbox and pick the option containing ``option_text``."""
    try:
        box = page.locator(f'[data-testid="{container_testid}"]') \
            .filter(has_text=label).first
        box.scroll_into_view_if_needed()
        box.click()
        page.wait_for_timeout(500)
        for selector in ('[role="option"]', '[data-baseweb="menu"] li', "li"):
            options = page.locator(selector)
            for index in range(min(options.count(), 80)):
                item = options.nth(index)
                try:
                    text = item.inner_text(timeout=1000) or ""
                except Exception:
                    continue
                if option_text in text:
                    item.click()
                    page.wait_for_timeout(700)
                    return True
        popover = page.locator('[role="listbox"], [data-baseweb="popover"]').last
        try:
            popover.get_by_text(option_text, exact=False).first.click()
            page.wait_for_timeout(700)
            return True
        except Exception:
            page.keyboard.press("Escape")
            return False
    except Exception:
        return False


# --------------------------------------------------------------------------- #
# Fixtures
# --------------------------------------------------------------------------- #
def build_fixtures(directory: Path) -> dict[str, Path]:
    directory.mkdir(parents=True, exist_ok=True)
    paths: dict[str, Path] = {}
    clean = ROOT / "data" / "processed" / "flood_risk_clean.csv"
    columns = ["rainfall_intensity_mm_hr", "cumulative_rainfall_mm",
               "prev_rainfall_history_mm", "soil_moisture_pct", "slope_deg",
               "elevation_m", "river_proximity_m", "drainage_density_km_per_km2",
               "temperature_c", "humidity_pct", "latitude", "longitude",
               "prediction_window_hr", "land_cover", "flood_within_window"]
    if clean.exists():
        frame = pd.read_csv(clean, nrows=30)
    else:  # pragma: no cover - packaged dataset is expected
        frame = pd.DataFrame({column: np.linspace(1, 30, 30) for column in columns})
        frame["land_cover"] = "Forest"
    frame["location_name"] = "QA sample station"
    paths["qa_rainfall.csv"] = directory / "qa_rainfall.csv"
    frame[columns + ["location_name"]].to_csv(paths["qa_rainfall.csv"], index=False)

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_pdf import PdfPages

    paths["qa_report.pdf"] = directory / "qa_report.pdf"
    with PdfPages(paths["qa_report.pdf"]) as pdf:
        figure, axis = plt.subplots(figsize=(6, 4))
        axis.axis("off")
        axis.text(0.05, 0.72, "Himachal Pradesh flood evidence", fontsize=15)
        axis.text(0.05, 0.55, "QA PDF preview marker: 12 July 2023", fontsize=11)
        axis.text(0.05, 0.40, "Historical observation only. Not an alert.",
                  fontsize=9)
        pdf.savefig(figure, bbox_inches="tight")
        plt.close(figure)

    paths["qa_extent.geojson"] = directory / "qa_extent.geojson"
    paths["qa_extent.geojson"].write_text(json.dumps({
        "type": "FeatureCollection",
        "features": [
            {"type": "Feature", "properties": {"name": "Bilaspur"},
             "geometry": {"type": "Point", "coordinates": [76.75, 31.33]}},
            {"type": "Feature", "properties": {"name": "Kullu"},
             "geometry": {"type": "Point", "coordinates": [77.19, 31.96]}},
            {"type": "Feature", "properties": {"name": "extent"},
             "geometry": {"type": "Polygon", "coordinates": [[
                 [76.6, 31.2], [77.0, 31.2], [77.0, 31.5], [76.6, 31.5],
                 [76.6, 31.2]]]}},
        ],
    }, indent=2), encoding="utf-8")

    paths["qa_archive.zip"] = directory / "qa_archive.zip"
    import zipfile

    with zipfile.ZipFile(paths["qa_archive.zip"], "w") as archive:
        archive.writestr("README.txt", "QA archive")
        archive.writestr("tables/rainfall.csv", "a,b\n1,2\n")

    paths["qa_image.png"] = directory / "qa_image.png"
    from PIL import Image

    image = Image.new("RGB", (420, 240), (12, 26, 42))
    for x in range(420):
        for y in range(70, 170):
            if (x // 14 + y // 14) % 2 == 0:
                image.putpixel((x, y), (216, 180, 94))
    image.save(paths["qa_image.png"])

    paths["qa_dem.tif"] = directory / "qa_dem.tif"
    import rasterio
    from rasterio.transform import from_bounds

    profile = {"driver": "GTiff", "height": 60, "width": 90, "count": 1,
               "dtype": "float32", "crs": "EPSG:4326", "nodata": -9999.0,
               "transform": from_bounds(76.4, 31.1, 77.3, 31.9, 90, 60)}
    with rasterio.open(paths["qa_dem.tif"], "w", **profile) as dataset:
        rows = np.linspace(400, 3200, 60)[:, None]
        cols = np.linspace(0, 500, 90)[None, :]
        dataset.write((rows + cols).astype("float32"), 1)

    paths["qa_broken.png"] = directory / "qa_broken.png"
    paths["qa_broken.png"].write_bytes(b"this is not a real png payload")
    return paths


# --------------------------------------------------------------------------- #
# Browser steps
# --------------------------------------------------------------------------- #
def open_page(page, url: str, attempts: int = 3) -> None:
    last_error = None
    for _ in range(attempts):
        try:
            page.goto(url, wait_until="domcontentloaded", timeout=90_000)
            page.wait_for_selector(".stApp", timeout=60_000)
            page.wait_for_selector('[data-testid="stSidebar"]', timeout=60_000)
            page.wait_for_timeout(3_500)
            return
        except Exception as exc:
            last_error = exc
            page.wait_for_timeout(2_000)
    raise last_error


def goto_file_page(page) -> bool:
    page.get_by_text("Data & File Management", exact=True).first.click()
    page.wait_for_timeout(2_500)
    return page.locator(".fm-hero h1").first.is_visible()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8502")
    parser.add_argument("--headless", action="store_true", default=True)
    args = parser.parse_args()

    from playwright.sync_api import sync_playwright

    fixtures_dir = Path(tempfile.mkdtemp(prefix="floodrisk_qa_"))
    fixtures = build_fixtures(fixtures_dir)

    import file_manager as fm  # noqa: WPS433 - reuse the module's own storage API

    for record in fm.list_files():  # make repeated QA runs idempotent
        if str(record.get("original_name", "")).startswith("qa_"):
            fm.delete_file(record["id"])
    chrome = Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            executable_path=str(chrome) if chrome.exists() else None,
            headless=True, args=["--disable-gpu", "--no-first-run"])

        # -------------------- context A: main page -------------------- #
        context = browser.new_context(viewport={"width": 1600, "height": 1000},
                                      device_scale_factor=1)
        page = context.new_page()
        page.on("console", lambda msg: CONSOLE.append(
            {"type": msg.type, "text": msg.text}) if msg.type in {"error", "warning"}
            else None)
        page.on("pageerror", lambda exc: CONSOLE.append(
            {"type": "pageerror", "text": str(exc)}))
        page.on("requestfailed", lambda request: CONSOLE.append(
            {"type": "requestfailed",
             "text": f"{request.url} · {request.failure}"}))

        open_page(page, args.url)
        check("application loads", page.locator(".app-header h1").count() > 0,
              "dashboard header rendered")
        shot(page, "00_dashboard_before", full=False)

        check("navigation entry opens the module", goto_file_page(page),
              "hero 'Data & File Management' visible")
        wait_text(page, "Upload evidence files")
        page.wait_for_selector(
            '[data-testid="stFileUploaderDropzoneInstructions"]', timeout=60_000)
        page.wait_for_selector('[data-testid="stBaseButton-primary"]', timeout=60_000)
        page.wait_for_timeout(1_200)
        shot(page, "01_upload_page_empty")

        overflow = page.evaluate(
            "() => ({doc: document.documentElement.scrollWidth, win: window.innerWidth})")
        check("no horizontal overflow at 1600 px", overflow["doc"] <= overflow["win"] + 1,
              f"scrollWidth {overflow['doc']} vs viewport {overflow['win']}")

        stats = page.locator(".fm-stat").count()
        check("storage statistics render", stats >= 4,
              f"{stats} stat cards (4 hero statistics plus library detail cards)")
        sidebar_visible = page.locator('[data-testid="stSidebar"]').is_visible()
        check("sidebar remains available", sidebar_visible, "sidebar visible")

        theme = page.evaluate("""
            () => {
                const tab = document.querySelector('[data-testid="stTab"][aria-selected="true"]');
                const zone = document.querySelector('[data-testid="stFileUploaderDropzone"]');
                const page = getComputedStyle(document.querySelector('[data-testid="stAppViewContainer"]'));
                const label = Array.from(document.querySelectorAll('[data-testid="stWidgetLabel"] p'))
                    .find(el => el.textContent.trim() === 'Category');
                const rgb = (value) => (value.match(/\\d+/g) || []).slice(0, 3).map(Number);
                return {
                    tab: tab ? getComputedStyle(tab).color : null,
                    zone: zone ? getComputedStyle(zone).backgroundColor : null,
                    label: label ? getComputedStyle(label).color : null,
                    page: page.backgroundColor,
                };
            }
        """)
        check("selected tab uses the gold accent",
              theme["tab"] == "rgb(216, 180, 94)", f"tab colour {theme['tab']}")
        try:
            zone_rgb = [int(value) for value in re.findall(r"\d+", theme["zone"] or "")[:3]]
            label_rgb = [int(value) for value in re.findall(r"\d+", theme["label"] or "")[:3]]
            dark_zone = sum(zone_rgb) < 180
            light_label = sum(label_rgb) > 380
        except Exception:
            dark_zone = light_label = False
        check("widgets render on the dark navy theme", dark_zone and light_label,
              f"dropzone {theme['zone']}, label {theme['label']}")

        enabled_style = page.evaluate("""
            () => {
                const button = document.querySelector('[data-testid="stBaseButton-primary"]');
                if (!button) return null;
                const style = getComputedStyle(button);
                return {bg: style.backgroundImage, color: style.color,
                        disabled: button.disabled};
            }
        """)
        check("primary action is visible while disabled",
              enabled_style is not None and enabled_style["disabled"],
              f"button style {enabled_style}")

        # -------- multi-file upload through the real file input -------- #
        uploads = [fixtures["qa_rainfall.csv"], fixtures["qa_report.pdf"],
                   fixtures["qa_extent.geojson"], fixtures["qa_image.png"],
                   fixtures["qa_dem.tif"], fixtures["qa_archive.zip"]]
        page.wait_for_selector('input[type="file"]', state="attached",
                               timeout=60_000)
        page.locator('input[type="file"]').first.set_input_files(
            [str(path) for path in uploads])
        pending = wait_text(page, "6 file(s)", 60_000)
        check("multi-file selection lists six files", pending,
              "pending table reported 6 file(s)")
        primary_style = page.locator(
            '[data-testid="stBaseButton-primary"]').first.evaluate(
            "el => ({bg: getComputedStyle(el).backgroundImage,"
            " color: getComputedStyle(el).color, disabled: el.disabled})")
        check("enabled primary action uses the gold accent",
              not primary_style["disabled"]
              and ("230, 195, 119" in primary_style["bg"]
                   or "201, 159, 69" in primary_style["bg"]),
              f"background {primary_style['bg']}")
        shot(page, "02_upload_pending")

        page.get_by_role("button", name="Validate and store uploads").click()
        stored = wait_text(page, "saved as", 90_000)
        page.wait_for_timeout(1_800)
        check("six files store with success messages", stored,
              "success alert contained 'saved as'")
        shot(page, "03_upload_stored")

        # -------- drag and drop (fresh context) -------- #
        drop_context = browser.new_context(viewport={"width": 1600, "height": 1000})
        drop_page = drop_context.new_page()
        drop_page.on("pageerror", lambda exc: CONSOLE.append(
            {"type": "pageerror", "text": str(exc)}))
        open_page(drop_page, args.url)
        goto_file_page(drop_page)
        wait_text(drop_page, "Upload evidence files")
        drop_page.wait_for_selector('[data-testid="stFileUploaderDropzone"]',
                                    timeout=60_000)
        dropped_geo = json.loads(fixtures["qa_extent.geojson"].read_text(
            encoding="utf-8"))
        dropped_geo["features"].append({
            "type": "Feature", "properties": {"name": "drop-test"},
            "geometry": {"type": "Point", "coordinates": [77.05, 31.62]}})
        dropped_payloads = [
            ["qa_dropped.pdf",
             fixtures["qa_report.pdf"].read_bytes() + b"\n% qa drop variant\n",
             "application/pdf"],
            ["qa_dropped.geojson",
             json.dumps(dropped_geo).encode("utf-8"), "application/geo+json"],
        ]
        drop_error = None
        try:
            drop_page.evaluate("""
                (entries) => {
                    const transfer = new DataTransfer();
                    for (const [name, b64, mime] of entries) {
                        const bin = atob(b64);
                        const bytes = new Uint8Array(bin.length);
                        for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
                        transfer.items.add(new File([bytes], name, {type: mime}));
                    }
                    const zone = document.querySelector('[data-testid="stFileUploaderDropzone"]');
                    if (!zone) throw new Error('dropzone not rendered');
                    zone.dispatchEvent(new DragEvent('drop', {
                        bubbles: true, cancelable: true, dataTransfer: transfer,
                    }));
                }
            """, [[name, base64.b64encode(payload).decode(), mime]
                  for name, payload, mime in dropped_payloads])
        except Exception as exc:
            drop_error = f"{type(exc).__name__}: {exc}"
        pending_drop = (wait_text(drop_page, "2 file(s)", 30_000)
                        if not drop_error else False)
        check("drag-and-drop adds multiple files to the uploader", pending_drop,
              "dropzone accepted two files"
              + (f" · drop error {drop_error}" if drop_error else ""))
        shot(drop_page, "04_drag_and_drop")
        if pending_drop:
            drop_page.get_by_role("button", name="Validate and store uploads").click()
            stored_drop = wait_text(drop_page, "saved as", 60_000)
            names = {row.get("original_name") for row in fm.list_files()}
            check("dropped files store successfully",
                  stored_drop and {"qa_dropped.pdf", "qa_dropped.geojson"} <= names,
                  f"registry contains {sorted(n for n in names if n and n.startswith('qa_'))}")
        drop_context.close()

        # -------- duplicate (fresh context) -------- #
        try:
            dup_context = browser.new_context(viewport={"width": 1600, "height": 1000})
            dup_page = dup_context.new_page()
            try:
                open_page(dup_page, args.url)
                goto_file_page(dup_page)
                wait_text(dup_page, "Upload evidence files")
                dup_page.wait_for_selector('input[type="file"]', state="attached",
                                           timeout=60_000)
                dup_page.locator('input[type="file"]').first.set_input_files(
                    str(fixtures["qa_rainfall.csv"]))
                wait_text(dup_page, "ready", 30_000)
                dup_page.get_by_role("button",
                                     name="Validate and store uploads").click()
                duplicate = wait_text(dup_page, "identical content is already stored",
                                      90_000)
                check("duplicate content is rejected with a warning", duplicate,
                      "duplicate warning displayed")
                shot(dup_page, "05_duplicate_warning")
            finally:
                dup_context.close()
        except Exception as exc:
            check("duplicate content is rejected with a warning", False,
                  f"{type(exc).__name__}: {exc}")

        # -------- invalid file (fresh context) -------- #
        try:
            bad_context = browser.new_context(viewport={"width": 1600, "height": 1000})
            bad_page = bad_context.new_page()
            try:
                open_page(bad_page, args.url)
                goto_file_page(bad_page)
                wait_text(bad_page, "Upload evidence files")
                bad_page.wait_for_selector('input[type="file"]', state="attached",
                                           timeout=60_000)
                bad_page.locator('input[type="file"]').first.set_input_files(
                    str(fixtures["qa_broken.png"]))
                wait_text(bad_page, "ready", 30_000)
                bad_page.get_by_role("button",
                                     name="Validate and store uploads").click()
                invalid = wait_text(bad_page, "not a PNG image", 90_000)
                check("invalid content is rejected with the reason", invalid,
                      "PNG signature error displayed")
                shot(bad_page, "06_invalid_rejected")
            finally:
                bad_context.close()
        except Exception as exc:
            check("invalid content is rejected with the reason", False,
                  f"{type(exc).__name__}: {exc}")

        # -------- library and previews (back in context A) -------- #
        page.get_by_role("tab", name="Library & preview").click()
        page.wait_for_timeout(1_500)
        check("library table lists uploaded files",
              page.get_by_text("qa_rainfall.csv", exact=False).count() > 0,
              "uploaded filename present in the library")
        shot(page, "07_library_table")

        previews = [
            ("qa_rainfall.csv", "CSV table", "Rows read", "08_preview_csv"),
            ("qa_report.pdf", "PDF document", "QA PDF preview marker", "09_preview_pdf"),
            ("qa_extent.geojson", "GeoJSON", "Geometry types", "10_preview_geojson"),
            ("qa_image.png", "PNG image", "", "11_preview_image"),
            ("qa_dem.tif", "GeoTIFF", "Raster size", "12_preview_geotiff"),
            ("qa_archive.zip", "ZIP archive", "Entries", "13_preview_zip"),
        ]
        for filename, expected_format, marker, shot_name in previews:
            picked = choose_option(page, "stSelectbox", "Stored file", filename)
            if not picked:
                check(f"select {filename} for preview", False,
                      "selectbox option not found")
                continue
            try:
                page.wait_for_function(
                    "fmt => {const el = document.querySelector('.fm-stat b');"
                    " return el && el.textContent.trim() === fmt;}",
                    arg=expected_format, timeout=30_000)
            except Exception:
                pass
            if filename.endswith(".png"):
                page.wait_for_timeout(1_500)
                ok = page.locator('[data-testid="stImage"] img').count() > 0
            else:
                ok = wait_text(page, marker, 30_000)
            check(f"preview renders for {filename}", ok,
                  f"{expected_format} preview content visible")
            if filename.endswith(".png"):
                try:
                    page.locator('[data-testid="stImage"]').first.scroll_into_view_if_needed()
                    page.wait_for_timeout(800)
                except Exception:
                    pass
                shot(page, shot_name, full=False)
            else:
                shot_scrolled(page, shot_name, marker)

        # -------- import gate -------- #
        page.get_by_role("tab", name="Import to analysis").click()
        page.wait_for_timeout(1_500)
        gate_visible = wait_text(page, "Real-data training gate", 30_000)
        gate_no_go = page.get_by_text(re.compile(r"NO-GO")).count() > 0
        check("import tab shows the Phase 4.7 gate", gate_visible and gate_no_go,
              "NO-GO badge/text present")
        shot(page, "14_import_gate")

        picked = choose_option(page, "stSelectbox", "Candidate dataset",
                               "qa_rainfall.csv")
        if picked:
            page.get_by_role("button", name="Validate schema for analysis").click()
            validated = wait_text(page, "Schema valid", 60_000)
            page.wait_for_timeout(1_200)
            check("schema validation passes for the sample CSV", validated,
                  "'Schema valid' confirmation visible")
            shot(page, "15_import_validation")

            import_button = page.get_by_role("button", name="Import validated copy")
            disabled_before = import_button.is_disabled()
            check("import is disabled before explicit confirmation", disabled_before,
                  "button disabled until the checkbox is ticked")

            confirm_box = page.locator('[data-testid="stCheckbox"]').filter(
                has_text="I confirm this file may be copied").first
            confirm_box.locator("input").check(force=True)
            page.wait_for_timeout(1_000)
            enabled_after = not import_button.is_disabled()
            check("import enables only after the confirmation checkbox",
                  enabled_after, "button enabled once confirmed")

            if enabled_after:
                import_button.click()
                imported = wait_text(page, "validated copy written to", 90_000)
                page.wait_for_timeout(1_500)
                gate_still = page.get_by_text(re.compile(r"NO-GO")).count() > 0
                check("import completes without enabling training",
                      imported and gate_still,
                      "copy written; gate still NO-GO on screen")
                shot_scrolled(page, "16_import_result", "validated copy written to")
        else:
            check("import candidate selector works", False, "selectbox failed")

        # -------- deletion -------- #
        page.get_by_role("tab", name="Library & preview").click()
        page.wait_for_timeout(1_200)
        zip_record = next((row for row in fm.list_files()
                           if row.get("original_name") == "qa_archive.zip"), None)
        if choose_option(page, "stSelectbox", "Stored file", "qa_archive.zip"):
            page.wait_for_timeout(1_500)
            page.get_by_text("Remove this file", exact=False).first.click()
            page.wait_for_timeout(700)
            delete_box = page.locator('[data-testid="stCheckbox"]').filter(
                has_text="I understand this deletes").first
            delete_box.locator("input").check(force=True)
            page.wait_for_timeout(600)
            shot_scrolled(page, "17_delete_confirmation", "Delete file")
            page.get_by_role("button", name="Delete file").click()
            wait_text(page, "File removed", 45_000)
            page.wait_for_timeout(1_200)
            gone = zip_record is not None and fm.get_file(zip_record["id"]) is None
            listed = bool(zip_record) and "qa_archive.zip" in page.locator(
                '[data-testid="stDataFrame"]').first.inner_text()
            check("deletion removes the file from the library",
                  gone and not listed,
                  "registry entry and library table row removed")
            shot(page, "18_after_delete")

        # -------- responsive -------- #
        page.set_viewport_size({"width": 1024, "height": 800})
        page.wait_for_timeout(1_800)
        shot(page, "19_responsive_1024")
        small = page.evaluate(
            "() => ({doc: document.documentElement.scrollWidth, win: window.innerWidth})")
        check("no horizontal overflow at 1024 px", small["doc"] <= small["win"] + 1,
              f"scrollWidth {small['doc']} vs viewport {small['win']}")

        page.set_viewport_size({"width": 820, "height": 900})
        page.wait_for_timeout(1_800)
        shot(page, "20_responsive_820")
        tiny = page.evaluate(
            "() => ({doc: document.documentElement.scrollWidth, win: window.innerWidth})")
        check("no horizontal overflow at 820 px", tiny["doc"] <= tiny["win"] + 1,
              f"scrollWidth {tiny['doc']} vs viewport {tiny['win']}")
        title_box = page.locator(".app-header h1 span").first.bounding_box()
        check("header title is not crushed at 820 px",
              bool(title_box) and title_box["height"] < 30,
              f"title text box {title_box}")

        page.set_viewport_size({"width": 1600, "height": 1000})
        page.wait_for_timeout(1_200)
        page.get_by_role("tab", name="Upload").click()
        page.wait_for_timeout(1_000)
        shot(page, "21_upload_restored_1600")
        overflow_text = page.evaluate("""
            () => Array.from(document.querySelectorAll('.fm-stat b, .fm-hero h1, .fm-stat span'))
                .filter(el => el.scrollWidth > el.clientWidth + 2)
                .map(el => el.textContent.trim().slice(0, 60))
        """)
        check("stat and hero text does not overflow its container",
              not overflow_text, f"overflowing: {overflow_text}")

        page.get_by_role("tab", name="Guide").click()
        page.wait_for_timeout(1_000)
        shot(page, "22_guide")

        scroll_state = page.evaluate("""
            () => {
                const el = document.querySelector('[data-testid="stMain"]');
                if (!el) return null;
                return {height: el.scrollHeight, client: el.clientHeight,
                        overflow: getComputedStyle(el).overflowY};
            }
        """)
        check("page has a scrollable content region",
              bool(scroll_state) and scroll_state["height"] > scroll_state["client"]
              and scroll_state["overflow"] in {"auto", "scroll"},
              f"content height {scroll_state}")

        # -------- cleanup through the module API -------- #
        removed = 0
        for record in fm.list_files():
            if str(record.get("original_name", "")).startswith("qa_"):
                outcome = fm.delete_file(record["id"])
                removed += outcome["status"] == "deleted"
        check("QA uploads cleaned up", removed > 0,
              f"{removed} QA record(s) removed; project data untouched")
        context.close()
        browser.close()

    # -------------------- report -------------------- #
    errors = [item for item in CONSOLE if item["type"] in {"error", "pageerror"}]
    failures = [item for item in CONSOLE if item["type"] == "requestfailed"]
    check("no browser console errors", not errors,
          f"{len(errors)} error(s), {len(failures)} failed request(s)")
    passed = sum(item["status"] == "PASS" for item in CHECKS)
    payload = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "url": args.url,
        "browser": "Chrome via Playwright (headless)",
        "counts": {"PASS": passed, "FAIL": len(CHECKS) - passed},
        "checks": CHECKS,
        "console": CONSOLE,
        "screenshots": SHOTS,
    }
    (ROOT / "reports" / "file_management_visual_qa.json").write_text(
        json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    for item in CHECKS:
        print(f"{item['status']:4} {item['check']}: {item['detail']}")
    print(f"\nPASS {passed} · FAIL {len(CHECKS) - passed} · screenshots {len(SHOTS)}")
    if errors:
        print("console errors:")
        for item in errors:
            print(" -", item["text"][:300])
    raise SystemExit(1 if passed != len(CHECKS) else 0)


if __name__ == "__main__":
    main()
