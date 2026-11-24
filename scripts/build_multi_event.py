"""Phase 4.5 — multi-event real dataset builder.

Assembles a multi-event table from Global Flood Database archives that genuinely
overlap a documented Himalayan flood window, applies separate raw / verified
labels with explicit snow-ice and cloud flags, and prepares leave-one-event-out,
leave-one-location-out and temporal splits.

Nothing is invented. An event is included only if a GFD archive exists whose date
span overlaps the documented event window AND whose bundled metadata places it in
the study region. Events with documentation but no satellite extent are recorded
in the reports as unlabelled, never as negatives.

Run: python scripts/build_multi_event.py
"""
from __future__ import annotations

import json
import math
import sys
import time
import urllib.request
import zipfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import build_real_dataset as base  # noqa: E402  (reuses verified acquisition helpers)

RAW = ROOT / "data" / "raw" / "real"
OUT = ROOT / "data" / "processed"
REPORTS = ROOT / "reports"
REGISTRY = RAW / "multi_event_registry.json"

NIVAL_M = 3500.0        # snow/ice contamination proxy threshold (documented assumption)
CLEAR_MIN = 60.0        # minimum % clear views for a cell's label to count as verified
MIN_PIXELS = 2          # one MODIS pixel is not enough to call a cell flooded

MEDIA = "https://storage.googleapis.com/gfd_v1_4/"


# --------------------------------------------------------------------------- #
# Event registry
# --------------------------------------------------------------------------- #
def load_registry() -> list[dict]:
    if not REGISTRY.exists():
        raise SystemExit(f"missing event registry: {REGISTRY}")
    return json.loads(REGISTRY.read_text(encoding="utf-8"))["events"]


def download_archive(archive: str) -> Path:
    path = RAW / "gfd" / archive
    if path.exists() and path.stat().st_size > 1_000_000:
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    url = MEDIA + archive
    req = urllib.request.Request(url, headers={"User-Agent": "floodrisk-phase45/1.0"})
    with urllib.request.urlopen(req, timeout=300) as r, open(path, "wb") as f:
        f.write(r.read())
    return path


def extract_archive(zpath: Path) -> tuple[Path, dict]:
    out = zpath.with_suffix("")
    out.mkdir(exist_ok=True)
    with zipfile.ZipFile(zpath) as z:
        z.extractall(out)
    tif = next(p for p in out.glob("*.tif"))
    props = json.loads(next(out.glob("*properties.json")).read_text(encoding="utf-8"))
    return tif, props


# --------------------------------------------------------------------------- #
# Labels from one GFD archive
# --------------------------------------------------------------------------- #
def gfd_cell_labels(tif: Path, cells: pd.DataFrame) -> pd.DataFrame:
    import rasterio
    from rasterio.windows import from_bounds

    recs = []
    with rasterio.open(tif) as ds:
        for _, c in cells.iterrows():
            win = from_bounds(c.lon_min, c.lat_min, c.lon_max, c.lat_max, ds.transform)
            win = win.round_offsets().round_lengths()
            arr = ds.read([1, 4, 5], window=win, boundless=True, fill_value=0).astype("float32")
            flooded, clear_perc, perm = arr
            valid = np.isfinite(flooded)
            n_valid = int(valid.sum())
            n_flood = int(np.nansum(flooded == 1))
            n_new = int(np.nansum((flooded == 1) & (perm != 1)))
            clear = float(np.nanmedian(clear_perc)) if n_valid else float("nan")
            recs.append({
                "location_id": c.cell_id,
                "gfd_pixels_valid": n_valid,
                "gfd_pixels_flooded": n_flood,
                "gfd_pixels_flooded_new": n_new,
                "gfd_flood_fraction": round(n_flood / n_valid, 6) if n_valid else float("nan"),
                "gfd_clear_perc": round(clear * 100.0, 1) if math.isfinite(clear) else float("nan"),
            })
    return pd.DataFrame(recs)


# --------------------------------------------------------------------------- #
# Build
# --------------------------------------------------------------------------- #
def main() -> int:
    events = load_registry()
    print(f"events in registry: {len(events)}")

    # --- cells: union of the states these events touch --------------------- #
    state_polys = {}
    for st in sorted({e["state"] for e in events}):
        state_polys[st] = base.load_state_polygon(st)
    print("states:", list(state_polys))

    frames = []
    per_event = []
    static_cache: dict[str, pd.DataFrame] = {}

    for ev in events:
        eid = ev["event_id"]
        print(f"\n[{eid}] {ev['name']}")
        polys = state_polys[ev["state"]]
        base.HP_BBOX = ev["bbox"]
        cells = base.build_cells(polys)
        cells = cells[cells.latitude.between(ev["bbox"][1], ev["bbox"][3]) &
                      cells.longitude.between(ev["bbox"][0], ev["bbox"][2])].reset_index(drop=True)
        print(f"   cells: {len(cells)}")

        # static terrain + rivers, computed once per state region
        key = ev["state"]
        if key not in static_cache:
            print("   terrain + rivers (once per state)")
            dem = base.dem_features(cells)
            riv = base.river_features(cells)
            static_cache[key] = (dem.merge(riv, on="cell_id", how="outer")
                                 .rename(columns={"cell_id": "location_id"}))
        static = static_cache[key][static_cache[key].location_id.isin(cells.cell_id)]

        # satellite labels
        zpath = download_archive(ev["archive"])
        base.record_download(eid, "flood extent labels", zpath, MEDIA + ev["archive"],
                             {"gfd_event_id": ev["gfd_id"]})
        tif, props = extract_archive(zpath)
        labels = gfd_cell_labels(tif, cells)

        # meteorology for this event's window
        base.FETCH_START = date.fromisoformat(ev["fetch_start"])
        base.ROW_START = date.fromisoformat(ev["row_start"])
        base.ROW_END = date.fromisoformat(ev["row_end"])
        base.CACHE = RAW / ev.get("cache_dir", f"_cache/{eid}")
        base.CACHE.mkdir(parents=True, exist_ok=True)
        series = base.fetch_openmeteo(cells)
        met = base.meteo_rows(cells, series)

        df = (cells[["cell_id", "latitude", "longitude"]]
              .rename(columns={"cell_id": "location_id"})
              .merge(met.rename(columns={"cell_id": "location_id"}), on="location_id")
              .merge(labels, on="location_id", how="left")
              .merge(static, on="location_id", how="left"))

        d = pd.to_datetime(df["observation_date"]).dt.date
        w0, w1 = date.fromisoformat(ev["began"]), date.fromisoformat(ev["ended"])
        in_window = (d >= w0) & (d <= w1)
        flooded = df["gfd_pixels_flooded"].fillna(0)

        df["raw_flood_label"] = (in_window & (flooded > 0)).astype("int8")
        df["snow_ice_flag"] = (df["elevation"] > NIVAL_M).astype("int8")
        df["cloud_contamination_flag"] = (df["gfd_clear_perc"] < CLEAR_MIN).astype("int8")
        df["verified_flood_label"] = (
            (df["raw_flood_label"] == 1)
            & (df["snow_ice_flag"] == 0)
            & (df["cloud_contamination_flag"] == 0)
            & (flooded >= MIN_PIXELS)
        ).astype("int8")
        df["label_confidence"] = np.select(
            [df["verified_flood_label"] == 1,
             df["raw_flood_label"] == 1,
             in_window],
            ["verified", "raw_only", "no_detection"],
            default="outside_event_window")
        df["label_status"] = np.select(
            [df["verified_flood_label"] == 1,
             df["raw_flood_label"] == 1,
             in_window],
            ["verified_flood", "unverified_water_detection",
             "no_flood_detected_in_event_window"],
            default="outside_event_window_no_catalogued_flood")

        df["event_id"] = eid
        df["event_name"] = ev["name"]
        df["state"] = ev["state"]
        df["source_dataset"] = f"GFD v1.4 event {ev['gfd_id']} ({ev['archive']})"
        df["source_resolution"] = "250 m MODIS composite, aggregated to 0.1 deg cells"
        df["label_methodology"] = (
            f"raw = any flooded pixel inside {ev['began']}..{ev['ended']}; "
            f"verified = raw AND elevation<={NIVAL_M:.0f} m AND clear_perc>={CLEAR_MIN:.0f}% "
            f"AND flooded_pixels>={MIN_PIXELS}")
        df["rainfall_source"] = "ERA5-Land hourly precipitation (Open-Meteo archive API)"
        df["terrain_source"] = "AWS Terrain Tiles (SRTM-derived), z10"
        df["river_source"] = "HydroSHEDS HydroRIVERS v10 Asia"
        df["gfd_main_cause"] = props.get("dfo_main_cause")
        df["gfd_composite"] = props.get("composite_type")
        df["event_tier"] = ev.get("tier", "primary")
        df["event_composite_span_days"] = ev.get("composite_span_days", 0)
        df["event_caveat"] = ev.get("caveat") or ""

        frames.append(df)
        per_event.append({
            "event_id": eid, "name": ev["name"], "state": ev["state"],
            "began": ev["began"], "ended": ev["ended"],
            "gfd_id": ev["gfd_id"], "archive": ev["archive"],
            "rows": int(len(df)),
            "cells": int(df.location_id.nunique()),
            "raw_positive_rows": int(df.raw_flood_label.sum()),
            "verified_positive_rows": int(df.verified_flood_label.sum()),
            "raw_positive_cells": int(df.loc[df.raw_flood_label == 1, "location_id"].nunique()),
            "verified_positive_cells": int(df.loc[df.verified_flood_label == 1, "location_id"].nunique()),
            "rain_max_24h_mm": float(df.cumulative_rainfall.max()),
            "dead_dfo": props.get("dfo_dead"),
            "displaced_dfo": props.get("dfo_displaced"),
            "main_cause": props.get("dfo_main_cause"),
            "composite": props.get("composite_type"),
        })
        print(f"   raw +{int(df.raw_flood_label.sum())}  verified +{int(df.verified_flood_label.sum())}")

    allrows = pd.concat(frames, ignore_index=True)
    cols = [
        "event_id", "event_name", "location_id", "timestamp", "observation_date",
        "latitude", "longitude", "state",
        "rainfall_intensity", "cumulative_rainfall", "soil_moisture", "slope", "elevation",
        "river_distance", "drainage_density", "temperature", "humidity",
        "raw_flood_label", "verified_flood_label", "label_confidence", "label_status",
        "snow_ice_flag", "cloud_contamination_flag",
        "gfd_pixels_flooded", "gfd_pixels_flooded_new", "gfd_flood_fraction", "gfd_clear_perc",
        "source_dataset", "source_resolution", "label_methodology",
        "event_tier", "event_composite_span_days", "event_caveat",
        "rainfall_source", "terrain_source", "river_source", "gfd_main_cause", "gfd_composite",
    ]
    allrows = allrows[[c for c in cols if c in allrows.columns]].sort_values(
        ["event_id", "observation_date", "latitude", "longitude"]).reset_index(drop=True)
    out_csv = OUT / "multi_event_dataset.csv"
    allrows.to_csv(out_csv, index=False, float_format="%.6g")
    print(f"\nwrote {out_csv.relative_to(ROOT)} rows={len(allrows):,} cols={allrows.shape[1]}")

    (OUT / "multi_event_summary.json").write_text(json.dumps({
        "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "events": per_event,
        "rows": int(len(allrows)),
        "downloads": base.DOWNLOADS,
    }, indent=1), encoding="utf-8")

    write_splits(allrows, per_event)
    return 0


def write_splits(df: pd.DataFrame, per_event: list[dict]) -> None:
    events = sorted(df.event_id.unique())
    locs = df.location_id.nunique()
    cfg = {
        "generated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "dataset": "data/processed/multi_event_dataset.csv",
        "rows": int(len(df)),
        "events": events,
        "locations": int(locs),
        "leave_one_event_out": {
            "applicable": len(events) >= 2,
            "group_column": "event_id",
            "folds": [{"test_event": e, "holdout": [e]} for e in events],
            "why": ("each flood is entirely absent from training in its fold, so the model is "
                    "always scored on a flood it has never seen"),
        },
        "leave_one_location_out": {
            "applicable": True,
            "group_column": "location_id",
            "folds": int(min(5, locs)),
            "why": "no grid cell appears in both train and test",
        },
        "temporal": {
            "applicable": len(events) >= 2,
            "cutoffs": [
                {"train_before": e["began"], "test_event": e["event_id"]}
                for e in sorted(per_event, key=lambda x: x["began"])[1:]
            ],
            "why": ("a chronological split needs two or more floods separated in time; with "
                    "fewer, the fold would test on the same flood it trained on"),
        },
        "warning": ("no model was trained in Phase 4.5; these are configurations only"),
    }
    (OUT / "multi_event_splits.json").write_text(json.dumps(cfg, indent=1), encoding="utf-8")
    print(f"wrote data/processed/multi_event_splits.json ({len(events)} events)")


if __name__ == "__main__":
    raise SystemExit(main())
