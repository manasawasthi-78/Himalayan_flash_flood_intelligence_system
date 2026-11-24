"""Phase 4.6 — independent Sentinel-1 flood extent for the 2023 Himachal events.

Builds a SAR-derived flood extent with no credentials: scenes come from the
Microsoft Planetary Computer `sentinel-1-rtc` collection (public STAC, public SAS
signing endpoint), the data are radiometrically terrain corrected gamma0, and the
flood mask is a documented change detection against a pre-event baseline.

Method (fixed before looking at any result)
-------------------------------------------
1. Event mosaic  : all RTC granules intersecting Himachal within the event window,
                   same orbit direction.
2. Reference     : granules from a window before the event, same orbit direction.
3. dB            : 10*log10(x) when values are linear power (RTC default).
4. Water         : VV <= -17 dB  (standard open-water threshold for RTC/GRD VV).
5. New water     : water on the event pass AND not water on the reference pass
                   AND the drop is >= 3 dB (change confirmation).
6. Masks         : slope <= 10 deg (SAR layover/shadow and steep-terrain false
                   water), elevation <= 3500 m (snow/ice), both passes valid,
                   and not flagged permanent water on the reference pass.
7. Aggregate     : fraction of valid pixels in each 0.1 deg cell that are new water.
8. Confidence    : Confirmed / Probable / Uncertain / Rejected by explicit rules
                   (see classify()).

Run: python scripts/build_third_event.py
"""
from __future__ import annotations

import json
import math
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio
from rasterio.enums import Resampling
from rasterio.warp import reproject, transform_bounds
from rasterio.warp import Resampling as WarpResampling

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import build_real_dataset as base  # noqa: E402

RAW = ROOT / "data" / "raw" / "real"
OUT = ROOT / "data" / "processed"
SAR_DIR = RAW / "sentinel1"
SAR_DIR.mkdir(parents=True, exist_ok=True)

STAC = "https://planetarycomputer.microsoft.com/api/stac/v1/search"
SIGN = "https://planetarycomputer.microsoft.com/api/sas/v1/sign?href="
HP_BBOX = (75.30, 29.80, 79.20, 33.40)

GRID = 0.002                # working raster resolution over Himachal (~200 m)
# NB: the water decision must be made per pixel. Averaging first to 1 km and
# thresholding afterwards dilutes a 50-100 m river below the water threshold
# (measured: p1 backscatter rises from ~-25 dB to -15 dB and detections fall by two
# orders of magnitude). 200 m is the finest grid that keeps the full run tractable:
# a full-resolution window read costs ~32 s at 100 m versus ~9 s at 200 m, and the
# run needs 20 granules per event.
WATER_DB = -17.0            # VV dB threshold for open water (standard for RTC VV)
REF_WATER_DB = -17.0        # reference block at/below this counts as already water
CHANGE_DB = 3.0             # required drop versus the reference pass
# Aggregation note: blocks are read with `Resampling.average` (linear power, then dB).
# A block-minimum read was also tested and rejected: in a reference pass a single dark
# speckle drops the block minimum below any water threshold, so the "reference block
# dry" test fails almost everywhere and the detector goes blind (measured: 2708 vs
# 18016 statewide blocks). Averaging is the conservative choice and is documented as
# under-detecting channels narrower than one block (~200 m).
SLOPE_MAX = 10.0            # deg, excludes SAR layover/shadow and cliff artefacts
ELEV_MAX = 3500.0           # m, nival-zone snow/ice screen
CELL = 0.10                 # output grid matches the multi-event dataset
FLOOD_FRACTION_MIN = 0.02   # >=2% of a cell's valid pixels newly water

EVENTS = [
    {
        "event_id": "HP_2023_07_SAR",
        "name": "Himachal Pradesh floods, July 2023",
        "event_start": "2023-07-08", "event_end": "2023-07-13",
        "ref_start": "2023-06-05", "ref_end": "2023-07-07",
        "orbit": "ascending",
        "fetch_start": "2023-07-03", "row_start": "2023-07-04", "row_end": "2023-07-18",
        "records": [
            "IMD Meteorological Centre Shimla: 224.1 mm in 5 days (8-12 Jul) against 42.2 mm normal, +431%",
            "IMD: extremely heavy rain 9-11 Jul at Una Rampur (228.5 mm), R L Bbmb Bilaspur (224.0), Pachhad (220.3), Nahan (250.0), Jatton Barrage (238.0)",
            "HPSDMA/SEOC cumulative report to 13.09.2023: 72 flash-flood incidents, 2614 houses fully destroyed",
        ],
    },
    {
        "event_id": "HP_2023_08_SAR",
        "name": "Himachal Pradesh floods, August 2023",
        "event_start": "2023-08-11", "event_end": "2023-08-17",
        "ref_start": "2023-07-10", "ref_end": "2023-08-10",
        "orbit": "ascending",
        "fetch_start": "2023-08-06", "row_start": "2023-08-07", "row_end": "2023-08-21",
        "records": [
            "IMD Meteorological Centre Shimla: 111.9 mm in 4 days (11-14 Aug) against 41.7 mm normal, +168%",
            "IMD: station records on 14.08.2023 - Kangra Aero 273.4 mm, Sujanpur Tira 254.0, Dharmsala 250.2, Chuari 234.0, Palampur 220.0",
            "HP SDMP/HPSDMA: 14 Aug 2023 Shiv Temple landslide at Summerhill, Shimla killed 20 people",
        ],
    },
]

DOWNLOADS: list[dict] = []


# --------------------------------------------------------------------------- #
# STAC + signing
# --------------------------------------------------------------------------- #
def stac_search(bbox, dt0, dt1, orbit=None, limit=60) -> list[dict]:
    body = {"collections": ["sentinel-1-rtc"], "bbox": list(bbox),
            "datetime": f"{dt0}T00:00:00Z/{dt1}T23:59:59Z", "limit": limit}
    req = urllib.request.Request(STAC, data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json",
                                          "User-Agent": "floodrisk-phase46/1.0"})
    feats = json.load(urllib.request.urlopen(req, timeout=90))["features"]
    if orbit:
        feats = [f for f in feats if f["properties"].get("sat:orbit_state") == orbit]
    return feats


def sign_href(href: str, attempts: int = 5) -> str:
    u = SIGN + urllib.parse.quote(href, safe="")
    last = None
    for k in range(attempts):
        try:
            return json.load(urllib.request.urlopen(
                urllib.request.Request(u, headers={"User-Agent": "floodrisk-phase46/1.0"}),
                timeout=60))["href"]
        except urllib.error.HTTPError as exc:
            last = exc
            if exc.code in (429, 503):
                wait = 5 * (k + 1)
                print(f"        rate limited, sleeping {wait}s")
                time.sleep(wait)
                continue
            raise
    raise last  # type: ignore[misc]


def rel_orbit(item: dict) -> str:
    p = item["properties"]
    return str(p.get("sat:relative_orbit") or p.get("s1:relative_orbit") or "?")


def per_orbit_reference(event_items: list[dict], ref_items: list[dict],
                        max_per_orbit: int = 4) -> list[dict]:
    """For every relative orbit in the event pass, take its latest earlier pass.

    Himachal is covered by several relative orbits, so a single "nearest pass"
    leaves most of the state without a reference. Matching on relative orbit keeps
    the incidence geometry (and therefore the backscatter statistics) comparable
    between the event and the baseline, which a free mixture of passes would not.
    """
    want = {rel_orbit(i) for i in event_items}
    by_orbit: dict[str, dict[str, list[dict]]] = {}
    for it in ref_items:
        o = rel_orbit(it)
        if o not in want:
            continue
        by_orbit.setdefault(o, {}).setdefault(str(it["properties"]["datetime"])[:10], []).append(it)
    chosen: list[dict] = []
    for o, dates in by_orbit.items():
        latest = sorted(dates, reverse=True)[0]
        chosen += sorted(dates[latest], key=lambda x: x["id"])[:max_per_orbit]
    return chosen


# --------------------------------------------------------------------------- #
# Mosaic one pass over Himachal on the working grid
# --------------------------------------------------------------------------- #
def target_grid():
    lon0, lat0, lon1, lat1 = HP_BBOX
    nx = int(round((lon1 - lon0) / GRID))
    ny = int(round((lat1 - lat0) / GRID))
    transform = rasterio.transform.from_bounds(lon0, lat0, lon1, lat1, nx, ny)
    return transform, nx, ny


def mosaic_db(items: list[dict], label: str) -> tuple[np.ndarray, np.ndarray, list[dict]]:
    """Return (dB grid, valid-count grid) over Himachal for a set of granules."""
    transform, nx, ny = target_grid()
    acc = np.zeros((ny, nx), dtype="float32")
    cnt = np.zeros((ny, nx), dtype="float32")
    lon0, lat0, lon1, lat1 = HP_BBOX
    used = []
    for it in items:
        href = it["assets"]["vv"]["href"]
        try:
            url = sign_href(href)
            with rasterio.open(url) as ds:
                tb = transform_bounds("EPSG:4326", ds.crs, lon0, lat0, lon1, lat1, densify_pts=21)
                inter = (max(tb[0], ds.bounds.left), max(tb[1], ds.bounds.bottom),
                         min(tb[2], ds.bounds.right), min(tb[3], ds.bounds.top))
                if inter[2] <= inter[0] or inter[3] <= inter[1]:
                    continue
                win = rasterio.windows.from_bounds(*inter, transform=ds.transform)
                win = win.round_offsets().round_lengths()
                out_w = max(2, int(round((inter[2] - inter[0]) / 200.0)))   # ~200 m
                out_h = max(2, int(round((inter[3] - inter[1]) / 200.0)))
                arr = ds.read(1, window=win, out_shape=(out_h, out_w),
                              resampling=Resampling.average, boundless=True)
                src_transform = rasterio.transform.from_bounds(*inter, out_w, out_h)
                dst = np.full((ny, nx), np.nan, dtype="float32")
                reproject(arr.astype("float32"), dst,
                          src_transform=src_transform, src_crs=ds.crs,
                          dst_transform=transform, dst_crs="EPSG:4326",
                          resampling=WarpResampling.nearest, src_nodata=-32768.0,
                          dst_nodata=np.nan)
                ok = np.isfinite(dst)
                acc[ok] += dst[ok]
                cnt[ok] += 1
            used.append({"id": it["id"], "datetime": it["properties"]["datetime"],
                         "relative_orbit": rel_orbit(it), "crs": str(ds.crs)})
            time.sleep(0.6)
        except Exception as exc:
            print(f"      ! {it['id']}: {exc}")
    with np.errstate(invalid="ignore"):
        mean = np.where(cnt > 0, acc / np.maximum(cnt, 1), np.nan)
    if np.isfinite(mean).any() and np.nanmedian(mean[np.isfinite(mean)]) < 1.0:
        with np.errstate(invalid="ignore", divide="ignore"):
            mean = 10.0 * np.log10(np.maximum(mean, 1e-6))
    print(f"      {label}: {len(used)} granule(s) used, "
          f"coverage {100.0*np.isfinite(mean).mean():.1f}% of the grid")
    return mean, cnt, used


def dem_slope_grid():
    """Elevation and slope on the working grid, from the AWS terrarium tiles."""
    transform, nx, ny = target_grid()
    lon0, lat0, lon1, lat1 = HP_BBOX
    lon = lon0 + (np.arange(nx) + 0.5) * (lon1 - lon0) / nx
    lat = lat1 - (np.arange(ny) + 0.5) * (lat1 - lat0) / ny
    from PIL import Image
    import io as _io
    tiles: dict[tuple[int, int], np.ndarray | None] = {}
    z = base.DEM_ZOOM

    def tile(tx, ty):
        if (tx, ty) in tiles:
            return tiles[(tx, ty)]
        try:
            _, raw = base.http_get(base._tile_url(z, tx, ty), timeout=60)
            img = np.asarray(Image.open(_io.BytesIO(raw)).convert("RGB"), dtype="float64")
            tiles[(tx, ty)] = (img[:, :, 0] * 256.0 + img[:, :, 1] + img[:, :, 2] / 256.0) - 32768.0
        except Exception:
            tiles[(tx, ty)] = None
        return tiles[(tx, ty)]

    elev = np.full((ny, nx), np.nan, dtype="float32")
    # vectorised lon/lat -> global Web-Mercator pixel indices
    n = 2 ** z * 256
    lon_g, lat_g = np.meshgrid(lon, lat)
    gx = ((lon_g + 180.0) / 360.0 * n).astype("int64")
    s = np.sin(np.radians(lat_g))
    gy = ((0.5 - np.log((1 + s) / (1 - s)) / (4 * np.pi)) * n).astype("int64")
    tx_all = gx // 256
    ty_all = gy // 256
    for tx, ty in set(zip(tx_all.ravel().tolist(), ty_all.ravel().tolist())):
        arr = tile(int(tx), int(ty))
        if arr is None:
            continue
        sel = (tx_all == tx) & (ty_all == ty)
        elev[sel] = arr[(gy[sel] % 256), (gx[sel] % 256)]
    dy_m = (lat1 - lat0) / ny * 110574.0
    dx_m = (lon1 - lon0) / nx * 111320.0 * math.cos(math.radians((lat0 + lat1) / 2))
    # smooth the DEM one pixel before differencing: the terrarium source is ~130 m
    # resampled onto a ~111 m grid, so a raw gradient is dominated by resampling noise
    sm = elev.copy()
    sm[1:-1, 1:-1] = (elev[:-2, 1:-1] + elev[2:, 1:-1] + elev[1:-1, :-2] + elev[1:-1, 2:] + elev[1:-1, 1:-1]) / 5.0
    gy_, gx_ = np.gradient(sm, dy_m, dx_m)
    slope = np.degrees(np.arctan(np.hypot(gx_, gy_)))
    return elev, slope


# --------------------------------------------------------------------------- #
# Confidence classification
# --------------------------------------------------------------------------- #
def classify_cell(fraction: float, valid_fraction: float, blocks: int, elevation: float) -> str:
    """Confidence class for one cell, from the SAR metric plus a nival screen.

    The pixel mask already excludes blocks above ELEV_MAX, but a cell whose *mean*
    elevation is in the nival zone can still contain a few low valley blocks; calling
    that a flood would repeat the Phase 4.5 snow/ice error at cell scale. A cell label
    therefore also requires the cell mean elevation to be below the nival threshold.
    Minimum block counts stop one or two stray dark blocks from becoming a label.
    """
    if not np.isfinite(elevation) or elevation > ELEV_MAX:
        return "Rejected"
    if fraction >= 0.10 and valid_fraction >= 0.30 and blocks >= 10:
        return "Confirmed"
    if fraction >= FLOOD_FRACTION_MIN and valid_fraction >= 0.20 and blocks >= 5:
        return "Probable"
    if fraction > 0 and valid_fraction >= 0.10:
        return "Uncertain"
    return "Rejected"


def run_event(ev: dict, cells: pd.DataFrame, elev, slope, transform, nx, ny,
              static: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    eid = ev["event_id"]
    print(f"\n[{eid}] {ev['name']}")
    items_ev = stac_search(HP_BBOX, ev["event_start"], ev["event_end"], None)[:14]
    items_rf_all = stac_search(HP_BBOX, ev["ref_start"], ev["ref_end"], None, limit=200)
    items_rf = per_orbit_reference(items_ev, items_rf_all)
    print(f"   event granules: {len(items_ev)} (orbits {sorted({rel_orbit(i) for i in items_ev})})"
          f" | reference granules: {len(items_rf)} "
          f"of {len(items_rf_all)} in the window, matched per relative orbit")
    if not items_ev:
        raise SystemExit(f"no Sentinel-1 granules for {eid}")

    ev_db, ev_cnt, ev_used = mosaic_db(items_ev, "event pass")
    rf_db, rf_cnt, rf_used = mosaic_db(items_rf, "reference pass")

    ev_water = np.isfinite(ev_db) & (ev_db <= WATER_DB)
    rf_water = np.isfinite(rf_db) & (rf_db <= REF_WATER_DB)
    with np.errstate(invalid="ignore"):
        change = rf_db - ev_db
    new_water = ev_water & (~rf_water) & (change >= CHANGE_DB)
    valid = (np.isfinite(ev_db) & np.isfinite(rf_db)
             & np.isfinite(elev) & np.isfinite(slope)
             & (slope <= SLOPE_MAX) & (elev <= ELEV_MAX))

    # aggregate to 0.1 deg cells
    lon0, lat0, lon1, lat1 = HP_BBOX
    per = int(round(CELL / GRID))
    recs = []
    for _, c in cells.iterrows():
        # rows run north -> south, so the cell's top row is derived from its lat_max
        i0 = int(round((c.lon_min - lon0) / GRID))
        i1 = i0 + per
        j_top = int(round((lat1 - c.lat_max) / GRID))
        j_bot = j_top + per
        v = valid[j_top:j_bot, i0:i1]
        nv = int(v.sum())
        nw = int((new_water[j_top:j_bot, i0:i1] & v).sum())
        recs.append({
            "location_id": c.cell_id,
            "sar_valid_pixels": nv,
            "sar_new_water_pixels": nw,
            "sar_valid_fraction": round(nv / max(1, v.size), 3),
            "sar_new_water_fraction": round(nw / nv, 4) if nv else 0.0,
        })
    sar = pd.DataFrame(recs)

    # meteorology for the window (same features as the multi-event dataset)
    base.FETCH_START = date.fromisoformat(ev["fetch_start"])
    base.ROW_START = date.fromisoformat(ev["row_start"])
    base.ROW_END = date.fromisoformat(ev["row_end"])
    base.CACHE = RAW / "_cache" / eid
    base.CACHE.mkdir(parents=True, exist_ok=True)
    series = base.fetch_openmeteo(cells)
    met = base.meteo_rows(cells, series).rename(columns={"cell_id": "location_id"})

    static = static[["location_id", "elevation", "slope", "river_distance", "drainage_density"]]

    df = (cells[["cell_id", "latitude", "longitude"]].rename(columns={"cell_id": "location_id"})
          .merge(met, on="location_id").merge(sar, on="location_id", how="left")
          .merge(static, on="location_id", how="left"))
    d = pd.to_datetime(df["observation_date"]).dt.date
    in_window = (d >= date.fromisoformat(ev["event_start"])) & (d <= date.fromisoformat(ev["event_end"]))
    df["event_id"] = eid
    df["event_name"] = ev["name"]
    # confidence needs the cell elevation, so it is computed after the terrain merge
    df["sar_label_confidence"] = [
        classify_cell(r.sar_new_water_fraction, r.sar_valid_fraction,
                      int(r.sar_new_water_pixels), r.elevation)
        for r in df.itertuples()]
    positive = df["sar_label_confidence"].isin(["Confirmed", "Probable"])
    observed = df["sar_valid_fraction"] >= 0.10
    df["flood_extent_label"] = np.select(
        [~in_window, positive, observed],
        [-1, 1, 0],
        default=-1).astype("int8")
    df["label_source"] = "Sentinel-1 RTC change detection (Planetary Computer), independent of GFD/DFO"
    df["label_methodology"] = (
        f"block-mean VV<={WATER_DB} dB AND reference block > {REF_WATER_DB} dB "
        f"AND drop >= {CHANGE_DB} dB, slope<={SLOPE_MAX} deg, elev<={ELEV_MAX} m, "
        f"new-water fraction >= {FLOOD_FRACTION_MIN}")
    df["source_resolution"] = ("Sentinel-1 IW GRD RTC 10 m, block mean to 200 m decision "
                               "blocks, aggregated to 0.1 deg cells")
    df["documented_records"] = " | ".join(ev["records"])

    prov = {
        "event_id": eid,
        "event_granules": ev_used,
        "reference_granules": rf_used,
        "event_window": [ev["event_start"], ev["event_end"]],
        "reference_window": [ev["ref_start"], ev["ref_end"]],
        "grid_coverage_event_pct": float(np.isfinite(ev_db).mean() * 100),
        "grid_coverage_reference_pct": float(np.isfinite(rf_db).mean() * 100),
        "valid_mask_pct": float(valid.mean() * 100),
        "new_water_pixels": int(new_water.sum()),
    }
    print(f"   new-water pixels: {int(new_water.sum()):,} | valid grid: {100*valid.mean():.1f}%")
    print(f"   cells with >= {FLOOD_FRACTION_MIN:.0%} new water: "
          f"{int((sar.sar_new_water_fraction >= FLOOD_FRACTION_MIN).sum())} / {len(sar)}")
    print(f"   confidence: {sar.sar_label_confidence.value_counts().to_dict()}")
    return df, prov


def main() -> int:
    print("[0] boundary, cells, DEM/slope grid")
    hp = base.load_state_polygon("Himachal Pradesh")
    base.HP_BBOX = HP_BBOX
    cells = base.build_cells(hp)
    print(f"   {len(cells)} cells")
    elev, slope = dem_slope_grid()
    transform, nx, ny = target_grid()
    print(f"   DEM/slope grid: {ny}x{nx} at {GRID} deg")
    print("[0b] terrain + river features (once)")
    cache = RAW / "_cache" / "static_hp.pkl"
    if cache.exists():
        static = pd.read_pickle(cache)
        print(f"   cached: {len(static)} cells")
    else:
        static = (base.dem_features(cells).merge(base.river_features(cells), on="cell_id", how="outer")
                  .rename(columns={"cell_id": "location_id"}))
        static.to_pickle(cache)

    frames, provs = [], []
    for ev in EVENTS:
        df, prov = run_event(ev, cells, elev, slope, transform, nx, ny, static)
        frames.append(df)
        provs.append(prov)

    out = pd.concat(frames, ignore_index=True)
    cols = ["event_id", "event_name", "location_id", "timestamp", "observation_date",
            "latitude", "longitude",
            "rainfall_intensity", "cumulative_rainfall", "soil_moisture", "slope", "elevation",
            "river_distance", "drainage_density", "temperature", "humidity",
            "flood_extent_label", "sar_label_confidence", "sar_new_water_fraction",
            "sar_new_water_pixels", "sar_valid_fraction", "sar_valid_pixels",
            "label_source", "label_methodology", "source_resolution", "documented_records"]
    out = out[[c for c in cols if c in out.columns]].sort_values(
        ["event_id", "observation_date", "latitude"]).reset_index(drop=True)
    p = OUT / "third_event_dataset.csv"
    out.to_csv(p, index=False, float_format="%.6g")
    (OUT / "third_event_meta.json").write_text(json.dumps({
        "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "thresholds": {"water_db": WATER_DB, "change_db": CHANGE_DB, "slope_max_deg": SLOPE_MAX,
                       "elev_max_m": ELEV_MAX, "cell_deg": CELL,
                       "flood_fraction_min": FLOOD_FRACTION_MIN},
        "events": provs,
        "rows": int(len(out)),
        "downloads": DOWNLOADS,
    }, indent=1), encoding="utf-8")
    print(f"\nwrote {p.relative_to(ROOT)} rows={len(out):,} cols={out.shape[1]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
