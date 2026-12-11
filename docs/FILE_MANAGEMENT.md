# Data & File Management

The dashboard's **Data & File Management** page is an all-in-one upload, preview,
organisation and validated-import centre. It lives in `app/file_manager.py` and is
mounted from `app/streamlit_app.py` (top navigation, sidebar **File Management**, and
the *Additional intelligence modules* selector).

Uploaded files are **unverified evidence**. They are deliberately kept apart from the
project's verified datasets (GFD/DFO, Sentinel-1 RTC, ERA5-Land, SRTM, HydroRIVERS) and
can never silently become the training data.

## Storage layout

```text
data/uploads/
├── registry.json          # metadata index (id, name, category, size, SHA-256, ...)
├── files/<category>/      # original bytes, exactly as uploaded
├── imported/              # validated CSV copies for the analysis workspace
└── README.md
```

`data/uploads/files/`, `data/uploads/imported/` and `registry.json` are git-ignored:
they are machine-local evidence, not redistributable project data.

## Uploading

1. Open **Data & File Management → Upload**.
2. Choose a category and optionally type a description. Both are stored with every
   file in that batch.
3. Drag files onto the drop zone (or click to browse). Multiple files are supported.
4. Press **Validate and store uploads**.

Each file is checked in this order:

| Step | What happens |
| --- | --- |
| Extension | Must be in the allow-list below |
| Size | 200 MB per file, 800 MB per batch |
| Content | Magic bytes / parse check (a renamed `.exe` is rejected) |
| Name | Sanitised to a basename; directories, control characters and reserved Windows names removed |
| Duplicate | Identical SHA-256 content is rejected, never stored twice |
| Collision | A different file with the same name is stored as `name_2.ext`; nothing is overwritten |
| Write | Exclusive create (`xb`); registry updated atomically via temp file + replace |

Progress is shown per file and the result table reports `stored`, `duplicate`,
`skipped` or `rejected` with the reason.

### Supported formats

| Format | Extensions | Preview |
| --- | --- | --- |
| CSV | `.csv` | Interactive table, columns, rows, missing values |
| Excel | `.xls`, `.xlsx` | Worksheet picker, table, columns, rows, missing values |
| PDF | `.pdf` | Extracted text (first 20 pages, text layer only) |
| Word | `.docx` | Paragraphs and tables as readable text |
| Word (legacy) | `.doc` | Stored unchanged; preview unavailable (convert to `.docx`) |
| Text | `.txt`, `.md` | Readable text |
| JSON | `.json` | Formatted JSON plus key summary |
| ZIP | `.zip` | Entry listing only; never extracted |
| GeoJSON | `.geojson` | Feature map (points, lines, polygons) plus geometry summary |
| GeoTIFF | `.tif`, `.tiff` | Raster metadata, band-1 preview, WGS84 footprint map |
| Images | `.png`, `.jpg`, `.jpeg` | Inline image with dimensions and mode |
| Parquet | `.parquet` | Interactive table with column summary |

## Previewing and managing

The **Library & preview** tab shows the file table (name, format, category, size,
upload date, status, description), full-text search, category and format filters, and
per-category storage statistics. Selecting a file reveals its SHA-256, id, category and
description, a download button for the original bytes, the format-specific preview, and
a delete control.

Deleting removes the stored original and any validated import copy. It never touches
`data/processed/` or `models/`.

## Organising

Nine categories are available: Flood Datasets, Satellite Data, Terrain & Elevation,
Rainfall Data, River & Geographic Data, Research Papers, Reports, Model Files,
Other Files. The registry keeps the category and description so the library can be
filtered and audited later.

## Importing into the analysis workflow

Only CSV and Excel files are eligible. **Import to analysis** runs a read-only schema
validation against `floodrisk.config`:

- the 13 numeric modelling features plus `land_cover` must be present;
- duplicate column names are rejected;
- numeric columns must parse (≤ 50 % non-numeric/missing);
- value ranges are compared with `PHYSICAL_BOUNDS` (warnings);
- columns more than 40 % empty, unknown land-cover labels and constant columns are
  reported as warnings;
- the target column `flood_within_window` is reported but not required.

A file with no failing check is *valid*. The user must then tick an explicit
confirmation checkbox before **Import validated copy** writes
`data/uploads/imported/<name>.validated.csv`. The registry entry records rows, columns,
SHA-256, timestamp, the read-out of the Phase 4.7 gate and
`training_permitted: false`.

The import is **blocked in code**, not just in the UI:

- `import_analysis_dataset(..., confirmed=False)` returns `blocked`;
- invalid schemas return `rejected`;
- nothing writes to `data/processed/` or `models/`;
- `training_gate()` reads `reports/DATASET_READINESS_REPORT.md` and fails closed to
  **NO-GO** if the report is missing or unparseable. The current decision is NO-GO, so
  no uploaded file can enable training.

The active training table and its size, modification time and SHA-256 are displayed on
the import tab so a user can see it is unchanged.

## Security and reliability

- Extension allow-list **and** content-signature validation.
- Filename sanitisation: basename only, Unicode normalised, control characters
  stripped, Windows reserved device names prefixed, length capped.
- Path traversal blocked twice: names are reduced to a basename, and every resolved
  path must remain inside `data/uploads/`.
- ZIP safety: entries with absolute paths, `..` traversal, symlinks or encryption are
  flagged; archives over 5,000 entries or 2 GB uncompressed are flagged as possible zip
  bombs. Archives are only opened with `zipfile` in memory — never extracted.
- Corrupt or unsupported files return a structured preview error instead of raising.
- Registry writes are atomic and guarded by a lock; a failed write rolls back the new
  file.
- `integrity_check()` reports missing files, orphan files and paths outside the root.
- Local absolute paths are not shown in the UI; relative paths under `data/uploads/`
  are used instead.

## Reproducing the tests

```powershell
& '.\\.venv\\Scripts\\python.exe' scripts/test_file_manager.py
& '.\\.venv\\Scripts\\python.exe' scripts/test_navigation.py
```

`scripts/test_file_manager.py` points `FLOODRISK_UPLOADS_DIR` at a temporary directory,
so it never touches real uploads. It covers single and multi-file uploads, every
supported format, previews, duplicates, corrupted and invalid files, path traversal,
zip safety, deletion, cross-process persistence and the import gate.
