"""Data & File Management centre for the Himalayan Flash Flood dashboard.

Everything uploaded here is **unverified evidence**. It is stored under
``data/uploads/`` with a JSON registry, previewed read-only, and can only be
copied into a separate ``data/uploads/imported/`` workspace after schema
validation and an explicit user confirmation. Nothing in this module trains a
model, edits ``data/processed/`` or touches ``models/``.

Security posture
---------------
* Extension allow-list plus content-signature validation (a ``.png`` that is
  not a PNG is rejected).
* Sanitised filenames: no directories, control characters, reserved Windows
  device names or path traversal.
* Files are written with exclusive-create, so an existing file is never
  overwritten; identical content is rejected as a duplicate.
* ZIP archives are only ever *listed*; entries are inspected for absolute
  paths, ``..`` traversal, symlinks and bombs and are never extracted.
* Size limits per file and per batch.
"""
from __future__ import annotations

import hashlib
import html
import io
import json
import os
import re
import sys
import threading
import unicodedata
import uuid
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

ROOT = Path(__file__).resolve().parents[1]
_SRC = ROOT / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from floodrisk.config import (  # noqa: E402
    CATEGORICAL_FEATURES,
    NUMERIC_FEATURES,
    PHYSICAL_BOUNDS,
    TARGET,
)

# --------------------------------------------------------------------------- #
# Storage layout and limits
# --------------------------------------------------------------------------- #
UPLOADS_ROOT = Path(os.environ.get("FLOODRISK_UPLOADS_DIR",
                                   ROOT / "data" / "uploads")).resolve()
FILES_DIR = UPLOADS_ROOT / "files"
IMPORTED_DIR = UPLOADS_ROOT / "imported"
REGISTRY_PATH = UPLOADS_ROOT / "registry.json"

MAX_FILE_MB = int(os.environ.get("FLOODRISK_MAX_UPLOAD_MB", "200"))
MAX_FILE_BYTES = MAX_FILE_MB * 1024 * 1024
MAX_BATCH_BYTES = 4 * MAX_FILE_BYTES
MAX_ZIP_ENTRIES = 5_000
MAX_ZIP_UNCOMPRESSED = 2 * 1024 ** 3
MAX_PREVIEW_ROWS = 2_000
TABLE_PREVIEW_LIMIT = 200
TEXT_PREVIEW_CHARS = 20_000
INLINE_TABLE_BYTES = 80 * 1024 * 1024

EVIDENCE_LABEL = "Uploaded · unverified"

CATEGORIES = [
    "Flood Datasets",
    "Satellite Data",
    "Terrain & Elevation",
    "Rainfall Data",
    "River & Geographic Data",
    "Research Papers",
    "Reports",
    "Model Files",
    "Other Files",
]

ALLOWED_EXTENSIONS = {
    ".csv": "CSV table",
    ".xls": "Excel workbook (legacy)",
    ".xlsx": "Excel workbook",
    ".pdf": "PDF document",
    ".doc": "Word document (legacy)",
    ".docx": "Word document",
    ".txt": "Plain text",
    ".md": "Markdown",
    ".json": "JSON",
    ".zip": "ZIP archive",
    ".geojson": "GeoJSON",
    ".tif": "GeoTIFF",
    ".tiff": "GeoTIFF",
    ".png": "PNG image",
    ".jpg": "JPEG image",
    ".jpeg": "JPEG image",
    ".parquet": "Parquet table",
}
UPLOADER_TYPES = sorted({ext.lstrip(".") for ext in ALLOWED_EXTENSIONS})

GEOJSON_TYPES = {
    "FeatureCollection", "Feature", "GeometryCollection", "Point",
    "MultiPoint", "LineString", "MultiLineString", "Polygon", "MultiPolygon",
}
OLE_MAGIC = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
ANALYSIS_IMPORT_EXTENSIONS = {".csv", ".xlsx", ".xls"}

GOLD = "#e0b761"
TEAL = "#3fc6d8"

_LOCK = threading.RLock()


# --------------------------------------------------------------------------- #
# Small helpers
# --------------------------------------------------------------------------- #
def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def human_size(num_bytes: float) -> str:
    value = float(num_bytes or 0)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if value < 1024 or unit == "TB":
            return f"{value:.0f} {unit}" if unit == "B" else f"{value:.1f} {unit}"
        value /= 1024
    return f"{value:.1f} TB"


def category_slug(category: str) -> str:
    cleaned = re.sub(r"[^a-z0-9]+", "_", str(category).lower()).strip("_")
    return cleaned or "other_files"


def sanitize_filename(name: str, max_stem: int = 90) -> str:
    """Return a safe basename. Never raises; falls back to ``upload``."""
    raw = str(name or "").replace("\\", "/").split("/")[-1]
    raw = unicodedata.normalize("NFKC", raw)
    raw = re.sub(r"[\x00-\x1f\x7f]", "", raw).strip()
    suffix = Path(raw).suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        suffix = re.sub(r"[^A-Za-z0-9.]", "", suffix)
    stem = Path(raw).stem if Path(raw).suffix else raw
    stem = re.sub(r"[^A-Za-z0-9._ ()\-]", "_", stem)
    stem = re.sub(r"\s+", " ", stem).strip(" ._")
    stem = (stem[:max_stem].strip(" .") or "upload")
    if re.fullmatch(r"(con|prn|aux|nul|com[1-9]|lpt[1-9])", stem, re.I):
        stem = f"_{stem}"
    return f"{stem}{suffix}"[:120]


def _decode_text(data: bytes) -> str:
    if b"\x00" in data[:8192] and not data.startswith((b"\xff\xfe", b"\xfe\xff")):
        raise ValueError("file contains binary (NUL) bytes and is not readable text")
    for encoding in ("utf-8-sig", "utf-16", "cp1252", "latin-1"):
        try:
            text = data.decode(encoding)
        except (UnicodeDecodeError, UnicodeError):
            continue
        sample = text[:20_000]
        control = sum(1 for ch in sample if ord(ch) < 32 and ch not in "\r\n\t")
        if sample and control / len(sample) > 0.02:
            continue
        if text.strip():
            return text
    raise ValueError("file is empty or not decodable as text")


def _zip_names(data: bytes) -> list[str]:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            return archive.namelist()
    except zipfile.BadZipFile as exc:
        raise ValueError(f"not a valid ZIP/Office container ({exc})") from exc


def _require_office(names: list[str], prefix: str, label: str) -> None:
    lowered = {name.lower() for name in names}
    if "[content_types].xml" not in lowered or not any(
            name.startswith(prefix) for name in lowered):
        raise ValueError(f"not a valid {label} package (missing {prefix} content)")


def _zip_inventory(source: Any) -> dict[str, Any]:
    """Read-only archive inventory. Never extracts anything."""
    try:
        with zipfile.ZipFile(source) as archive:
            infos = archive.infolist()
    except zipfile.BadZipFile as exc:
        raise ValueError(f"not a valid ZIP archive ({exc})") from exc
    entries: list[dict[str, Any]] = []
    unsafe: list[dict[str, Any]] = []
    total = 0
    for info in infos:
        name = info.filename
        normalized = name.replace("\\", "/")
        parts = [part for part in normalized.split("/") if part]
        reasons: list[str] = []
        if normalized.startswith("/") or re.match(r"^[A-Za-z]:", normalized):
            reasons.append("absolute path")
        if ".." in parts:
            reasons.append("parent-directory traversal")
        if (info.external_attr >> 16) & 0o170000 == 0o120000:
            reasons.append("symbolic link")
        if info.flag_bits & 0x1:
            reasons.append("encrypted entry")
        if reasons:
            unsafe.append({"name": name, "reasons": reasons})
        total += info.file_size
        entries.append({
            "name": name,
            "type": "folder" if name.endswith("/") else "file",
            "size_bytes": info.file_size,
            "compressed_bytes": info.compress_size,
        })
    bomb = total > MAX_ZIP_UNCOMPRESSED or len(infos) > MAX_ZIP_ENTRIES
    return {
        "entries": entries,
        "unsafe": unsafe,
        "count": len(entries),
        "total_uncompressed": total,
        "bomb_risk": bomb,
    }


# --------------------------------------------------------------------------- #
# Content validation
# --------------------------------------------------------------------------- #
def validate_content(filename: str, data: bytes) -> tuple[str, list[str]]:
    """Validate extension + real content. Returns ``(format_label, warnings)``.

    Raises ``ValueError`` with a user-facing reason when the file is rejected.
    """
    ext = Path(str(filename)).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise ValueError(f"unsupported file type '{ext or '(none)'}'")
    if not data:
        raise ValueError("file is empty")
    if len(data) > MAX_FILE_BYTES:
        raise ValueError(f"file exceeds the {MAX_FILE_MB} MB upload limit")
    warnings: list[str] = []
    head = data[:2048]

    if ext == ".csv":
        _decode_text(data)
        label = "CSV table"
    elif ext == ".txt":
        _decode_text(data)
        label = "Plain text"
    elif ext == ".md":
        _decode_text(data)
        label = "Markdown"
    elif ext in {".json", ".geojson"}:
        text = _decode_text(data)
        try:
            payload = json.loads(text)
        except json.JSONDecodeError as exc:
            raise ValueError(f"invalid JSON: {exc.msg} (line {exc.lineno})") from exc
        is_geo = isinstance(payload, dict) and payload.get("type") in GEOJSON_TYPES
        if ext == ".geojson" and not is_geo:
            raise ValueError("not a GeoJSON object (expected a FeatureCollection, "
                             "Feature or geometry)")
        label = "GeoJSON" if is_geo else "JSON"
    elif ext == ".pdf":
        if b"%PDF-" not in head[:1024]:
            raise ValueError("not a PDF (missing %PDF header)")
        label = "PDF document"
    elif ext == ".docx":
        _require_office(_zip_names(data), "word/", "DOCX")
        label = "Word document"
    elif ext == ".xlsx":
        _require_office(_zip_names(data), "xl/", "XLSX")
        label = "Excel workbook"
    elif ext in {".doc", ".xls"}:
        if not data.startswith(OLE_MAGIC):
            raise ValueError(f"not a legacy {ext[1:].upper()} binary document")
        label = ALLOWED_EXTENSIONS[ext]
        warnings.append("legacy binary format: stored safely, preview is limited")
    elif ext == ".zip":
        inventory = _zip_inventory(io.BytesIO(data))
        label = "ZIP archive"
        if inventory["unsafe"]:
            warnings.append(f"{len(inventory['unsafe'])} unsafe archive entr"
                            f"{'y' if len(inventory['unsafe']) == 1 else 'ies'} "
                            "detected; the archive is never extracted")
        if inventory["bomb_risk"]:
            warnings.append("archive exceeds the safe entry-count/uncompressed "
                            "size limit and is flagged")
    elif ext in {".tif", ".tiff"}:
        if head[:4] not in (b"II*\x00", b"MM\x00*"):
            raise ValueError("not a TIFF/GeoTIFF file")
        label = "GeoTIFF"
    elif ext == ".png":
        if not head.startswith(b"\x89PNG\r\n\x1a\n"):
            raise ValueError("not a PNG image (bad signature)")
        label = "PNG image"
    elif ext in {".jpg", ".jpeg"}:
        if not head.startswith(b"\xff\xd8\xff"):
            raise ValueError("not a JPEG image (bad signature)")
        label = "JPEG image"
    elif ext == ".parquet":
        if not (data[:4] == b"PAR1" and data[-4:] == b"PAR1"):
            raise ValueError("not a Parquet file (bad magic bytes)")
        label = "Parquet table"
    else:  # pragma: no cover - guarded by the allow-list above
        raise ValueError(f"unsupported file type '{ext}'")
    return label, warnings


# --------------------------------------------------------------------------- #
# Registry
# --------------------------------------------------------------------------- #
def _empty_registry() -> dict[str, Any]:
    return {"version": 1, "updated_at": _now(), "files": []}


def _atomic_write(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
                   encoding="utf-8")
    os.replace(tmp, path)


def load_registry() -> dict[str, Any]:
    if not REGISTRY_PATH.exists():
        return _empty_registry()
    try:
        payload = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        registry = _empty_registry()
        registry["warning"] = "registry file was unreadable; starting a new index"
        return registry
    if not isinstance(payload, dict) or not isinstance(payload.get("files"), list):
        registry = _empty_registry()
        registry["warning"] = "registry file had an unexpected shape"
        return registry
    payload["files"] = [item for item in payload["files"] if isinstance(item, dict)]
    return payload


def save_registry(registry: dict[str, Any]) -> None:
    registry["version"] = 1
    registry["updated_at"] = _now()
    registry["files"] = list(registry.get("files", []))
    _atomic_write(REGISTRY_PATH, registry)


def list_files() -> list[dict[str, Any]]:
    return list(load_registry().get("files", []))


def get_file(record_id: str) -> dict[str, Any] | None:
    return next((row for row in list_files() if row.get("id") == record_id), None)


def record_path(record: dict[str, Any]) -> Path | None:
    """Resolve a stored path and refuse anything outside the uploads root."""
    relative = record.get("relative_path")
    if not relative:
        return None
    candidate = (UPLOADS_ROOT / str(relative)).resolve()
    if candidate != UPLOADS_ROOT and UPLOADS_ROOT not in candidate.parents:
        return None
    return candidate


def _unique_path(directory: Path, filename: str) -> Path:
    stem, suffix = Path(filename).stem, Path(filename).suffix
    candidate = directory / filename
    counter = 2
    while candidate.exists():
        candidate = directory / f"{stem}_{counter}{suffix}"
        counter += 1
    return candidate


def filter_files(records: list[dict[str, Any]], search: str = "",
                 categories: list[str] | None = None,
                 formats: list[str] | None = None) -> list[dict[str, Any]]:
    query = (search or "").strip().lower()
    out: list[dict[str, Any]] = []
    for row in records:
        if categories and row.get("category") not in categories:
            continue
        if formats and row.get("format") not in formats:
            continue
        haystack = f"{row.get('original_name', '')} {row.get('description', '')}".lower()
        if query and query not in haystack:
            continue
        out.append(row)
    return out


def storage_summary(records: list[dict[str, Any]]) -> dict[str, Any]:
    total = sum(int(row.get("size_bytes", 0)) for row in records)
    by_category: dict[str, dict[str, Any]] = {}
    for row in records:
        bucket = by_category.setdefault(
            row.get("category", "Other Files"),
            {"category": row.get("category", "Other Files"), "files": 0,
             "bytes": 0, "imported": 0},
        )
        bucket["files"] += 1
        bucket["bytes"] += int(row.get("size_bytes", 0))
        if row.get("imported"):
            bucket["imported"] += 1
    return {
        "files": len(records),
        "bytes": total,
        "categories_used": len(by_category),
        "imported": sum(1 for row in records if row.get("imported")),
        "by_category": sorted(by_category.values(), key=lambda item: (-item["files"],
                                                                    item["category"])),
    }


# --------------------------------------------------------------------------- #
# Store / delete
# --------------------------------------------------------------------------- #
def store_upload(data: bytes, filename: str, category: str,
                 description: str = "") -> dict[str, Any]:
    """Validate and store one upload. Never overwrites, never extracts."""
    global MAX_FILE_BYTES

    if category not in CATEGORIES:
        return {"status": "rejected", "detail": "choose a valid category",
                "record": None}
    if not data:
        return {"status": "rejected", "detail": "file is empty", "record": None}
    if len(data) > MAX_FILE_BYTES:
        return {"status": "rejected",
                "detail": f"file is {human_size(len(data))}, limit is "
                          f"{human_size(MAX_FILE_BYTES)}",
                "record": None}
    ext = Path(str(filename)).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        return {"status": "rejected",
                "detail": f"unsupported file type '{ext or '(none)'}'",
                "record": None}

    safe_name = sanitize_filename(filename)
    try:
        label, warnings = validate_content(safe_name, data)
    except ValueError as exc:
        return {"status": "rejected", "detail": str(exc), "record": None}

    digest = hashlib.sha256(data).hexdigest()
    clean_description = re.sub(r"[\x00-\x1f\x7f]", " ", str(description or ""))[:500].strip()

    with _LOCK:
        registry = load_registry()
        files = registry.setdefault("files", [])
        existing = next((row for row in files if row.get("sha256") == digest), None)
        if existing is not None:
            return {
                "status": "duplicate",
                "detail": f"identical content is already stored as "
                          f"'{existing.get('original_name')}' in "
                          f"{existing.get('category')}",
                "record": existing,
            }

        directory = FILES_DIR / category_slug(category)
        directory.mkdir(parents=True, exist_ok=True)
        path = _unique_path(directory, safe_name)
        try:
            with open(path, "xb") as handle:
                handle.write(data)
        except OSError as exc:
            return {"status": "rejected",
                    "detail": f"could not write the file ({exc.strerror or exc})",
                    "record": None}

        record = {
            "id": uuid.uuid4().hex[:12],
            "original_name": str(filename)[:200],
            "stored_name": path.name,
            "relative_path": path.relative_to(UPLOADS_ROOT).as_posix(),
            "category": category,
            "description": clean_description,
            "size_bytes": len(data),
            "sha256": digest,
            "extension": ext,
            "format": label,
            "uploaded_at": _now(),
            "status": "stored",
            "evidence_label": EVIDENCE_LABEL,
            "warnings": warnings,
            "imported": None,
        }
        files.append(record)
        try:
            save_registry(registry)
        except Exception:
            path.unlink(missing_ok=True)
            raise
    detail = "stored" + (f" · {len(warnings)} warning(s)" if warnings else "")
    return {"status": "stored", "detail": detail, "record": record}


def delete_file(record_id: str) -> dict[str, Any]:
    with _LOCK:
        registry = load_registry()
        files = registry.get("files", [])
        record = next((row for row in files if row.get("id") == record_id), None)
        if record is None:
            return {"status": "not_found", "detail": "no stored file has that id"}
        removed: list[str] = []
        for path in _record_artifacts(record):
            try:
                path.unlink()
                removed.append(path.name)
            except FileNotFoundError:
                continue
            except OSError as exc:
                return {"status": "error",
                        "detail": f"could not remove {path.name}: {exc}"}
        registry["files"] = [row for row in files if row.get("id") != record_id]
        save_registry(registry)
    return {"status": "deleted", "detail": f"removed {record.get('original_name')}",
            "removed": removed}


def _record_artifacts(record: dict[str, Any]) -> list[Path]:
    paths: list[Path] = []
    primary = record_path(record)
    if primary is not None and FILES_DIR in primary.parents:
        paths.append(primary)
    imported = record.get("imported") or {}
    relative = imported.get("relative_path")
    if relative:
        candidate = (UPLOADS_ROOT / str(relative)).resolve()
        if IMPORTED_DIR in candidate.parents and candidate.exists():
            paths.append(candidate)
    return paths


def integrity_check() -> dict[str, Any]:
    records = list_files()
    missing: list[str] = []
    outside: list[str] = []
    known: set[Path] = set()
    for row in records:
        path = record_path(row)
        if path is None:
            outside.append(row.get("original_name", row.get("id", "?")))
            continue
        known.add(path)
        if not path.exists():
            missing.append(row.get("original_name", row.get("id", "?")))
        imported_relative = (row.get("imported") or {}).get("relative_path")
        if imported_relative:
            candidate = (UPLOADS_ROOT / str(imported_relative)).resolve()
            if IMPORTED_DIR in candidate.parents:
                known.add(candidate)
    orphans: list[str] = []
    for base in (FILES_DIR, IMPORTED_DIR):
        if not base.exists():
            continue
        for path in base.rglob("*"):
            if path.is_file() and path not in known:
                orphans.append(path.relative_to(UPLOADS_ROOT).as_posix())
    return {"missing": sorted(missing), "orphans": sorted(orphans),
            "outside_root": sorted(outside), "ok": not (missing or orphans or outside)}


# --------------------------------------------------------------------------- #
# Previews (pure data, renderable without Streamlit)
# --------------------------------------------------------------------------- #
def _sniff_delimiter(path: Path) -> str:
    try:
        sample = path.open("r", encoding="utf-8-sig", errors="replace").read(8192)
    except OSError:
        return ","
    first = sample.splitlines()[0] if sample.splitlines() else ""
    best = ","
    best_count = 0
    for candidate in (",", ";", "\t", "|"):
        count = first.count(candidate)
        if count > best_count:
            best, best_count = candidate, count
    return best


def _read_table_frame(record: dict[str, Any], sheet: str | None = None
                      ) -> tuple[pd.DataFrame, bool, dict[str, Any]]:
    path = record_path(record)
    if path is None or not path.exists():
        raise FileNotFoundError("stored file is missing")
    ext = record.get("extension", "")
    extra: dict[str, Any] = {}
    truncated = False
    if ext == ".csv":
        delimiter = _sniff_delimiter(path)
        if path.stat().st_size <= INLINE_TABLE_BYTES:
            frame = pd.read_csv(path, sep=delimiter)
        else:
            frame = pd.read_csv(path, sep=delimiter, nrows=MAX_PREVIEW_ROWS * 10)
            truncated = True
        extra["delimiter"] = delimiter
    elif ext in {".xlsx", ".xls"}:
        book = pd.ExcelFile(path)
        extra["sheets"] = list(book.sheet_names)
        target_sheet = sheet if sheet in book.sheet_names else book.sheet_names[0]
        frame = pd.read_excel(path, sheet_name=target_sheet)
        if len(frame) > MAX_PREVIEW_ROWS * 10:
            frame = frame.head(MAX_PREVIEW_ROWS * 10)
            truncated = True
        extra["selected_sheet"] = target_sheet
    elif ext == ".parquet":
        frame = pd.read_parquet(path)
        if len(frame) > MAX_PREVIEW_ROWS * 10:
            frame = frame.head(MAX_PREVIEW_ROWS * 10)
            truncated = True
    else:
        raise ValueError(f"{ext} is not a table format")
    return frame, truncated, extra


def _table_summary(frame: pd.DataFrame, truncated: bool,
                   extra: dict[str, Any]) -> dict[str, Any]:
    missing_cells = int(frame.isna().sum().sum())
    columns = [
        {
            "column": str(column),
            "dtype": str(frame[column].dtype),
            "missing": int(frame[column].isna().sum()),
            "unique": int(frame[column].nunique(dropna=True)),
        }
        for column in frame.columns
    ]
    return {
        "rows": int(len(frame)),
        "columns": int(frame.shape[1]),
        "missing_cells": missing_cells,
        "truncated": bool(truncated),
        "column_summary": columns,
        **extra,
    }


def inspect_file(record: dict[str, Any], sheet: str | None = None) -> dict[str, Any]:
    """Return a structured, read-only preview payload for one stored file."""
    path = record_path(record)
    if path is None:
        return {"kind": "error", "message": "stored path is outside the uploads directory"}
    if not path.exists():
        return {"kind": "missing", "message": "the stored copy is missing from disk"}
    ext = str(record.get("extension") or Path(path).suffix).lower()
    label = record.get("format", ALLOWED_EXTENSIONS.get(ext, "File"))

    try:
        if ext in {".csv", ".xlsx", ".xls", ".parquet"}:
            frame, truncated, extra = _read_table_frame(record, sheet)
            return {"kind": "table", "format": label, "frame": frame,
                    "summary": _table_summary(frame, truncated, extra)}

        if ext == ".pdf":
            try:
                from pypdf import PdfReader
            except ImportError:
                return {"kind": "error",
                        "message": "PDF preview needs the 'pypdf' package "
                                   "(pip install pypdf)"}
            reader = PdfReader(str(path))
            pages = len(reader.pages)
            chunks: list[str] = []
            characters = 0
            for index, page in enumerate(reader.pages[:20]):
                try:
                    text = page.extract_text() or ""
                except Exception:
                    text = ""
                chunks.append(f"--- page {index + 1} ---\n{text.strip()}")
                characters += len(text)
                if characters > TEXT_PREVIEW_CHARS:
                    break
            text = "\n\n".join(chunks)[:TEXT_PREVIEW_CHARS]
            return {"kind": "text", "format": label, "text": text,
                    "pages": pages, "characters": characters,
                    "note": "text layer only; scanned pages need OCR"}

        if ext == ".docx":
            try:
                from docx import Document
            except ImportError:
                return {"kind": "error",
                        "message": "DOCX preview needs the 'python-docx' package "
                                   "(pip install python-docx)"}
            document = Document(str(path))
            paragraphs = [p.text.strip() for p in document.paragraphs if p.text.strip()]
            tables = len(document.tables)
            text = "\n".join(paragraphs)[:TEXT_PREVIEW_CHARS]
            return {"kind": "text", "format": label, "text": text,
                    "paragraphs": len(paragraphs), "tables": tables,
                    "characters": sum(len(p) for p in paragraphs)}

        if ext == ".doc":
            return {"kind": "unsupported", "format": label,
                    "message": "Legacy binary .doc cannot be parsed safely. The original "
                               "file is stored unchanged; convert it to .docx for a text "
                               "preview."}

        if ext in {".txt", ".md"}:
            text = _decode_text(path.read_bytes())
            return {"kind": "text", "format": label,
                    "text": text[:TEXT_PREVIEW_CHARS],
                    "lines": len(text.splitlines()), "characters": len(text),
                    "markdown": ext == ".md"}

        if ext in {".json", ".geojson"}:
            text = _decode_text(path.read_bytes())
            try:
                payload = json.loads(text)
            except json.JSONDecodeError as exc:
                return {"kind": "error", "message": f"invalid JSON: {exc.msg}"}
            formatted = json.dumps(payload, indent=2, ensure_ascii=False)
            summary: dict[str, Any] = {
                "top_level": type(payload).__name__,
                "characters": len(text),
                "formatted": formatted[:TEXT_PREVIEW_CHARS],
            }
            if isinstance(payload, dict):
                summary["keys"] = list(payload)[:40]
            if isinstance(payload, dict) and payload.get("type") in GEOJSON_TYPES:
                summary["top_level"] = payload.get("type")
                features = payload.get("features") if payload.get("type") == \
                    "FeatureCollection" else [payload]
                summary["features"] = len(features or [])
                geometry_types: dict[str, int] = {}
                for feature in features or []:
                    geometry = feature.get("geometry") if isinstance(feature, dict) else None
                    if isinstance(geometry, dict) and geometry.get("type"):
                        geometry_types[geometry["type"]] = \
                            geometry_types.get(geometry["type"], 0) + 1
                summary["geometry_types"] = geometry_types
                return {"kind": "geojson", "format": label, "summary": summary,
                        "payload": payload, "text": formatted[:TEXT_PREVIEW_CHARS]}
            return {"kind": "json", "format": label, "summary": summary,
                    "payload": payload, "text": formatted[:TEXT_PREVIEW_CHARS]}

        if ext == ".zip":
            inventory = _zip_inventory(path)
            inventory.update({"kind": "archive", "format": label})
            return inventory

        if ext in {".tif", ".tiff"}:
            try:
                import rasterio
                from rasterio.warp import transform_bounds
            except ImportError:
                return {"kind": "error",
                        "message": "GeoTIFF preview needs 'rasterio' "
                                   "(listed in requirements.txt)"}
            with rasterio.open(path) as source:
                target_h = min(256, source.height)
                target_w = min(256, source.width)
                array = source.read(1, out_shape=(target_h, target_w))
                if source.nodata is not None:
                    array = np.where(array == source.nodata, np.nan, array.astype("float32"))
                bounds = source.bounds
                lonlat = None
                if source.crs is not None:
                    try:
                        if source.crs.to_epsg() == 4326:
                            lonlat = (bounds.left, bounds.bottom, bounds.right, bounds.top)
                        else:
                            lonlat = transform_bounds(source.crs, "EPSG:4326",
                                                      *bounds)
                    except Exception:
                        lonlat = None
                meta = {
                    "driver": source.driver,
                    "width": source.width,
                    "height": source.height,
                    "bands": source.count,
                    "dtype": str(source.dtypes[0]),
                    "crs": source.crs.to_string() if source.crs else "undefined",
                    "nodata": source.nodata,
                    "resolution": (round(abs(source.res[0]), 6),
                                   round(abs(source.res[1]), 6)),
                    "bounds": (round(bounds.left, 6), round(bounds.bottom, 6),
                               round(bounds.right, 6), round(bounds.top, 6)),
                    "min": float(np.nanmin(array)) if np.isfinite(array).any() else None,
                    "max": float(np.nanmax(array)) if np.isfinite(array).any() else None,
                }
            return {"kind": "raster", "format": label, "meta": meta,
                    "array": array, "bounds_wgs84": lonlat}

        if ext in {".png", ".jpg", ".jpeg"}:
            from PIL import Image
            with Image.open(path) as image:
                image.load()
                width, height = image.size
                mode = image.mode
                frame = image.convert("RGB")
            return {"kind": "image", "format": label, "image": frame,
                    "width": width, "height": height, "mode": mode}

    except Exception as exc:  # corrupted files must degrade, never crash the page
        return {"kind": "error", "message": f"{type(exc).__name__}: {exc}"}

    return {"kind": "unsupported", "format": label,
            "message": f"no preview renderer for {ext}"}


# --------------------------------------------------------------------------- #
# Analysis import gate
# --------------------------------------------------------------------------- #
def training_gate() -> dict[str, Any]:
    """Read the Phase 4.7 readiness decision. Fails closed."""
    report = ROOT / "reports" / "DATASET_READINESS_REPORT.md"
    decision = "NO-GO"
    source = "fail-closed default (readiness report unavailable)"
    if report.exists():
        try:
            text = report.read_text(encoding="utf-8", errors="replace")
        except OSError:
            text = ""
        match = re.search(r"Real-data model training gate:\s*\**\s*(GO|NO-GO)\s*\**",
                          text, re.I)
        if match:
            decision = match.group(1).upper()
            source = "reports/DATASET_READINESS_REPORT.md"
    return {
        "decision": decision,
        "training_permitted": decision == "GO",
        "source": source,
        "detail": "Uploaded files are unverified evidence. This centre never trains "
                  "a model, never edits the active dataset and cannot override the "
                  "Phase 4.7 readiness gate.",
    }


def active_dataset_status() -> dict[str, Any]:
    path = ROOT / "data" / "processed" / "flood_risk_clean.csv"
    if not path.exists():
        return {"path": "data/processed/flood_risk_clean.csv", "exists": False,
                "bytes": 0, "modified": None, "sha256": None}
    digest = None
    if path.stat().st_size <= 64 * 1024 * 1024:
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
    return {
        "path": path.relative_to(ROOT).as_posix(),
        "exists": True,
        "bytes": path.stat().st_size,
        "modified": datetime.fromtimestamp(path.stat().st_mtime).isoformat(timespec="seconds"),
        "sha256": digest,
    }


REQUIRED_ANALYSIS_COLUMNS = list(NUMERIC_FEATURES) + list(CATEGORICAL_FEATURES)


def validate_analysis_dataset(record_id: str) -> dict[str, Any]:
    """Schema validation for CSV/Excel imports. Read-only."""
    record = get_file(record_id)
    if record is None:
        return {"status": "missing", "valid": False, "checks": [],
                "detail": "no stored file has that id"}
    ext = record.get("extension", "")
    if ext not in ANALYSIS_IMPORT_EXTENSIONS:
        return {"status": "unsupported", "valid": False, "checks": [],
                "detail": "only CSV and Excel files can enter the analysis workflow"}

    try:
        frame, _, extra = _read_table_frame(record)
    except Exception as exc:
        return {"status": "unreadable", "valid": False, "checks": [],
                "detail": f"{type(exc).__name__}: {exc}"}

    checks: list[dict[str, Any]] = []

    def add(name: str, ok: bool, detail: str, warn: bool = False) -> None:
        checks.append({"name": name, "status": "PASS" if ok else ("WARN" if warn else "FAIL"),
                       "detail": detail})

    add("table is readable", True,
        f"{len(frame):,} rows × {frame.shape[1]} columns read from "
        f"{extra.get('selected_sheet', record.get('format'))}")
    add("table has rows", len(frame) > 0, f"{len(frame):,} data rows")
    add("no duplicate column names", not frame.columns.duplicated().any(),
        "column names are unique" if not frame.columns.duplicated().any()
        else f"duplicated: {sorted(set(frame.columns[frame.columns.duplicated()]))}")

    present = [column for column in REQUIRED_ANALYSIS_COLUMNS if column in frame.columns]
    missing = [column for column in REQUIRED_ANALYSIS_COLUMNS if column not in frame.columns]
    add("modelling schema complete", not missing,
        f"{len(present)}/{len(REQUIRED_ANALYSIS_COLUMNS)} required modelling columns present"
        + (f"; missing {missing}" if missing else ""))

    add("target column present", TARGET in frame.columns,
        f"'{TARGET}' present — rows could carry labels" if TARGET in frame.columns
        else f"'{TARGET}' absent — usable only as unlabelled evidence", warn=True)

    coerced: dict[str, pd.Series] = {}
    for column in [c for c in NUMERIC_FEATURES if c in frame.columns]:
        values = pd.to_numeric(frame[column], errors="coerce")
        coerced[column] = values
        bad_share = float(values.isna().mean())
        add(f"numeric parse · {column}", bad_share <= 0.5,
            f"{bad_share:.1%} non-numeric or missing", warn=bad_share <= 0.5)

    out_of_bounds: dict[str, int] = {}
    for column, values in coerced.items():
        low, high = PHYSICAL_BOUNDS[column]
        count = int(((values < low) | (values > high)).sum())
        if count:
            out_of_bounds[column] = count
    add("values inside physical bounds", not out_of_bounds,
        "all parsed values inside the project's physical bounds" if not out_of_bounds
        else f"{sum(out_of_bounds.values())} out-of-range values: {out_of_bounds}",
        warn=True)

    missing_share = {column: float(frame[column].isna().mean())
                     for column in present if float(frame[column].isna().mean()) > 0.4}
    add("column completeness", not missing_share,
        "no required column is more than 40% empty" if not missing_share
        else f"over 40% empty: {missing_share}", warn=True)

    if "land_cover" in frame.columns:
        known = {"Forest", "Shrubland", "Grassland", "Agriculture", "Barren", "Urban"}
        values = set(frame["land_cover"].dropna().astype(str).str.strip())
        unknown = sorted(values - known)
        add("land-cover vocabulary", not unknown,
            "all land-cover values are project categories" if not unknown
            else f"unknown labels: {unknown[:8]}", warn=True)

    constants = [column for column in present if frame[column].nunique(dropna=True) <= 1]
    add("no constant required columns", not constants,
        "required columns vary" if not constants else f"constant: {constants}", warn=True)

    failing = [check for check in checks if check["status"] == "FAIL"]
    return {
        "status": "valid" if not failing else "invalid",
        "valid": not failing,
        "checks": checks,
        "rows": int(len(frame)),
        "columns": int(frame.shape[1]),
        "missing_columns": missing,
        "target_present": TARGET in frame.columns,
        "sheet": extra.get("selected_sheet"),
        "detail": "schema validated" if not failing else
                  "; ".join(check["detail"] for check in failing),
    }


def import_analysis_dataset(record_id: str, confirmed: bool = False) -> dict[str, Any]:
    """Copy a validated CSV/Excel file into the analysis workspace as evidence.

    Requires explicit confirmation. Writes only under ``data/uploads/imported``.
    """
    if confirmed is not True:
        return {"status": "blocked",
                "detail": "explicit user confirmation is required before import"}
    record = get_file(record_id)
    if record is None:
        return {"status": "missing", "detail": "no stored file has that id"}
    report = validate_analysis_dataset(record_id)
    if not report.get("valid"):
        return {"status": "rejected",
                "detail": f"validation failed: {report.get('detail')}"}

    frame, _, extra = _read_table_frame(record)
    IMPORTED_DIR.mkdir(parents=True, exist_ok=True)
    stem = sanitize_filename(record.get("original_name", "dataset")).rsplit(".", 1)[0]
    path = _unique_path(IMPORTED_DIR, f"{stem}.validated.csv")
    buffer = io.StringIO()
    frame.to_csv(buffer, index=False)
    payload = buffer.getvalue().encode("utf-8")
    with open(path, "xb") as handle:
        handle.write(payload)
    digest = hashlib.sha256(payload).hexdigest()
    gate = training_gate()

    with _LOCK:
        registry = load_registry()
        files = registry.get("files", [])
        target = next((row for row in files if row.get("id") == record_id), None)
        if target is None:
            path.unlink(missing_ok=True)
            return {"status": "missing", "detail": "record disappeared during import"}
        target["imported"] = {
            "imported_at": _now(),
            "relative_path": path.relative_to(UPLOADS_ROOT).as_posix(),
            "rows": int(len(frame)),
            "columns": int(frame.shape[1]),
            "sha256": digest,
            "size_bytes": len(payload),
            "sheet": extra.get("selected_sheet"),
            "training_permitted": bool(gate["training_permitted"]),
            "gate": gate["decision"],
            "note": "Unverified uploaded evidence copied into a separate workspace. "
                    "Not part of data/processed; no model was trained.",
        }
        target["status"] = "imported (unverified)"
        save_registry(registry)

    return {"status": "imported", "detail": f"validated copy written to "
                                             f"{path.relative_to(UPLOADS_ROOT).as_posix()}",
            "record": target, "gate": gate}


# --------------------------------------------------------------------------- #
# Rendering helpers
# --------------------------------------------------------------------------- #
def _inject_css() -> None:
    import streamlit as st

    # The page is rendered inside the dashboard shell, so gold accents are scoped
    # to this module's own classes rather than overriding the global theme.
    st.markdown("""
<style>
.fm-hero{background:radial-gradient(ellipse at 82% 0%,rgba(216,180,94,.20),transparent 46%),linear-gradient(115deg,#0d1b2c,#0a2236 72%,#0b2433);border:1px solid #3a3a2b;border-radius:15px;padding:20px 24px;margin-bottom:12px;color:#eef6ff;display:flex;justify-content:space-between;align-items:center;gap:16px;flex-wrap:wrap}
.fm-hero h1{margin:0 0 4px;font-size:1.45rem;color:#f7fbff;letter-spacing:.2px}
.fm-hero p{margin:0;color:#a9c0d4;font-size:.86rem;max-width:820px}
.fm-gate{font-size:.66rem;letter-spacing:1px;text-transform:uppercase;color:#ffd88a;background:#33270f;border:1px solid #6d5520;padding:7px 12px;border-radius:999px;white-space:nowrap}
.fm-stat{background:linear-gradient(145deg,#101f31,#0a1624);border:1px solid #22394d;border-left:3px solid #d8b45e;border-radius:11px;padding:11px 13px;height:100%}
.fm-stat span{display:block;font-size:.63rem;letter-spacing:1px;text-transform:uppercase;color:#8fa8bd}
.fm-stat b{display:block;font-size:1.35rem;color:#f4f9ff;line-height:1.35}
.fm-stat i{display:block;font-style:normal;font-size:.68rem;color:#93aabf}
.fm-note{border-left:3px solid #d8b45e;background:#141d26;color:#dce7f2;border-radius:0 8px 8px 0;padding:9px 12px;margin:6px 0 8px;font-size:.76rem;line-height:1.5}
.fm-note code{color:#ffd98f;background:#1c2733;padding:1px 4px;border-radius:4px}
.fm-gold{color:#e8c477}
.fm-badge{display:inline-block;padding:3px 9px;border-radius:999px;font-size:.63rem;letter-spacing:.6px;text-transform:uppercase;border:1px solid #6d5520;background:#2d2410;color:#ffd88a}
.fm-badge.unverified{border-color:#7a4a2a;background:#2f1e14;color:#ffb98a}
.fm-divider{height:1px;background:linear-gradient(90deg,#d8b45e55,transparent);margin:10px 0}
/* Native Streamlit widgets follow the dark theme; reinforce the gold accent */
.stApp [data-testid="stBaseButton-primary"]{background:linear-gradient(120deg,#e6c377,#c99f45)!important;border:1px solid #efd28f!important;color:#161003!important;font-weight:700}
.stApp [data-testid="stBaseButton-primary"]:hover{border-color:#ffe4a8!important;color:#0d0a02!important;background:linear-gradient(120deg,#f0d18d,#d8b45e)!important}
.stApp [data-testid="stBaseButton-primary"]:disabled{background:#152232!important;border:1px solid #2b4053!important;color:#8095a8!important;font-weight:600}
.stApp [data-testid="stFileUploaderDropzone"]{border:1px dashed #3c5266!important;border-radius:10px!important}
.stApp [data-testid="stFileUploaderDropzone"]:hover{border-color:#d8b45e!important;background:#0e2133!important}
.stApp [data-testid="stTab"]:hover{color:#e8c477!important}
.stApp [data-testid="stWidgetLabel"] p{color:#a9c1d5!important}
.stApp [data-testid="stAlertContainer"]{border-radius:9px}
</style>""", unsafe_allow_html=True)


def _stat(label: str, value: str, note: str) -> str:
    return (f'<div class="fm-stat"><span>{html.escape(label)}</span>'
            f'<b>{html.escape(value)}</b><i>{html.escape(note)}</i></div>')


def _geojson_figure(payload: dict[str, Any]) -> tuple[go.Figure | None, str]:
    features = payload.get("features") if payload.get("type") == "FeatureCollection" \
        else [payload]
    features = features or []
    lon_all: list[float] = []
    lat_all: list[float] = []
    figure = go.Figure()
    plotted = 0
    for feature in features[:1500]:
        geometry = feature.get("geometry") if isinstance(feature, dict) else None
        if not isinstance(geometry, dict):
            continue
        kind = geometry.get("type")
        coordinates = geometry.get("coordinates")
        if not coordinates:
            continue
        if kind == "Point":
            lon, lat = float(coordinates[0]), float(coordinates[1])
            figure.add_trace(go.Scattergeo(lon=[lon], lat=[lat], mode="markers",
                                           marker=dict(size=7, color=GOLD),
                                           hoverinfo="skip", showlegend=False))
            lon_all.append(lon); lat_all.append(lat); plotted += 1
        elif kind in {"LineString", "MultiLineString"}:
            lines = [coordinates] if kind == "LineString" else coordinates
            for line in lines:
                lons = [float(point[0]) for point in line]
                lats = [float(point[1]) for point in line]
                figure.add_trace(go.Scattergeo(lon=lons, lat=lats, mode="lines",
                                               line=dict(color=TEAL, width=2),
                                               hoverinfo="skip", showlegend=False))
                lon_all += lons; lat_all += lats; plotted += 1
        elif kind in {"Polygon", "MultiPolygon"}:
            polygons = [coordinates] if kind == "Polygon" else coordinates
            for polygon in polygons:
                for ring in polygon:
                    lons = [float(point[0]) for point in ring]
                    lats = [float(point[1]) for point in ring]
                    figure.add_trace(go.Scattergeo(lon=lons, lat=lats, mode="lines",
                                                   fill="toself",
                                                   fillcolor="rgba(216,180,94,.18)",
                                                   line=dict(color=GOLD, width=1.6),
                                                   hoverinfo="skip", showlegend=False))
                    lon_all += lons; lat_all += lats
                plotted += 1
    if not plotted:
        return None, "no mappable coordinates found"
    if lon_all and lat_all:
        figure.update_geos(projection_type="mercator", showland=True, landcolor="#0b1b29",
                           showocean=True, oceancolor="#071320", showcountries=True,
                           countrycolor="#3b5266",
                           center=dict(lat=(min(lat_all) + max(lat_all)) / 2,
                                       lon=(min(lon_all) + max(lon_all)) / 2),
                           lataxis_range=[min(lat_all) - 0.6, max(lat_all) + 0.6],
                           lonaxis_range=[min(lon_all) - 0.6, max(lon_all) + 0.6],
                           lataxis_gridcolor="#1e3648", lonaxis_gridcolor="#1e3648")
    figure.update_layout(height=460, margin=dict(l=4, r=4, t=6, b=4),
                         paper_bgcolor="#0a1725", font=dict(color="#c9daea", size=11),
                         showlegend=False)
    return figure, ""


def _bounds_figure(bounds: tuple[float, float, float, float], title: str) -> go.Figure:
    west, south, east, north = bounds
    figure = go.Figure(go.Scattergeo(
        lon=[west, east, east, west, west], lat=[south, south, north, north, south],
        mode="lines+markers", fill="toself", fillcolor="rgba(216,180,94,.18)",
        line=dict(color=GOLD, width=2), marker=dict(size=5, color=GOLD),
        name="Raster footprint", hoverinfo="skip"))
    figure.update_geos(projection_type="mercator", showland=True, landcolor="#0b1b29",
                       showocean=True, oceancolor="#071320",
                       lataxis_range=[south - 0.4, north + 0.4],
                       lonaxis_range=[west - 0.4, east + 0.4],
                       lataxis_gridcolor="#1e3648", lonaxis_gridcolor="#1e3648")
    figure.update_layout(height=380, margin=dict(l=4, r=4, t=26, b=4),
                         title=dict(text=title, font=dict(size=12, color="#e8c477")),
                         paper_bgcolor="#0a1725", font=dict(color="#c9daea", size=11))
    return figure


def render_preview(info: dict[str, Any], key: str = "fm") -> None:
    import streamlit as st

    kind = info.get("kind")
    if kind == "table":
        summary = info["summary"]
        frame: pd.DataFrame = info["frame"]
        cols = st.columns(4)
        cols[0].metric("Rows read", f"{summary['rows']:,}")
        cols[1].metric("Columns", f"{summary['columns']:,}")
        cols[2].metric("Missing cells", f"{summary['missing_cells']:,}")
        cols[3].metric("Sheets" if summary.get("sheets") else "Format",
                       len(summary.get("sheets", [])) if summary.get("sheets")
                       else info.get("format", "table"))
        if summary.get("truncated"):
            st.warning("Large file: only the first rows were read for this preview.")
        if summary.get("sheets"):
            st.caption("Sheets: " + ", ".join(str(name) for name in summary["sheets"]))
        st.dataframe(frame.head(TABLE_PREVIEW_LIMIT), width="stretch", height=340)
        with st.expander("Column names, dtypes and missing values"):
            st.dataframe(pd.DataFrame(summary["column_summary"]), hide_index=True,
                         width="stretch")
        return

    if kind == "text":
        meta = st.columns(3)
        if info.get("pages") is not None:
            meta[0].metric("Pages", info["pages"])
        if info.get("paragraphs") is not None:
            meta[0].metric("Paragraphs", info["paragraphs"])
            meta[1].metric("Tables", info.get("tables", 0))
        if info.get("lines") is not None:
            meta[0].metric("Lines", f"{info['lines']:,}")
            meta[1].metric("Characters", f"{info['characters']:,}")
        st.caption(info.get("note", "Read-only text preview, truncated for display."))
        text = info.get("text") or ""
        if not text.strip():
            st.info("No extractable text found in this document.")
        elif info.get("markdown"):
            st.markdown(text)
        else:
            st.text(text)
        return

    if kind == "json":
        summary = info["summary"]
        st.caption(f"Top level: {summary.get('top_level')} · "
                   f"{summary.get('characters', 0):,} characters")
        if summary.get("keys"):
            st.caption("Top-level keys: " + ", ".join(str(k) for k in summary["keys"][:20]))
        st.json(info["payload"], expanded=1)
        return

    if kind == "geojson":
        summary = info["summary"]
        cols = st.columns(3)
        cols[0].metric("Features", f"{summary.get('features', 0):,}")
        cols[1].metric("Geometry types", len(summary.get("geometry_types", {})))
        cols[2].metric("Type", summary.get("top_level", "object"))
        st.caption("Geometry types: " + (", ".join(
            f"{name} ×{count}" for name, count in summary.get("geometry_types", {}).items())
            or "none"))
        figure, message = _geojson_figure(info["payload"])
        if figure is None:
            st.info(message)
        else:
            st.plotly_chart(figure, width="stretch", key=f"{key}_geojson")
        with st.expander("Formatted GeoJSON (truncated)"):
            st.code(info.get("text", "")[:TEXT_PREVIEW_CHARS], language="json")
        return

    if kind == "raster":
        meta = info["meta"]
        cols = st.columns(4)
        cols[0].metric("Raster size", f"{meta['width']} × {meta['height']}")
        cols[1].metric("Bands", meta["bands"])
        cols[2].metric("CRS", str(meta["crs"]))
        cols[3].metric("Pixel size", f"{meta['resolution'][0]:g}")
        st.dataframe(pd.DataFrame([
            {"Property": "Driver", "Value": meta["driver"]},
            {"Property": "Data type", "Value": meta["dtype"]},
            {"Property": "NoData", "Value": str(meta["nodata"])},
            {"Property": "Bounds (native CRS)", "Value": ", ".join(f"{v:g}" for v in meta["bounds"])},
            {"Property": "Band 1 minimum", "Value": "n/a" if meta["min"] is None else f"{meta['min']:.3f}"},
            {"Property": "Band 1 maximum", "Value": "n/a" if meta["max"] is None else f"{meta['max']:.3f}"},
        ]), hide_index=True, width="stretch")
        array = info.get("array")
        if array is not None and np.isfinite(array).any():
            preview = px.imshow(array, aspect="auto", binary_string=False,
                                color_continuous_scale=["#0a1725", "#1b6a7c", "#d8b45e"],
                                labels={"x": "column", "y": "row", "color": "value"},
                                title="Band 1 preview (downsampled)")
            preview.update_layout(height=340, margin=dict(l=4, r=4, t=30, b=4),
                                  paper_bgcolor="#0a1725", coloraxis_showscale=False)
            st.plotly_chart(preview, width="stretch", key=f"{key}_raster_image")
        bounds = info.get("bounds_wgs84")
        if bounds:
            st.plotly_chart(_bounds_figure(bounds, "Raster footprint (WGS84)"),
                            width="stretch", key=f"{key}_raster_map")
        else:
            st.caption("Footprint map unavailable: the raster has no usable CRS.")
        return

    if kind == "image":
        st.image(info["image"], width=520,
                 caption=f"{info['format']} · {info['width']} × {info['height']} px · "
                         f"{info['mode']}")
        return

    if kind == "archive":
        cols = st.columns(3)
        cols[0].metric("Entries", f"{info['count']:,}")
        cols[1].metric("Uncompressed", human_size(info["total_uncompressed"]))
        cols[2].metric("Unsafe entries", len(info["unsafe"]))
        if info["unsafe"]:
            st.error("This archive contains entries that would escape the extraction "
                     "directory or link elsewhere. It is listed only and never extracted.")
            st.dataframe(pd.DataFrame([
                {"Entry": row["name"], "Reason": ", ".join(row["reasons"])}
                for row in info["unsafe"]
            ]), hide_index=True, width="stretch")
        if info.get("bomb_risk"):
            st.warning("Archive flagged for entry-count/uncompressed-size limits "
                       "(possible zip bomb).")
        st.dataframe(pd.DataFrame([
            {"Entry": row["name"], "Type": row["type"],
             "Size": human_size(row["size_bytes"]),
             "Compressed": human_size(row["compressed_bytes"])}
            for row in info["entries"][:300]
        ]), hide_index=True, width="stretch", height=320)
        st.caption("Archive contents are listed in memory only. No file is extracted.")
        return

    if kind in {"unsupported", "missing"}:
        st.warning(info.get("message", "preview unavailable"))
        return

    st.error(info.get("message", "this file could not be previewed"))


def _render_upload_tab(stats: dict[str, Any]) -> None:
    import streamlit as st

    st.markdown("#### Upload evidence files")
    st.caption(f"Drag and drop one or more files, or browse. This session accepts up to "
               f"{MAX_FILE_MB} MB per file and {human_size(MAX_BATCH_BYTES)} per batch. "
               "Files are validated against their real content, given a collision-safe "
               "name and stored with the original bytes unchanged.")

    settings = st.columns([1.1, 2.1])
    category = settings[0].selectbox("Category", CATEGORIES, key="fm_upload_category")
    description = settings[1].text_input(
        "Description (optional)", key="fm_upload_description",
        placeholder="e.g. IMD district rainfall table for 12 July 2023")

    uploads = st.file_uploader(
        "Drop files here or click to browse",
        type=UPLOADER_TYPES,
        accept_multiple_files=True,
        key="fm_uploader",
        help="Supported: CSV, XLS/XLSX, PDF, DOC/DOCX, TXT/MD, JSON, ZIP, GeoJSON, "
             "GeoTIFF, PNG/JPG/JPEG and Parquet.",
    )

    pending_bytes = 0
    if uploads:
        rows = []
        for upload in uploads:
            size = len(upload.getvalue())
            pending_bytes += size
            ext = Path(upload.name).suffix.lower()
            rows.append({
                "File": upload.name,
                "Detected type": ALLOWED_EXTENSIONS.get(ext, "unsupported"),
                "Size": human_size(size),
                "Pre-check": "ready" if ext in ALLOWED_EXTENSIONS
                             and size <= MAX_FILE_BYTES else "will be rejected",
            })
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
        st.caption(f"{len(uploads)} file(s) · {human_size(pending_bytes)} total")

    if st.button("Validate and store uploads", type="primary", width="stretch",
                 key="fm_store_button", disabled=not uploads):
        if pending_bytes > MAX_BATCH_BYTES:
            st.error(f"Batch is {human_size(pending_bytes)}; the limit is "
                     f"{human_size(MAX_BATCH_BYTES)}. Upload fewer files at a time.")
        else:
            seen: set[str] = st.session_state.setdefault("fm_seen_hashes", set())
            results: list[dict[str, Any]] = []
            progress = st.progress(0.0, text="Starting…")
            total = len(uploads)
            for index, upload in enumerate(uploads, start=1):
                data = upload.getvalue()
                digest = hashlib.sha256(data).hexdigest()
                progress.progress((index - 0.5) / total, text=f"Checking {upload.name}")
                if digest in seen:
                    results.append({"File": upload.name, "Status": "skipped",
                                    "Detail": "already handled in this session"})
                    continue
                outcome = store_upload(data, upload.name, category, description)
                if outcome["status"] in {"stored", "duplicate"}:
                    seen.add(digest)
                record = outcome.get("record") or {}
                results.append({
                    "File": upload.name,
                    "Status": outcome["status"],
                    "Detail": outcome["detail"],
                    "Stored as": record.get("stored_name", "—"),
                })
                progress.progress(index / total, text=f"{index} of {total} processed")
            progress.empty()
            st.session_state["fm_upload_results"] = results
            st.rerun()

    for result in st.session_state.get("fm_upload_results", []):
        status = result["Status"]
        line = f"**{result['File']}** — {result['Detail']}"
        if status == "stored":
            st.success(f"{line} · saved as `{result.get('Stored as', '')}`")
        elif status == "duplicate":
            st.warning(f"{line} (no second copy was created)")
        elif status == "skipped":
            st.info(line)
        else:
            st.error(line)

    st.markdown('<div class="fm-divider"></div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="fm-note">Uploaded files are <b>unverified evidence</b>. They are '
        'never merged into <code>data/processed/</code>, never used by the saved '
        'predictor, and never start training. Identical content is rejected by SHA-256; '
        'a different file with the same name is stored under a new name, so nothing '
        'is overwritten.</div>', unsafe_allow_html=True)


def _render_library_tab(records: list[dict[str, Any]]) -> None:
    import streamlit as st

    if not records:
        st.info("No files have been uploaded yet. Use the Upload tab to add evidence.")
        return

    search = st.text_input("Search filename or description", key="fm_search",
                           placeholder="e.g. rainfall, bilaspur, sentinel")
    filters = st.columns(2)
    categories = filters[0].multiselect(
        "Category filter", CATEGORIES,
        default=[], key="fm_filter_categories")
    formats = filters[1].multiselect(
        "Format filter", sorted({row.get("format", "File") for row in records}),
        default=[], key="fm_filter_formats")
    filtered = filter_files(records, search, categories, formats)
    st.caption(f"{len(filtered)} of {len(records)} file(s) match the current filters.")

    if not filtered:
        st.warning("No files match those filters.")
        return

    table = pd.DataFrame([
        {
            "File": row.get("original_name"),
            "Format": row.get("format"),
            "Category": row.get("category"),
            "Size": human_size(row.get("size_bytes", 0)),
            "Uploaded (UTC)": str(row.get("uploaded_at", ""))[:16].replace("T", " "),
            "Status": row.get("status", "stored"),
            "Description": row.get("description", ""),
        }
        for row in filtered
    ])
    st.dataframe(table, hide_index=True, width="stretch",
                 height=min(360, 38 + 35 * len(table)))

    ids = [row["id"] for row in filtered]

    def label(record_id: str) -> str:
        row = next(item for item in filtered if item["id"] == record_id)
        return f"{row.get('original_name')} · {row.get('category')} · " \
               f"{human_size(row.get('size_bytes', 0))}"

    st.markdown("#### Open a file")
    chosen = st.selectbox("Stored file", ids, format_func=label, key="fm_library_pick")
    record = next(item for item in filtered if item["id"] == chosen)
    path = record_path(record)
    size = human_size(record.get("size_bytes", 0))

    meta = st.columns(4)
    meta[0].markdown(_stat("Format", str(record.get("format", "—")),
                           str(record.get("extension", ""))), unsafe_allow_html=True)
    meta[1].markdown(_stat("Size", size, f"{record.get('size_bytes', 0):,} bytes"),
                     unsafe_allow_html=True)
    meta[2].markdown(_stat("Uploaded", str(record.get("uploaded_at", ""))[:10],
                           str(record.get("uploaded_at", ""))[11:16] + " UTC"),
                     unsafe_allow_html=True)
    meta[3].markdown(_stat("Evidence", "Unverified",
                           str(record.get("category", ""))), unsafe_allow_html=True)
    st.markdown(
        f'<div class="fm-note"><span class="fm-badge unverified">unverified upload</span> '
        f'&nbsp;{html.escape(str(record.get("description") or "No description"))}'
        f'<br><code>{html.escape(str(record.get("sha256", ""))[:32])}…</code> · '
        f'id {html.escape(str(record.get("id", "")))}</div>', unsafe_allow_html=True)
    if record.get("warnings"):
        for warning in record["warnings"]:
            st.warning(warning)

    action_cols = st.columns([1, 1.4])
    if path is not None and path.exists():
        action_cols[0].download_button(
            "Download original", data=path.read_bytes(),
            file_name=record.get("original_name", path.name),
            mime="application/octet-stream", width="stretch",
            key=f"fm_download_{record['id']}")
    else:
        action_cols[0].error("Stored copy is missing from disk.")

    with st.spinner("Reading preview…"):
        info = inspect_file(record)
    if info.get("kind") == "table" and info["summary"].get("sheets"):
        sheets = info["summary"]["sheets"]
        picked_sheet = st.selectbox("Worksheet", sheets, index=0,
                                    key=f"fm_sheet_{record['id']}")
        if picked_sheet != info["summary"].get("selected_sheet"):
            info = inspect_file(record, sheet=picked_sheet)
    render_preview(info, key=f"fm_{record['id']}")

    with st.expander("Remove this file"):
        st.caption("Deleting removes the stored original and any validated import copy. "
                   "Project datasets and model artefacts are never touched.")
        confirm = st.checkbox("I understand this deletes the stored copy",
                              key=f"fm_delete_confirm_{record['id']}")
        if st.button("Delete file", key=f"fm_delete_{record['id']}",
                     disabled=not confirm):
            outcome = delete_file(record["id"])
            if outcome["status"] == "deleted":
                st.session_state["fm_library_message"] = outcome["detail"]
                st.rerun()
            else:
                st.error(outcome["detail"])


def _render_import_tab(records: list[dict[str, Any]]) -> None:
    import streamlit as st

    gate = training_gate()
    active = active_dataset_status()

    gate_text = gate["decision"]
    st.markdown(
        f'<div class="fm-note"><b>Real-data training gate: '
        f'<span class="fm-gold">{html.escape(gate_text)}</span></b> '
        f'({html.escape(gate["source"])}). {html.escape(gate["detail"])}</div>',
        unsafe_allow_html=True)
    st.caption(f"Active training table: `{active['path']}` · "
               f"{human_size(active['bytes'])} · modified {active['modified']} · "
               f"unchanged by this module.")

    import_message = st.session_state.get("fm_import_message")
    if import_message:
        st.success(f"Import complete. {import_message} No model was trained; "
                   "the Phase 4.7 gate remains NO-GO.")

    eligible = [row for row in records
                if row.get("extension") in ANALYSIS_IMPORT_EXTENSIONS]
    if not eligible:
        st.info("Upload a CSV or Excel file to validate it for the analysis workflow.")
    else:
        st.markdown("#### Validate a CSV/Excel dataset")
        chosen = st.selectbox(
            "Candidate dataset", [row["id"] for row in eligible],
            format_func=lambda rid: next(
                f"{row['original_name']} · {row['category']}"
                for row in eligible if row["id"] == rid),
            key="fm_import_pick")
        if st.button("Validate schema for analysis", width="stretch",
                     key="fm_validate_button"):
            st.session_state["fm_validation"] = validate_analysis_dataset(chosen)
            st.session_state["fm_validation_id"] = chosen
            st.session_state.pop("fm_import_confirm", None)
            st.session_state.pop("fm_import_message", None)

        report = st.session_state.get("fm_validation")
        report_id = st.session_state.get("fm_validation_id")
        if report and report_id == chosen:
            st.dataframe(pd.DataFrame(report.get("checks", [])),
                         hide_index=True, width="stretch")
            if report.get("valid"):
                st.success(f"Schema valid: {report['rows']:,} rows × "
                           f"{report['columns']} columns. "
                           + ("Target column present." if report.get("target_present")
                              else "No target column — usable as evidence only."))
                confirmed = st.checkbox(
                    "I confirm this file may be copied into the analysis workspace as "
                    "unverified evidence (no model will be trained).",
                    key="fm_import_confirm")
                if st.button("Import validated copy", type="primary", width="stretch",
                             key="fm_import_button", disabled=not confirmed):
                    outcome = import_analysis_dataset(report_id, confirmed=confirmed)
                    if outcome["status"] == "imported":
                        st.success(outcome["detail"])
                        st.session_state["fm_import_message"] = outcome["detail"]
                        st.rerun()
                    else:
                        st.error(outcome["detail"])
            else:
                st.error(f"Validation failed: {report.get('detail')}. "
                         "The file stays available as upload evidence but cannot "
                         "enter the analysis workflow.")

    imported = [row for row in records if row.get("imported")]
    if imported:
        st.markdown("#### Imported evidence copies")
        st.dataframe(pd.DataFrame([
            {
                "Source file": row["original_name"],
                "Copy": row["imported"].get("relative_path"),
                "Rows": row["imported"].get("rows"),
                "Columns": row["imported"].get("columns"),
                "Imported (UTC)": str(row["imported"].get("imported_at", ""))[:19]
                                  .replace("T", " "),
                "Gate": row["imported"].get("gate"),
                "Training": "not permitted" if not row["imported"].get(
                    "training_permitted") else "permitted",
            }
            for row in imported
        ]), hide_index=True, width="stretch")

    st.markdown('<div class="fm-note">Importing copies a validated table into '
                '<code>data/uploads/imported/</code> only. The active training data, '
                'the saved predictor and every metric file are untouched; the Phase 4.7 '
                'NO-GO decision is enforced in code, not just in the interface.</div>',
                unsafe_allow_html=True)


def _render_guide_tab() -> None:
    import streamlit as st

    st.markdown("""
#### How this centre works

1. **Upload** — pick a category, add an optional description, then drag files onto the
   uploader. Press *Validate and store uploads*. Each file is checked for its real
   content, given a safe unique name and written under `data/uploads/files/<category>/`.
2. **Preview** — open the Library tab and choose a file. Tables show rows, columns and
   missing values; PDF/DOCX/TXT show readable text; JSON is formatted; GeoJSON is
   mapped; GeoTIFF shows raster metadata, a band preview and its WGS84 footprint; images
   render inline; ZIP archives are listed without ever being extracted.
3. **Organise** — search and filter by category or format, and see per-category counts
   and storage. Descriptions are stored in the registry alongside each upload.
4. **Import** — only CSV/Excel can enter the analysis workflow, and only after the
   schema check passes and you tick the confirmation box. The validated copy lands in
   `data/uploads/imported/`; `data/processed/` and `models/` are never written.

#### Evidence status

Uploaded files are **unverified evidence**. They are visually and structurally separated
from verified project data (GFD/DFO, Sentinel-1 RTC, ERA5-Land, SRTM, HydroRIVERS) and
can never silently become the training dataset.

#### Security and limits

- Extension allow-list plus content signatures; a renamed binary file is rejected.
- SHA-256 duplicate detection, exclusive file creation, collision-safe names.
- Path traversal, absolute paths, symlinks and zip bombs are detected in archives.
- Legacy `.doc`/`.xls` files are stored unchanged; `.doc` preview is unavailable.
- Limits: 200 MB per file, 800 MB per batch, 5,000 archive entries / 2 GB uncompressed.

Full documentation: `docs/FILE_MANAGEMENT.md`.
""")


def render_page() -> None:
    import streamlit as st

    _inject_css()
    gate = training_gate()
    registry = load_registry()
    records = registry.get("files", [])
    stats = storage_summary(records)

    st.markdown(
        f'<div class="fm-hero"><div><h1>Data &amp; File Management</h1>'
        f'<p>Upload, inspect, organise and validate evidence files in one place. '
        f'Everything here is unverified upload evidence and is kept separate from the '
        f'project\'s verified datasets.</p></div>'
        f'<span class="fm-gate">Training gate · {html.escape(gate["decision"])}</span>'
        f'</div>', unsafe_allow_html=True)

    if registry.get("warning"):
        st.warning(registry["warning"])
    if st.session_state.pop("fm_library_message", None):
        st.success("File removed.")

    columns = st.columns(4)
    columns[0].markdown(_stat("Stored files", f"{stats['files']:,}",
                              f"{stats['categories_used']} categories used"),
                        unsafe_allow_html=True)
    columns[1].markdown(_stat("Storage used", human_size(stats["bytes"]),
                              f"limit {MAX_FILE_MB} MB per file"),
                        unsafe_allow_html=True)
    columns[2].markdown(_stat("Imported copies", f"{stats['imported']:,}",
                              "validated, unverified evidence"),
                        unsafe_allow_html=True)
    integrity = integrity_check()
    columns[3].markdown(_stat("Registry health",
                              "OK" if integrity["ok"] else "review",
                              f"{len(integrity['missing'])} missing · "
                              f"{len(integrity['orphans'])} orphan"),
                        unsafe_allow_html=True)
    if not integrity["ok"]:
        st.warning("Registry integrity needs attention: "
                   f"missing {integrity['missing']}, orphans {integrity['orphans']}.")

    tabs = st.tabs(["Upload", "Library & preview", "Import to analysis",
                    "Dashboard data", "Guide"])
    with tabs[0]:
        _render_upload_tab(stats)
    with tabs[1]:
        _render_library_tab(records)
    with tabs[2]:
        _render_import_tab(records)
    with tabs[3]:
        _render_dashboard_tab(records)
    with tabs[4]:
        _render_guide_tab()


def _render_dashboard_tab(records: list[dict[str, Any]]) -> None:
    """Link stored uploads to the existing dashboard views (read-only)."""
    import streamlit as st

    import dataset_context as ctx

    st.markdown("#### Dashboard dataset links")
    st.caption("Apply a stored upload so the existing dashboard, 2D map and 3D "
               "terrain read it. Applied files are display data: **no model is "
               "trained, no live probability is produced and the Phase 4.7 gate "
               "stays NO-GO**.")
    if st.session_state.pop("fm_dataset_message", None):
        st.success(st.session_state.pop("fm_dataset_detail", "Dataset applied."))

    tabular = ctx.active_tabular()
    geometry = ctx.active_geometry()
    dem = ctx.active_dem()
    table_recs = [row for row in records
                  if str(row.get("extension")) in {".csv", ".xlsx", ".xls"}]
    geometry_recs = [row for row in records
                     if str(row.get("extension")) in {".geojson", ".json"}]
    dem_recs = [row for row in records if str(row.get("extension")) in {".tif", ".tiff"}]

    summary = st.columns(3)
    for column, label, value, sub in (
            (summary[0], "Tabular (charts & statistics)",
             tabular["label"] if tabular else "Original project dataset",
             f"{len(tabular['frame']):,} rows" if tabular else "flood_risk_clean.csv"),
            (summary[1], "2D map geometry",
             geometry["label"] if geometry else "Project boundary",
             f"{geometry['features']} feature(s)" if geometry else "himachal_pradesh.geojson"),
            (summary[2], "3D terrain elevation",
             dem["label"] if dem else "SAR cell elevations",
             f"{dem['shape'][0]}×{dem['shape'][1]} cells" if dem else "third_event_dataset.csv")):
        column.markdown(_stat(label, html.escape(str(value))[:44], sub),
                        unsafe_allow_html=True)

    st.markdown("##### 1 · Tabular dataset")
    left, right = st.columns([1.1, 1.4])
    with left:
        if not table_recs:
            st.info("Upload a CSV or Excel file first.")
            table_id = None
        else:
            table_id = st.selectbox(
                "Stored table", [row["id"] for row in table_recs],
                format_func=lambda rid: next(
                    f"{row['original_name']} · {human_size(row.get('bytes', 0))}"
                    for row in table_recs if row["id"] == rid),
                key="fm_dash_table_pick")
    with right:
        if table_id:
            info = ctx.table_columns(table_id)
            if not info["columns"]:
                st.warning("The table header could not be read.")
            else:
                mapping = info["mapping"]
                c1, c2, c3 = st.columns(3)
                value_index = (info["numeric"].index(mapping["value"])
                               if mapping.get("value") in info["numeric"] else 0)
                value = c1.selectbox("Measurement", info["numeric"] or info["columns"],
                                     index=value_index, key="fm_dash_value")
                date_options = ["(row order)"] + info["columns"]
                date_default = (info["columns"].index(mapping["date"]) + 1
                                if mapping.get("date") in info["columns"] else 0)
                date = c2.selectbox("Date / period", date_options, index=date_default,
                                    key="fm_dash_date")
                group_options = ["(no grouping)"] + info["columns"]
                group_default = (info["columns"].index(mapping["group"]) + 1
                                 if mapping.get("group") in info["columns"] else 0)
                group = c3.selectbox("Location / cell", group_options,
                                     index=group_default, key="fm_dash_group")
                if st.button("Apply table to dashboard", type="primary",
                             width="stretch", key="fm_dash_apply_table"):
                    result = ctx.apply_tabular(
                        table_id, value_col=value,
                        date_col=None if date == "(row order)" else date,
                        group_col=None if group == "(no grouping)" else group)
                    if result["status"] == "applied":
                        st.session_state["fm_dataset_message"] = True
                        st.session_state["fm_dataset_detail"] = (
                            f"Dashboard table set to {result['label']} "
                            f"({result['rows']:,} mapped rows). Charts, statistics "
                            "and maps now read this file. No model was trained.")
                        st.rerun()
                    else:
                        st.error(result["detail"])

    st.markdown("##### 2 · 2D map geometry (GeoJSON)")
    g1, g2 = st.columns([1.1, 1.4])
    with g1:
        if not geometry_recs:
            st.info("Upload a GeoJSON file to draw its geometry on the 2D map.")
            geometry_id = None
        else:
            geometry_id = st.selectbox(
                "Stored GeoJSON", [row["id"] for row in geometry_recs],
                format_func=lambda rid: next(row["original_name"]
                                             for row in geometry_recs if row["id"] == rid),
                key="fm_dash_geo_pick")
    with g2:
        if geometry_id and st.button("Apply geometry to 2D map", width="stretch",
                                     key="fm_dash_apply_geo"):
            result = ctx.apply_geometry(geometry_id)
            if result["status"] == "applied":
                st.session_state["fm_dataset_message"] = True
                st.session_state["fm_dataset_detail"] = (
                    f"2D map geometry set to {result['detail']} "
                    f"({result['features']} feature(s)).")
                st.rerun()
            else:
                st.error(result["detail"])

    st.markdown("##### 3 · 3D terrain elevation (GeoTIFF)")
    d1, d2 = st.columns([1.1, 1.4])
    with d1:
        if not dem_recs:
            st.info("Upload a GeoTIFF to rebuild the 3D terrain surface from it.")
            dem_id = None
        else:
            dem_id = st.selectbox(
                "Stored GeoTIFF", [row["id"] for row in dem_recs],
                format_func=lambda rid: next(row["original_name"]
                                             for row in dem_recs if row["id"] == rid),
                key="fm_dash_dem_pick")
    with d2:
        if dem_id and st.button("Apply elevation to 3D terrain", width="stretch",
                                key="fm_dash_apply_dem"):
            result = ctx.apply_dem(dem_id)
            if result["status"] == "applied":
                st.session_state["fm_dataset_message"] = True
                st.session_state["fm_dataset_detail"] = (
                    f"Terrain elevation set to {result['detail']} "
                    f"({result['shape'][0]}×{result['shape'][1]} cells, "
                    f"{result['min']:.0f}–{result['max']:.0f} m).")
                st.rerun()
            else:
                st.error(result["detail"])

    if not ctx.is_original():
        st.markdown("---")
        reset_col, note_col = st.columns([1, 2])
        if reset_col.button("Reset to original project dataset", width="stretch",
                            key="fm_dash_reset"):
            ctx.reset()
            st.session_state["fm_dataset_message"] = True
            st.session_state["fm_dataset_detail"] = (
                "Dashboard restored to the original project datasets.")
            st.rerun()
        note_col.caption("Resetting clears applied uploads only. Stored files, "
                         "imported copies and project datasets are untouched.")
    st.caption("Each visualization states its source in its caption. Applied data "
               "is read from data/uploads/ and is never merged into data/processed/ "
               "or models/.")
