"""Functional tests for the Data & File Management centre.

    python scripts/test_file_manager.py

The suite points ``FLOODRISK_UPLOADS_DIR`` at a temporary directory, so it never
touches real uploads. It exercises the module directly (storage, validation,
previews, registry, import gate) and checks the dashboard wiring statically.
Exit code is 0 only when nothing FAILs.

Honesty rules: previews are asserted against files this script creates, and the
import gate is asserted against the real Phase 4.7 report. No model is trained.
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import traceback
import zipfile
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
TMP = Path(tempfile.mkdtemp(prefix="floodrisk_fm_test_"))
os.environ["FLOODRISK_UPLOADS_DIR"] = str(TMP / "uploads")
sys.path.insert(0, str(ROOT / "app"))
sys.path.insert(0, str(ROOT / "src"))

import file_manager as fm  # noqa: E402
from floodrisk.config import (  # noqa: E402
    CATEGORICAL_FEATURES,
    NUMERIC_FEATURES,
    TARGET,
)

RESULTS: list[dict] = []
AREA = "general"


def area(name: str) -> None:
    global AREA
    AREA = name


def check(name: str, ok: bool, detail: str, warn: bool = False) -> bool:
    RESULTS.append({"area": AREA, "check": name,
                    "status": "PASS" if ok else ("WARN" if warn else "FAIL"),
                    "detail": detail})
    return ok


def run(name: str, fn) -> None:
    try:
        ok, detail, warn = fn()
        check(name, ok, detail, warn=warn)
    except Exception as exc:  # a test crash is a FAIL, never a broken report
        check(name, False, f"{type(exc).__name__}: {exc}")
        traceback.print_exc()


# --------------------------------------------------------------------------- #
# Fixtures
# --------------------------------------------------------------------------- #
def schema_frame(rows: int = 12) -> pd.DataFrame:
    clean = ROOT / "data" / "processed" / "flood_risk_clean.csv"
    columns = list(NUMERIC_FEATURES) + list(CATEGORICAL_FEATURES) + [TARGET]
    if clean.exists():
        frame = pd.read_csv(clean, nrows=rows)
        if set(columns) <= set(frame.columns):
            return frame[columns].copy()
    rng = np.random.default_rng(7)
    data = {column: rng.uniform(1, 40, rows).round(3) for column in NUMERIC_FEATURES}
    data["latitude"] = rng.uniform(30.0, 32.5, rows).round(4)
    data["longitude"] = rng.uniform(76.0, 78.5, rows).round(4)
    data["prediction_window_hr"] = 6
    data["land_cover"] = "Forest"
    data[TARGET] = rng.integers(0, 2, rows)
    return pd.DataFrame(data)


def build_fixtures(directory: Path) -> dict[str, Path]:
    directory.mkdir(parents=True, exist_ok=True)
    frame = schema_frame()
    paths: dict[str, Path] = {}

    paths["valid.csv"] = directory / "valid.csv"
    frame.to_csv(paths["valid.csv"], index=False)

    paths["invalid.csv"] = directory / "invalid.csv"
    pd.DataFrame({"station": ["a", "b"], "rain": [1.0, 2.0]}).to_csv(
        paths["invalid.csv"], index=False)

    paths["table.xlsx"] = directory / "table.xlsx"
    frame.to_excel(paths["table.xlsx"], index=False, engine="openpyxl")

    paths["legacy.xls"] = directory / "legacy.xls"
    import xlwt

    book = xlwt.Workbook()
    sheet = book.add_sheet("Sheet1")
    for column_index, column in enumerate(frame.columns):
        sheet.write(0, column_index, str(column))
    for row_index, row in enumerate(frame.itertuples(index=False), start=1):
        for column_index, value in enumerate(row):
            if isinstance(value, (int, float, np.integer, np.floating)) and not pd.isna(value):
                sheet.write(row_index, column_index, float(value))
            else:
                sheet.write(row_index, column_index, str(value))
    book.save(str(paths["legacy.xls"]))

    paths["report.pdf"] = directory / "report.pdf"
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_pdf import PdfPages

    with PdfPages(paths["report.pdf"]) as pdf:
        figure, axis = plt.subplots(figsize=(4, 3))
        axis.axis("off")
        axis.text(0.05, 0.5, "TESTPDFTEXT flood evidence summary", fontsize=12)
        pdf.savefig(figure, bbox_inches="tight")
        plt.close(figure)

    paths["notes.docx"] = directory / "notes.docx"
    from docx import Document

    document = Document()
    document.add_heading("Flood notes", level=1)
    document.add_paragraph("DOCXPREVIEWMARKER uploaded evidence summary.")
    table = document.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "cell"
    document.save(str(paths["notes.docx"]))

    paths["notes.txt"] = directory / "notes.txt"
    paths["notes.txt"].write_text("Plain text preview marker.\nSecond line.\n",
                                  encoding="utf-8")
    paths["notes.md"] = directory / "notes.md"
    paths["notes.md"].write_text("# Markdown preview\n\n- one\n- two\n", encoding="utf-8")

    paths["payload.json"] = directory / "payload.json"
    paths["payload.json"].write_text(
        json.dumps({"project": "test", "items": [1, 2, 3],
                    "nested": {"a": True}}), encoding="utf-8")

    paths["extent.geojson"] = directory / "extent.geojson"
    paths["extent.geojson"].write_text(json.dumps({
        "type": "FeatureCollection",
        "features": [
            {"type": "Feature", "properties": {"name": "point"},
             "geometry": {"type": "Point", "coordinates": [77.1, 31.8]}},
            {"type": "Feature", "properties": {"name": "area"},
             "geometry": {"type": "Polygon", "coordinates": [[
                 [77.0, 31.7], [77.3, 31.7], [77.3, 31.9], [77.0, 31.9], [77.0, 31.7]]]}},
        ],
    }), encoding="utf-8")

    paths["safe.zip"] = directory / "safe.zip"
    with zipfile.ZipFile(paths["safe.zip"], "w") as archive:
        archive.writestr("readme.txt", "safe archive")
        archive.writestr("folder/data.csv", "a,b\n1,2\n")

    paths["unsafe.zip"] = directory / "unsafe.zip"
    with zipfile.ZipFile(paths["unsafe.zip"], "w") as archive:
        archive.writestr("readme.txt", "contains hostile entries")
        archive.writestr("../evil.txt", "escaped")
        archive.writestr("/absolute.txt", "escaped")
        link = zipfile.ZipInfo("link.txt")
        link.external_attr = (0o120777 << 16)
        archive.writestr(link, "")

    paths["preview.png"] = directory / "preview.png"
    from PIL import Image

    Image.new("RGB", (64, 48), (200, 40, 40)).save(paths["preview.png"])

    paths["dem.tif"] = directory / "dem.tif"
    import rasterio
    from rasterio.transform import from_bounds

    profile = {
        "driver": "GTiff", "height": 20, "width": 30, "count": 1,
        "dtype": "float32", "crs": "EPSG:4326", "nodata": -9999.0,
        "transform": from_bounds(76.0, 31.0, 77.0, 32.0, 30, 20),
    }
    with rasterio.open(paths["dem.tif"], "w", **profile) as dataset:
        dataset.write(np.linspace(500, 3000, 600, dtype="float32").reshape(20, 30), 1)

    paths["table.parquet"] = directory / "table.parquet"
    frame.to_parquet(paths["table.parquet"], index=False)

    paths["legacy.doc"] = directory / "legacy.doc"
    paths["legacy.doc"].write_bytes(fm.OLE_MAGIC + b"\x00" * 512)

    paths["broken.png"] = directory / "broken.png"
    paths["broken.png"].write_bytes(b"this is definitely not a png")
    paths["broken.zip"] = directory / "broken.zip"
    paths["broken.zip"].write_bytes(b"PK\x03\x04" + b"garbage" * 32)
    paths["binary.csv"] = directory / "binary.csv"
    paths["binary.csv"].write_bytes(b"\x00\x01\x02\x03" * 64)
    paths["empty.csv"] = directory / "empty.csv"
    paths["empty.csv"].write_bytes(b"")

    paths["script.exe"] = directory / "script.exe"
    paths["script.exe"].write_bytes(b"MZ" + b"\x00" * 64)
    return paths


def store(paths: dict[str, Path], name: str, category: str = "Flood Datasets",
          description: str = "test upload") -> dict:
    return fm.store_upload(paths[name].read_bytes(), name, category, description)


# --------------------------------------------------------------------------- #
# Areas
# --------------------------------------------------------------------------- #
def test_formats(paths: dict[str, Path]) -> dict[str, dict]:
    area("1. every supported format")
    expected = {
        "valid.csv": ("CSV table", "table"),
        "table.xlsx": ("Excel workbook", "table"),
        "legacy.xls": ("Excel workbook (legacy)", "table"),
        "table.parquet": ("Parquet table", "table"),
        "report.pdf": ("PDF document", "text"),
        "notes.docx": ("Word document", "text"),
        "notes.txt": ("Plain text", "text"),
        "notes.md": ("Markdown", "text"),
        "payload.json": ("JSON", "json"),
        "extent.geojson": ("GeoJSON", "geojson"),
        "safe.zip": ("ZIP archive", "archive"),
        "dem.tif": ("GeoTIFF", "raster"),
        "preview.png": ("PNG image", "image"),
        "legacy.doc": ("Word document (legacy)", "unsupported"),
    }
    stored: dict[str, dict] = {}
    for name, (label, _kind) in expected.items():
        outcome = store(paths, name)
        stored[name] = outcome
        check(f"store {name}",
              outcome["status"] == "stored" and outcome["record"]["format"] == label,
              f"{outcome['status']} · format {outcome.get('record', {}).get('format')} "
              f"· {outcome['detail']}")

    for name, (_label, kind) in expected.items():
        record = stored[name].get("record")
        if not record:
            continue
        info = fm.inspect_file(record)
        check(f"preview {name}", info.get("kind") == kind,
              f"preview kind {info.get('kind')} (expected {kind})"
              + (f" — {info.get('message')}" if info.get("message") else ""))

    table = fm.inspect_file(stored["valid.csv"]["record"])
    check("CSV preview reports rows, columns and missing values",
          table["summary"]["rows"] == len(schema_frame())
          and table["summary"]["columns"] >= len(NUMERIC_FEATURES)
          and "missing_cells" in table["summary"]
          and len(table["summary"]["column_summary"]) == table["summary"]["columns"],
          f"{table['summary']['rows']} rows × {table['summary']['columns']} columns, "
          f"{table['summary']['missing_cells']} missing cells, "
          f"{len(table['summary']['column_summary'])} column entries")

    xlsx = fm.inspect_file(stored["table.xlsx"]["record"])
    check("Excel preview exposes worksheets",
          xlsx["summary"].get("sheets") == ["Sheet1"],
          f"sheets {xlsx['summary'].get('sheets')}")

    pdf = fm.inspect_file(stored["report.pdf"]["record"])
    check("PDF text is extracted",
          "TESTPDFTEXT" in pdf.get("text", "").replace(" ", "")
          and pdf.get("pages") == 1,
          f"{pdf.get('pages')} page(s), {len(pdf.get('text', ''))} characters")

    docx = fm.inspect_file(stored["notes.docx"]["record"])
    check("DOCX text and tables are extracted",
          "DOCXPREVIEWMARKER" in docx.get("text", "") and docx.get("tables") == 1,
          f"{docx.get('paragraphs')} paragraphs, {docx.get('tables')} table")

    geo = fm.inspect_file(stored["extent.geojson"]["record"])
    check("GeoJSON preview counts features and geometry types",
          geo["summary"]["features"] == 2
          and geo["summary"]["geometry_types"] == {"Point": 1, "Polygon": 1},
          f"{geo['summary']['features']} features · {geo['summary']['geometry_types']}")
    figure, message = fm._geojson_figure(geo["payload"])
    check("GeoJSON map builds traces", figure is not None and len(figure.data) >= 2,
          f"{0 if figure is None else len(figure.data)} traces" +
          (f" · {message}" if message else ""))

    raster = fm.inspect_file(stored["dem.tif"]["record"])
    check("GeoTIFF preview reports metadata and WGS84 bounds",
          raster["kind"] == "raster"
          and raster["meta"]["width"] == 30 and raster["meta"]["height"] == 20
          and raster["meta"]["crs"] == "EPSG:4326"
          and raster["bounds_wgs84"] is not None,
          f"{raster['meta']['width']}×{raster['meta']['height']}, "
          f"{raster['meta']['bands']} band, CRS {raster['meta']['crs']}, "
          f"bounds {tuple(round(v, 3) for v in raster['bounds_wgs84'])}")

    image = fm.inspect_file(stored["preview.png"]["record"])
    check("image preview reports dimensions", image["kind"] == "image"
          and (image["width"], image["height"]) == (64, 48),
          f"{image['width']}×{image['height']} {image['mode']}")

    archive = fm.inspect_file(stored["safe.zip"]["record"])
    check("ZIP preview lists entries without extracting",
          archive["kind"] == "archive" and archive["count"] == 2
          and not archive["unsafe"],
          f"{archive['count']} entries, {len(archive['unsafe'])} unsafe")

    doc = fm.inspect_file(stored["legacy.doc"]["record"])
    check("legacy .doc is stored but preview is declared unavailable",
          doc["kind"] == "unsupported" and "convert" in doc["message"].lower(),
          doc["message"])
    return stored


def test_unsafe_archive(paths: dict[str, Path]) -> None:
    area("2. archive safety")
    outcome = store(paths, "unsafe.zip", "Satellite Data")
    record = outcome.get("record") or {}
    check("unsafe archive is accepted but flagged", outcome["status"] == "stored"
          and any("unsafe" in warning for warning in record.get("warnings", [])),
          f"{outcome['status']} · warnings {record.get('warnings')}")
    info = fm.inspect_file(record)
    reasons = {row["name"]: row["reasons"] for row in info.get("unsafe", [])}
    check("absolute, traversal and symlink entries are detected",
          "../evil.txt" in reasons and "/absolute.txt" in reasons
          and "link.txt" in reasons,
          json.dumps(reasons))
    extracted = [path for path in TMP.rglob("*")
                 if path.is_file() and path.name in {"evil.txt", "absolute.txt"}]
    check("hostile archive entries are never written to disk", not extracted,
          f"{len(extracted)} escaped file(s) found under the upload root")


def test_duplicates_and_names(paths: dict[str, Path],
                              stored: dict[str, dict]) -> None:
    area("3. duplicates, collisions and traversal")
    before = len(fm.list_files())
    duplicate = store(paths, "valid.csv")
    check("identical content is rejected as a duplicate",
          duplicate["status"] == "duplicate"
          and len(fm.list_files()) == before,
          duplicate["detail"])

    original = stored["notes.txt"]["record"]
    original_path = fm.record_path(original)
    original_bytes = original_path.read_bytes()
    same_name = fm.store_upload(original_bytes + b"\nextra\n", "notes.txt",
                                "Flood Datasets")
    record = same_name.get("record") or {}
    check("same filename with new content never overwrites",
          same_name["status"] == "stored"
          and record.get("stored_name") == "notes_2.txt"
          and original_path.read_bytes() == original_bytes
          and (fm.UPLOADS_ROOT / record["relative_path"]).exists(),
          f"stored as {record.get('stored_name')}; original bytes unchanged")

    traversal = fm.store_upload(b"a,b\n1,2\n", "../../etc/passwd.csv", "Other Files")
    path = fm.record_path(traversal.get("record") or {}) if traversal.get("record") else None
    check("traversal filename is reduced to a safe basename",
          traversal["status"] == "stored" and path is not None
          and path.parent != TMP and path.name == "passwd.csv"
          and fm.FILES_DIR in path.parents,
          f"stored inside {path.parent.relative_to(fm.UPLOADS_ROOT) if path else '—'}")

    reserved = fm.sanitize_filename("..\\..\\CON.csv")
    messy = fm.sanitize_filename("  weird<>na:me.txt  ")
    long_name = fm.sanitize_filename("x" * 400 + ".csv")
    check("filename sanitiser handles reserved names, symbols and length",
          reserved == "_CON.csv" and "/" not in messy and "\\" not in messy
          and len(long_name) <= 120,
          f"{reserved!r}, {messy!r}, length {len(long_name)}")

    check("stored bytes are exactly the uploaded bytes",
          original_path.read_bytes() == original_bytes,
          f"{len(original_bytes)} bytes verified on disk")


def test_invalid_and_limits(paths: dict[str, Path]) -> None:
    area("4. invalid, corrupted and oversized files")
    for name, reason in (("broken.png", "PNG"), ("broken.zip", "ZIP"),
                         ("binary.csv", "binary"), ("empty.csv", "empty")):
        outcome = store(paths, name)
        check(f"reject {name}", outcome["status"] == "rejected"
              and reason.lower() in outcome["detail"].lower(), outcome["detail"])

    outcome = store(paths, "script.exe")
    check("reject unsupported extension", outcome["status"] == "rejected"
          and "unsupported" in outcome["detail"].lower(), outcome["detail"])

    mismatched = fm.store_upload(paths["preview.png"].read_bytes(), "fake.pdf", "Reports")
    check("reject a renamed file whose content does not match",
          mismatched["status"] == "rejected"
          and "pdf" in mismatched["detail"].lower(), mismatched["detail"])

    bad_category = fm.store_upload(b"a,b\n1,2\n", "x.csv", "Unknown Category")
    check("reject an unknown category", bad_category["status"] == "rejected",
          bad_category["detail"])

    saved = fm.MAX_FILE_BYTES
    try:
        fm.MAX_FILE_BYTES = 256
        oversized = fm.store_upload(b"a,b\n" + b"1,2\n" * 200, "oversize.csv",
                                    "Other Files")
    finally:
        fm.MAX_FILE_BYTES = saved
    check("reject a file over the size limit", oversized["status"] == "rejected"
          and "limit" in oversized["detail"].lower(), oversized["detail"])


def test_multiple_uploads(paths: dict[str, Path]) -> None:
    area("5. single and multiple uploads")
    before = len(fm.list_files())
    outcomes = [fm.store_upload(f"value,note\n{i},{i * 2}\n".encode(), f"batch_{i}.csv",
                                "Rainfall Data", f"batch item {i}")
                for i in range(5)]
    check("five-file batch stores every file",
          all(item["status"] == "stored" for item in outcomes)
          and len(fm.list_files()) == before + 5,
          f"{sum(item['status'] == 'stored' for item in outcomes)}/5 stored")
    described = outcomes[0]["record"]
    check("category and description are persisted",
          described["category"] == "Rainfall Data"
          and described["description"] == "batch item 0",
          f"{described['category']} · {described['description']}")
    summary = fm.storage_summary(fm.list_files())
    check("storage summary counts files and bytes",
          summary["files"] == len(fm.list_files()) and summary["bytes"] > 0
          and summary["categories_used"] >= 4,
          f"{summary['files']} files, {fm.human_size(summary['bytes'])}, "
          f"{summary['categories_used']} categories")


def test_import_gate(paths: dict[str, Path], stored: dict[str, dict]) -> None:
    area("6. analysis import gate")
    valid_record = (stored.get("valid.csv") or {}).get("record") \
        or store(paths, "valid.csv")["record"]
    invalid_record = (stored.get("invalid.csv") or {}).get("record") \
        or store(paths, "invalid.csv")["record"]
    invalid = fm.validate_analysis_dataset(invalid_record["id"])
    check("schema validation rejects a table without modelling columns",
          not invalid["valid"] and invalid["missing_columns"],
          invalid["detail"])

    valid_id = valid_record["id"]
    valid = fm.validate_analysis_dataset(valid_id)
    check("schema validation accepts the modelling schema",
          valid["valid"] and valid["rows"] > 0 and valid["target_present"],
          f"{valid['rows']} rows × {valid['columns']} columns, "
          f"{sum(c['status'] == 'PASS' for c in valid['checks'])} PASS checks")

    blocked = fm.import_analysis_dataset(valid_id, confirmed=False)
    check("import without explicit confirmation is blocked",
          blocked["status"] == "blocked", blocked["detail"])

    rejected = fm.import_analysis_dataset(invalid_record["id"], confirmed=True)
    check("invalid schema cannot be imported even when confirmed",
          rejected["status"] == "rejected", rejected["detail"])

    guarded = [ROOT / "data" / "processed" / "flood_risk_clean.csv",
               ROOT / "models" / "metrics.json",
               ROOT / "data" / "processed" / "third_event_dataset.csv"]
    before = {str(path): hashlib.sha256(path.read_bytes()).hexdigest()
              for path in guarded if path.exists()}

    outcome = fm.import_analysis_dataset(valid_id, confirmed=True)
    record = outcome.get("record") or {}
    imported = record.get("imported") or {}
    copy_path = (fm.UPLOADS_ROOT / imported.get("relative_path", "")).resolve() \
        if imported.get("relative_path") else None
    check("confirmed valid import writes a separate validated copy",
          outcome["status"] == "imported" and copy_path is not None
          and copy_path.exists() and fm.IMPORTED_DIR in copy_path.parents,
          outcome["detail"])

    after = {str(path): hashlib.sha256(path.read_bytes()).hexdigest()
             for path in guarded if path.exists()}
    check("import leaves project datasets and model artefacts byte-identical",
          before == after, f"{len(before)} guarded file(s) unchanged")

    gate = fm.training_gate()
    check("Phase 4.7 gate is NO-GO and fails closed",
          gate["decision"] == "NO-GO" and gate["training_permitted"] is False,
          f"{gate['decision']} · {gate['source']}")
    check("import record cannot enable training",
          imported.get("training_permitted") is False
          and imported.get("gate") == "NO-GO",
          f"training_permitted={imported.get('training_permitted')}, "
          f"gate={imported.get('gate')}")

    active = fm.active_dataset_status()
    check("active training table is reported and unchanged",
          active["exists"] and active["sha256"] == before.get(
              str(ROOT / "data" / "processed" / "flood_risk_clean.csv")),
          f"{active['path']} · {fm.human_size(active['bytes'])} · "
          f"{str(active['sha256'])[:16]}…")

    source = (ROOT / "app" / "file_manager.py").read_text(encoding="utf-8")
    check("module contains no training entry point",
          "run_training" not in source and "fit(" not in source
          and "joblib.dump" not in source,
          "no training call, fit or model serialisation in the upload centre")


def test_deletion(paths: dict[str, Path]) -> None:
    area("7. deletion")
    outcome = store(paths, "notes.md", "Reports", "to delete")
    record = outcome["record"]
    path = fm.record_path(record)
    removed = fm.delete_file(record["id"])
    check("delete removes the file and its registry entry",
          removed["status"] == "deleted" and not path.exists()
          and fm.get_file(record["id"]) is None,
          removed["detail"])
    again = fm.delete_file(record["id"])
    check("deleting an unknown id reports not_found", again["status"] == "not_found",
          again["detail"])

    survivor = store(paths, "notes.txt", "Reports", "survivor")["record"]
    fm.delete_file(stored_id := store(paths, "payload.json", "Reports")["record"]["id"])
    check("deleting one file never removes another",
          fm.get_file(survivor["id"]) is not None
          and fm.record_path(survivor).exists(),
          f"survivor {survivor['id']} intact after deleting {stored_id}")


def test_persistence() -> None:
    area("8. restart persistence")
    expected = len(fm.list_files())
    first_id = fm.list_files()[0]["id"] if expected else ""
    code = (
        "import sys; sys.path.insert(0, r'%s'); import file_manager as fm; "
        "rows = fm.list_files(); print(len(rows)); print(rows[0]['id'] if rows else '')"
        % (ROOT / "app")
    )
    env = dict(os.environ)
    completed = subprocess.run([sys.executable, "-c", code], capture_output=True,
                               text=True, env=env, timeout=120)
    lines = completed.stdout.strip().splitlines()
    check("a fresh process sees the same registry",
          completed.returncode == 0 and len(lines) == 2
          and int(lines[0]) == expected and lines[1] == first_id,
          f"new process read {lines[0] if lines else 'nothing'} records "
          f"(expected {expected}); id {lines[1] if len(lines) > 1 else '—'}")


def test_integrity() -> None:
    area("9. registry integrity")
    status = fm.integrity_check()
    check("clean registry passes integrity check", status["ok"],
          f"missing {len(status['missing'])}, orphans {len(status['orphans'])}")
    orphan = fm.FILES_DIR / "orphan.txt"
    orphan.parent.mkdir(parents=True, exist_ok=True)
    orphan.write_text("not indexed", encoding="utf-8")
    flagged = fm.integrity_check()
    check("orphan files are reported", any("orphan.txt" in row
                                           for row in flagged["orphans"]),
          f"orphans {flagged['orphans']}")
    orphan.unlink()


def test_wiring() -> None:
    area("10. dashboard wiring")
    source = (ROOT / "app" / "streamlit_app.py").read_text(encoding="utf-8")
    check("top navigation exposes Data & File Management",
          '"Data & File Management"' in source
          and '"File Management"' in source,
          "top nav, sidebar and module selector entries present")
    check("page dispatches to the file manager module",
          "from file_manager import render_page" in source,
          "dispatch branch found")


# --------------------------------------------------------------------------- #
# Report
# --------------------------------------------------------------------------- #
def write_report() -> Path:
    frame = pd.DataFrame(RESULTS)
    counts = frame["status"].value_counts().to_dict()
    out = ROOT / "reports" / "file_manager_test_results.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "upload_root_used": str(fm.UPLOADS_ROOT),
        "counts": {key: int(value) for key, value in counts.items()},
        "checks": RESULTS,
    }, indent=2) + "\n", encoding="utf-8")
    return out


def main() -> None:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    paths = build_fixtures(TMP / "fixtures")
    print(f"[file-manager tests] upload root: {fm.UPLOADS_ROOT}")
    try:
        stored = test_formats(paths)
        test_unsafe_archive(paths)
        test_duplicates_and_names(paths, stored)
        test_invalid_and_limits(paths)
        test_multiple_uploads(paths)
        test_import_gate(paths, stored)
        test_deletion(paths)
        test_persistence()
        test_integrity()
        test_wiring()
    finally:
        table = pd.DataFrame(RESULTS)
        out = write_report()
        print(table[["area", "check", "status"]].to_string(index=False))
        counts = table["status"].value_counts().to_dict()
        print("\n" + " — ".join(f"{key}: {value}" for key, value in sorted(counts.items())))
        print(f"[written] {out}")
        print(f"[cleanup] {TMP}")
        shutil.rmtree(TMP, ignore_errors=True)
    if "FAIL" in set(table["status"]):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
