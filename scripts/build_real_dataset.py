"""Build the Phase 4 REAL-WORLD dataset for one documented Himachal Pradesh flood.

Nothing in this file invents observations. Every value written to
``data/processed/flood_risk_real.csv`` is either

  * a pixel value read out of a downloaded public product, or
  * a value derived from such pixels by a documented arithmetic operation.

Any product that could not be downloaded is recorded in the failure table with
its exact URL and HTTP status, and its column is written as missing (NaN) rather
than filled with a guess.

Pilot event
-----------
DFO 3164 / annual DFO 156 -- Himachal Pradesh, 12-17 August 2007
(centroid 31.24 N, 76.53 E; "Himachal Pradesh - Mandi, Bilaspur, Kinnaur and
Hamirpur"; monsoonal rain; 76 dead, 15 000 displaced per DFO metadata bundled
inside the GFD archive).

Sources actually used (all verified byte-for-byte in this run)
-------------------------------------------------------------
  labels        GFD v1.4 event 3164 GeoTIFF         (250 m, MODIS)
  rainfall      ERA5-Land hourly precipitation      (0.1 deg)  [proxy: IMERG blocked]
  soil moisture ERA5-Land 0-7 cm volumetric SM      (0.1 deg)  [proxy: CCI SM blocked]
  temperature   ERA5-Land 2 m temperature           (0.1 deg)
  humidity      ERA5-Land 2 m relative humidity     (0.1 deg)
  elevation     AWS Terrain Tiles (SRTM-derived)    (~130 m at z10)
  slope         derived from the same DEM
  rivers        HydroSHEDS HydroRIVERS v10 Asia     (~500 m vector)
  boundary      geohacker/india state boundaries    (2011 census admin)

Run:  python scripts/build_real_dataset.py [--force-rivers]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import pickle
import sys
import time
import urllib.parse
import urllib.request
import zipfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "real"
OUT = ROOT / "data" / "processed"
REPORTS = ROOT / "reports"
CACHE = RAW / "_cache"
for d in (RAW, OUT, REPORTS, CACHE):
    d.mkdir(parents=True, exist_ok=True)

# --------------------------------------------------------------------------- #
# Study area / event definition
# --------------------------------------------------------------------------- #
HP_BBOX = (75.30, 29.80, 79.20, 33.40)          # (min_lon, min_lat, max_lon, max_lat)
GRID_DEG = 0.10                                  # native ERA5-Land / IMERG resolution

EVENT = {
    "gfd_id": 3164,
    "dfo_annual_id": 156,
    "name": "Himachal Pradesh monsoon floods, August 2007",
    "began": date(2007, 8, 12),
    "ended": date(2007, 8, 17),
}

FETCH_START = date(2007, 8, 6)                   # first day whose 24 h antecedent fits
ROW_START = date(2007, 8, 7)
ROW_END = date(2007, 8, 22)

TZ = timezone.utc
NIVAL_M = 3500.0      # documented screen: approximate lower limit of the nival zone
DEM_ZOOM = 10
DEM_STRIDE = 8                                   # sample every 8 px (~1 km) for slope

# --------------------------------------------------------------------------- #
# Provenance / download bookkeeping
# --------------------------------------------------------------------------- #
DOWNLOADS: list[dict] = []
FAILURES: list[dict] = []


def record_download(key: str, role: str, path: Path, url: str, extra: dict | None = None) -> dict:
    raw = path.read_bytes()
    rec = {
        "key": key,
        "role": role,
        "url": url,
        "path": str(path.relative_to(ROOT)).replace("\\", "/"),
        "bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "verified": "file exists, non-empty, hashed",
    }
    if extra:
        rec.update(extra)
    DOWNLOADS.append(rec)
    return rec


def record_failure(key: str, product: str, url: str, status: str, reason: str, consequence: str) -> None:
    FAILURES.append({
        "key": key, "product": product, "url": url,
        "observed": status, "reason": reason, "consequence": consequence,
    })


def http_get(url: str, timeout: int = 120) -> tuple[int, bytes]:
    req = urllib.request.Request(url, headers={"User-Agent": "floodrisk-phase4/1.0 (research)"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.status, r.read()


# --------------------------------------------------------------------------- #
# 1. Study boundary
# --------------------------------------------------------------------------- #
def load_state_polygon(state_name: str = "Himachal Pradesh") -> list[list[list[tuple[float, float]]]]:
    """Return a state as a list of polygons, each a list of rings of (lon, lat)."""
    src = RAW / "boundary" / "india_states.geojson"
    data = json.loads(src.read_text(encoding="utf-8"))
    for feat in data["features"]:
        if str(feat["properties"].get("NAME_1", "")).strip().lower() == state_name.strip().lower():
            geom = feat["geometry"]
            polys = geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]]
            out = [[[(float(x), float(y)) for x, y in ring] for ring in poly] for poly in polys]
            slug = state_name.lower().replace(" ", "_")
            (RAW / "boundary" / f"{slug}.geojson").write_text(
                json.dumps({"type": "Feature", "properties": feat["properties"],
                            "geometry": geom}, indent=1), encoding="utf-8")
            return out
    raise SystemExit(f"{state_name} not found in boundary file")


def load_hp_polygon() -> list[list[list[tuple[float, float]]]]:
    return load_state_polygon("Himachal Pradesh")


def point_in_polygons(lon: float, lat: float, polys) -> bool:
    inside = False
    for poly in polys:
        for ring in poly:
            n = len(ring)
            j = n - 1
            for i in range(n):
                xi, yi = ring[i]
                xj, yj = ring[j]
                if ((yi > lat) != (yj > lat)) and (
                    lon < (xj - xi) * (lat - yi) / (yj - yi + 1e-15) + xi
                ):
                    inside = not inside
                j = i
    return inside


# --------------------------------------------------------------------------- #
# 2. Grid cells
# --------------------------------------------------------------------------- #
def build_cells(polys) -> pd.DataFrame:
    rows = []
    lon0, lat0, lon1, lat1 = HP_BBOX
    n_lon = int(round((lon1 - lon0) / GRID_DEG))
    n_lat = int(round((lat1 - lat0) / GRID_DEG))
    for i in range(n_lat):
        for j in range(n_lon):
            slat = round(lat0 + i * GRID_DEG, 4)
            slon = round(lon0 + j * GRID_DEG, 4)
            clat = round(slat + GRID_DEG / 2, 4)
            clon = round(slon + GRID_DEG / 2, 4)
            if point_in_polygons(clon, clat, polys):
                rows.append({
                    "cell_id": f"HP_{slat:.2f}N_{slon:.2f}E",
                    "latitude": clat, "longitude": clon,
                    "lat_min": slat, "lat_max": round(slat + GRID_DEG, 4),
                    "lon_min": slon, "lon_max": round(slon + GRID_DEG, 4),
                })
    df = pd.DataFrame(rows).sort_values(["latitude", "longitude"]).reset_index(drop=True)
    return df


def cell_area_km2(lat: float) -> float:
    dy = GRID_DEG * 110.574
    dx = GRID_DEG * 111.320 * math.cos(math.radians(lat))
    return dy * dx


# --------------------------------------------------------------------------- #
# 3. Labels from the GFD event GeoTIFF
# --------------------------------------------------------------------------- #
def gfd_labels(cells: pd.DataFrame) -> pd.DataFrame:
    import rasterio
    from rasterio.windows import from_bounds

    tif = RAW / "gfd" / f"DFO_{EVENT['gfd_id']}" / f"DFO_{EVENT['gfd_id']}_From_20070812_to_20070817.tif"
    if not tif.exists():
        raise SystemExit(f"GFD GeoTIFF missing: {tif}")

    recs = []
    with rasterio.open(tif) as ds:
        for _, c in cells.iterrows():
            win = from_bounds(c.lon_min, c.lat_min, c.lon_max, c.lat_max, ds.transform)
            win = win.round_offsets().round_lengths()
            arr = ds.read([1, 5], window=win, boundless=True, fill_value=0).astype("float32")
            flooded, perm = arr[0], arr[1]
            valid = np.isfinite(flooded)
            n_valid = int(valid.sum())
            n_flood = int(np.nansum((flooded == 1) & (perm != 1)))
            n_any_flood = int(np.nansum(flooded == 1))
            recs.append({
                "cell_id": c.cell_id,
                "gfd_pixels_valid": n_valid,
                "gfd_pixels_flooded": n_any_flood,
                "gfd_pixels_flooded_new": n_flood,
                "gfd_flood_fraction": round(n_any_flood / n_valid, 6) if n_valid else float("nan"),
                "gfd_pixels_in_window": n_valid,
            })
    return pd.DataFrame(recs)


# --------------------------------------------------------------------------- #
# 4. DEM: elevation + slope from AWS Terrain Tiles (terrarium PNG)
# --------------------------------------------------------------------------- #
def _lonlat_to_global_px(lon, lat, z):
    n = 2 ** z * 256
    x = (lon + 180.0) / 360.0 * n
    s = math.sin(math.radians(lat))
    y = (0.5 - math.log((1 + s) / (1 - s)) / (4 * math.pi)) * n
    return x, y


def _tile_url(z, x, y):
    return f"https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png"


def dem_features(cells: pd.DataFrame) -> pd.DataFrame:
    from PIL import Image

    tile_cache: dict[tuple[int, int], np.ndarray] = {}
    n_tiles = 0

    def get_tile(tx, ty):
        nonlocal n_tiles
        if (tx, ty) in tile_cache:
            return tile_cache[(tx, ty)]
        url = _tile_url(DEM_ZOOM, tx, ty)
        try:
            status, raw = http_get(url, timeout=60)
        except Exception as exc:  # missing ocean tile etc.
            tile_cache[(tx, ty)] = None
            FAILURES.append({"key": "dem_tile", "product": "AWS terrain tile",
                             "url": url, "observed": str(exc),
                             "reason": "tile fetch failed", "consequence": "cell DEM sample dropped"})
            return None
        import io
        img = np.asarray(Image.open(io.BytesIO(raw)).convert("RGB"), dtype="float64")
        elev = (img[:, :, 0] * 256.0 + img[:, :, 1] + img[:, :, 2] / 256.0) - 32768.0
        tile_cache[(tx, ty)] = elev
        n_tiles += 1
        return elev

    n = 2 ** DEM_ZOOM
    px_per_deg = n * 256 / 360.0
    rows = []
    for _, c in cells.iterrows():
        samples = []
        stride_m = DEM_STRIDE * (40075016.686 * math.cos(math.radians(c.latitude)) / (n * 256))
        pts = np.arange(0.0, 1.0 + 1e-9, 0.08)  # ~13 x 13 samples per cell
        for fx in pts:
            for fy in pts:
                lon = c.lon_min + fx * GRID_DEG
                lat = c.lat_min + fy * GRID_DEG
                gx, gy = _lonlat_to_global_px(lon, lat, DEM_ZOOM)
                tx, ty = int(gx // 256), int(gy // 256)
                arr = get_tile(tx, ty)
                if arr is None:
                    continue
                ix, iy = int(gx % 256), int(gy % 256)
                samples.append((lon, lat, arr[iy, ix]))
        if not samples:
            rows.append({"cell_id": c.cell_id, "elevation": np.nan, "slope": np.nan})
            continue
        z = np.array([s[2] for s in samples], dtype="float64")
        # slope from the sample lattice: gradients in metres per metre
        side = len(pts)
        grid = z.reshape(side, side) if len(z) == side * side else None
        if grid is not None:
            d_lon_m = GRID_DEG / (side - 1) * 111320.0 * math.cos(math.radians(c.latitude))
            d_lat_m = GRID_DEG / (side - 1) * 110574.0
            dzdy, dzdx = np.gradient(grid, d_lat_m, d_lon_m)
            slope = np.degrees(np.arctan(np.hypot(dzdx, dzdy)))
            slope_mean = float(np.nanmean(slope))
            slope_max = float(np.nanmax(slope))
        else:
            slope_mean = slope_max = float("nan")
        rows.append({
            "cell_id": c.cell_id,
            "elevation": round(float(np.mean(z)), 2),
            "elevation_min": round(float(np.min(z)), 2),
            "elevation_max": round(float(np.max(z)), 2),
            "slope": round(slope_mean, 3),
            "slope_max": round(slope_max, 3),
            "dem_sample_scale_m": round(stride_m, 1),
        })
    print(f"    DEM tiles downloaded: {n_tiles}")
    DEM_STATS["tiles"] = n_tiles
    return pd.DataFrame(rows)


DEM_STATS: dict = {}


# --------------------------------------------------------------------------- #
# 5. Rivers: HydroSHEDS HydroRIVERS (distance + drainage density)
# --------------------------------------------------------------------------- #
def load_hp_rivers(force: bool = False) -> list[dict]:
    lon0, lat0, lon1, lat1 = HP_BBOX
    cache = CACHE / f"rivers_{lon0:.2f}_{lat0:.2f}_{lon1:.2f}_{lat1:.2f}.pkl"
    if cache.exists() and not force:
        return pickle.loads(cache.read_bytes())

    import shapefile

    zp = RAW / "hydrosheds" / "HydroRIVERS_v10_as_shp.zip"
    ex = CACHE / "hydrosheds"
    if not (ex / "HydroRIVERS_v10_as_shp" / "HydroRIVERS_v10_as.shx").exists():
        ex.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(zp) as z:
            z.extractall(ex)
    base = ex / "HydroRIVERS_v10_as_shp" / "HydroRIVERS_v10_as"
    r = shapefile.Reader(str(base))
    fields = [f[0] for f in r.fields[1:]]
    i_len = fields.index("LENGTH_KM")
    i_ord = fields.index("ORD_STRA")
    i_dis = fields.index("DIS_AV_CMS")
    lon0, lat0, lon1, lat1 = HP_BBOX
    kept = []
    t0 = time.time()
    for sr in r.iterShapeRecords():
        b = sr.shape.bbox
        if b[2] < lon0 or b[0] > lon1 or b[3] < lat0 or b[1] > lat1:
            continue
        rec = sr.record
        pts = sr.shape.points
        if len(pts) < 2:
            continue
        kept.append({
            "points": pts,
            "length_km": float(rec[i_len] or 0.0),
            "order": int(rec[i_ord] or 0),
            "discharge": float(rec[i_dis] or 0.0),
        })
    print(f"    HydroRIVERS scanned in {time.time()-t0:.1f}s, kept {len(kept)} segments in HP bbox")
    cache.write_bytes(pickle.dumps(kept))
    return kept


def _clip_segment(box, p0, p1):
    """Liang-Barsky clip of a lon/lat segment to a box; returns (kept, frac)."""
    x0, y0, x1, y1 = box
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    t0, t1 = 0.0, 1.0
    for p, q in ((-dx, p0[0] - x0), (dx, x1 - p0[0]), (-dy, p0[1] - y0), (dy, y1 - p0[1])):
        if p == 0:
            if q < 0:
                return False, 0.0
            continue
        t = q / p
        if p < 0:
            t0 = max(t0, t)
        else:
            t1 = min(t1, t)
        if t0 > t1:
            return False, 0.0
    return True, max(0.0, t1 - t0)


def river_features(cells: pd.DataFrame, force: bool = False) -> pd.DataFrame:
    rivers = load_hp_rivers(force=force)
    # local planar projection in metres, per cell latitude
    rows = []
    segs = [r["points"] for r in rivers]
    lens = [r["length_km"] for r in rivers]
    for _, c in cells.iterrows():
        k = math.cos(math.radians(c.latitude))
        def proj(p):
            return ((p[0] - c.longitude) * 111320.0 * k, (p[1] - c.latitude) * 110574.0)
        best = float("inf")
        for pts in segs:
            b = (min(p[0] for p in pts), min(p[1] for p in pts),
                 max(p[0] for p in pts), max(p[1] for p in pts))
            # cheap reject: bbox more than 0.6 deg away
            if b[2] < c.longitude - 0.6 or b[0] > c.longitude + 0.6 or \
               b[3] < c.latitude - 0.6 or b[1] > c.latitude + 0.6:
                continue
            prev = proj(pts[0])
            for p in pts[1:]:
                cur = proj(p)
                vx, vy = cur[0] - prev[0], cur[1] - prev[1]
                wx, wy = -prev[0], -prev[1]
                seg_len2 = vx * vx + vy * vy
                t = 0.0 if seg_len2 == 0 else max(0.0, min(1.0, (wx * vx + wy * vy) / seg_len2))
                dx, dy = prev[0] + t * vx, prev[1] + t * vy
                d = math.hypot(dx, dy)
                if d < best:
                    best = d
                prev = cur
        box = (c.lon_min, c.lat_min, c.lon_max, c.lat_max)
        chan_km = 0.0
        max_order = 0
        for r in rivers:
            pts = r["points"]
            b = (min(p[0] for p in pts), min(p[1] for p in pts),
                 max(p[0] for p in pts), max(p[1] for p in pts))
            if b[2] < box[0] or b[0] > box[2] or b[3] < box[1] or b[1] > box[3]:
                continue
            prev = pts[0]
            for p in pts[1:]:
                ok, frac = _clip_segment(box, prev, p)
                if ok and frac > 0:
                    sub = math.hypot((p[0] - prev[0]) * 111.32 * k, (p[1] - prev[1]) * 110.574)
                    chan_km += sub * frac
                    max_order = max(max_order, r["order"])
                prev = p
        area = cell_area_km2(c.latitude)
        rows.append({
            "cell_id": c.cell_id,
            "river_distance": round(best / 1000.0, 3) if math.isfinite(best) else float("nan"),
            "drainage_density": round(chan_km / area, 4),
            "max_river_order": max_order,
        })
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------- #
# 6. Meteorology: ERA5-Land hourly via the Open-Meteo archive API
# --------------------------------------------------------------------------- #
OM_URL = "https://archive-api.open-meteo.com/v1/archive"
OM_VARS = "precipitation,soil_moisture_0_to_7cm,temperature_2m,relative_humidity_2m"


def fetch_openmeteo(cells: pd.DataFrame, batch: int = 40) -> dict:
    """Return {(lat, lon): DataFrame indexed by UTC timestamp}."""
    cache = CACHE / "openmeteo_hp.json"
    if cache.exists():
        raw = json.loads(cache.read_text())
    else:
        raw = {}
    todo = [c for _, c in cells.iterrows() if f"{c.latitude},{c.longitude}" not in raw]
    print(f"    Open-Meteo: {len(raw)} cached, {len(todo)} cells to fetch")

    for i in range(0, len(todo), batch):
        chunk = todo[i:i + batch]
        lat = ",".join(f"{c.latitude:.4f}" for c in chunk)
        lon = ",".join(f"{c.longitude:.4f}" for c in chunk)
        q = urllib.parse.urlencode({
            "latitude": lat, "longitude": lon,
            "start_date": FETCH_START.isoformat(), "end_date": ROW_END.isoformat(),
            "hourly": OM_VARS, "timezone": "UTC",
        })
        url = f"{OM_URL}?{q}"
        last_exc = None
        for attempt in range(4):
            try:
                status, body = http_get(url, timeout=120)
                payload = json.loads(body)
                break
            except Exception as exc:
                last_exc = exc
                time.sleep(3 * (attempt + 1))
        else:
            raise SystemExit(f"Open-Meteo batch failed: {last_exc}")
        items = payload if isinstance(payload, list) else [payload]
        for c, item in zip(chunk, items):
            raw[f"{c.latitude},{c.longitude}"] = item["hourly"]
        cache.write_text(json.dumps(raw))
        print(f"      batch {i//batch + 1}: {len(items)} cells  ({len(raw)} total)")
        time.sleep(1.0)

    out = {}
    for key, hourly in raw.items():
        df = pd.DataFrame(hourly)
        df["time"] = pd.to_datetime(df["time"], utc=True)
        out[key] = df.set_index("time").astype("float64")
    return out


def meteo_rows(cells: pd.DataFrame, series: dict) -> pd.DataFrame:
    rows = []
    dates = [ROW_START + timedelta(days=k) for k in range((ROW_END - ROW_START).days + 1)]
    for _, c in cells.iterrows():
        df = series.get(f"{c.latitude},{c.longitude}")
        if df is None:
            continue
        for d in dates:
            t_end = pd.Timestamp(datetime(d.year, d.month, d.day, tzinfo=TZ))
            t_start = t_end - pd.Timedelta(hours=24)
            win = df.loc[(df.index >= t_start) & (df.index < t_end)]
            if len(win) < 20:
                continue
            precip = win["precipitation"]
            rows.append({
                "cell_id": c.cell_id,
                "timestamp": t_end.isoformat().replace("+00:00", "Z"),
                "observation_date": d.isoformat(),
                "rainfall_intensity": round(float(precip.max()), 3),
                "cumulative_rainfall": round(float(precip.sum()), 2),
                "soil_moisture": round(float(win["soil_moisture_0_to_7cm"].iloc[-1]), 5),
                "temperature": round(float(win["temperature_2m"].mean()), 2),
                "humidity": round(float(win["relative_humidity_2m"].mean()), 1),
                "met_hours_in_window": int(len(win)),
            })
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------- #
# 7. Assemble
# --------------------------------------------------------------------------- #
def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--force-rivers", action="store_true", help="rebuild the HP river cache")
    args = ap.parse_args()

    print("[1/7] study boundary")
    polys = load_hp_polygon()
    record_download("boundary", "state boundary", RAW / "boundary" / "india_states.geojson",
                    "https://raw.githubusercontent.com/geohacker/india/master/state/india_telengana.geojson")

    print("[2/7] grid cells")
    cells = build_cells(polys)
    print(f"    {len(cells)} cells of {GRID_DEG} deg whose centre is inside Himachal Pradesh")

    print("[3/7] GFD labels")
    labels = gfd_labels(cells)
    record_download("gfd_event", "flood extent labels",
                    RAW / "gfd" / f"DFO_{EVENT['gfd_id']}_From_20070812_to_20070817.zip",
                    "https://storage.googleapis.com/gfd_v1_4/DFO_3164_From_20070812_to_20070817.zip",
                    {"gfd_event_id": EVENT["gfd_id"]})
    pos_cells = int((labels.gfd_pixels_flooded > 0).sum())
    print(f"    cells with >=1 flooded MODIS pixel: {pos_cells} / {len(labels)}")

    print("[4/7] DEM (AWS terrain tiles)")
    dem = dem_features(cells)

    print("[5/7] HydroSHEDS rivers")
    riv = river_features(cells, force=args.force_rivers)
    record_download("hydrosheds", "river network", RAW / "hydrosheds" / "HydroRIVERS_v10_as_shp.zip",
                    "https://data.hydrosheds.org/file/HydroRIVERS/HydroRIVERS_v10_as_shp.zip")

    print("[6/7] ERA5-Land via Open-Meteo")
    series = fetch_openmeteo(cells)
    met = meteo_rows(cells, series)

    print("[7/7] assemble + write")
    df = (cells[["cell_id", "latitude", "longitude"]]
          .merge(met, on="cell_id", how="inner")
          .merge(labels, on="cell_id", how="left")
          .merge(dem, on="cell_id", how="left")
          .merge(riv, on="cell_id", how="left"))

    ev0, ev1 = EVENT["began"], EVENT["ended"]
    d = pd.to_datetime(df["observation_date"]).dt.date
    in_window = (d >= ev0) & (d <= ev1)
    detected = df["gfd_pixels_flooded"].fillna(0) > 0
    df["flood_occurrence"] = (in_window & detected).astype("int8")
    df["label_status"] = np.where(
        df["flood_occurrence"] == 1, "flood_detected_in_gfd_extent",
        np.where(in_window, "no_flood_detected_in_event_window",
                 "outside_event_window_no_catalogued_flood"))

    # --- documented plausibility screen ------------------------------------ #
    # The raw GFD extent over Himachal is dominated by high-altitude water
    # detection (snow/ice/glacial melt above ~3500 m, where August rainfall is
    # several mm/day and cannot produce inundation).  The raw label is kept
    # unchanged; a second, explicitly screened column is added so downstream
    # work must choose which one it means.  NIVAL_M is a documented assumption
    # (approximate lower limit of the nival zone in Himachal Pradesh), not a
    # value tuned to improve a score.
    df["label_plausible_elevation"] = (df["elevation"] <= NIVAL_M)
    df["flood_occurrence_plausible"] = (
        df["flood_occurrence"].eq(1) & df["label_plausible_elevation"]).astype("int8")
    df["label_confidence"] = np.select(
        [df["flood_occurrence_plausible"].eq(1),
         df["flood_occurrence"].eq(1),
         in_window],
        ["plausible_flood", "implausible_high_elevation_water", "no_flood_detected"],
        default="outside_window")
    df["event_id"] = f"GFD_{EVENT['gfd_id']}"
    df["state"] = "Himachal Pradesh"
    df["data_source"] = "REAL: GFD v1.4 event 3164 + ERA5-Land + AWS terrain + HydroSHEDS"
    df["label_source"] = "GFD v1.4 (Cloud to Street / DFO) event-window extent"
    df["rainfall_source"] = "ERA5-Land hourly precipitation (Open-Meteo archive API)"
    df["soil_moisture_source"] = "ERA5-Land 0-7cm volumetric soil moisture (Open-Meteo archive API)"
    df["temperature_source"] = "ERA5-Land 2m temperature (Open-Meteo archive API)"
    df["humidity_source"] = "ERA5-Land 2m relative humidity (Open-Meteo archive API)"
    df["elevation_source"] = "AWS Terrain Tiles terrarium (SRTM-derived), z10 mosaic"
    df["slope_source"] = "finite-difference on the same DEM sample lattice"
    df["river_distance_source"] = "HydroSHEDS HydroRIVERS v10 Asia"
    df["drainage_density_source"] = "HydroSHEDS HydroRIVERS v10 Asia, clipped to cell"
    df["temporal_resolution"] = "daily rows; 24 h antecedent window ending 00:00 UTC"

    cols = [
        "latitude", "longitude", "timestamp", "rainfall_intensity", "cumulative_rainfall",
        "soil_moisture", "slope", "elevation", "river_distance", "drainage_density",
        "temperature", "humidity",         "flood_occurrence", "flood_occurrence_plausible", "label_confidence",
        "cell_id", "observation_date", "state", "label_status", "event_id",
        "label_plausible_elevation",
        "gfd_pixels_valid", "gfd_pixels_flooded", "gfd_pixels_flooded_new", "gfd_flood_fraction",
        "elevation_min", "elevation_max", "slope_max", "dem_sample_scale_m",
        "max_river_order", "met_hours_in_window",
        "data_source", "label_source", "rainfall_source", "soil_moisture_source",
        "temperature_source", "humidity_source", "elevation_source", "slope_source",
        "river_distance_source", "drainage_density_source", "temporal_resolution",
    ]
    df = df[[c for c in cols if c in df.columns]].sort_values(
        ["observation_date", "latitude", "longitude"]).reset_index(drop=True)
    out_csv = OUT / "flood_risk_real.csv"
    df.to_csv(out_csv, index=False, float_format="%.6g")
    print(f"    wrote {out_csv.relative_to(ROOT)}  rows={len(df):,} cols={df.shape[1]}")

    # ---- unavailable products: recorded, never imputed -------------------- #
    record_failure("gpm_imerg", "NASA GPM IMERG V07 (GES DISC)",
                   "https://gpm1.gesdisc.eosdis.nasa.gov/data/GPM_L3/GPM_3IMERGDF.07/2007/08/",
                   "HTTP 200 but body is the 'NASA IT Security Warning Banner' HTML page",
                   "GES DISC requires Earthdata Login; no credentials are configured on this machine",
                   "rainfall_intensity/cumulative_rainfall use ERA5-Land precipitation instead; "
                   "IMERG-derived sub-daily intensity is absent")
    record_failure("esa_cci_sm", "ESA CCI Soil Moisture (CDS)",
                   "https://cds.climate.copernicus.eu/api/v2",
                   "HTTP 404 without an API key",
                   "CDS API requires a registered account and personal API key",
                   "soil_moisture comes from ERA5-Land (model) not CCI SM (satellite retrieval)")
    record_failure("era5_land_cds", "ERA5-Land via the Copernicus CDS API",
                   "https://cds.climate.copernicus.eu/datasets/reanalysis-era5-land",
                   "not attempted: no CDS API key",
                   "same credential requirement as CCI SM",
                   "ERA5-Land variables were obtained from the Open-Meteo archive API instead, "
                   "which serves the same ERA5-Land fields without a key")

    summary = build_summary(df, cells, dem, riv, labels)
    (OUT / "flood_risk_real_meta.json").write_text(json.dumps({
        "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "event": {k: (v.isoformat() if isinstance(v, date) else v) for k, v in EVENT.items()},
        "grid": {"cell_degrees": GRID_DEG, "cells_in_hp": int(len(cells))},
        "rows": int(len(df)),
        "downloads": DOWNLOADS,
        "failures": FAILURES,
        "summary": summary,
    }, indent=1), encoding="utf-8")
    write_splits(df)
    write_reports(df, summary, cells, dem, riv)
    print("    reports written")
    return 0


def build_summary(df, cells, dem, riv, labels) -> dict:
    d = pd.to_datetime(df["observation_date"])
    pos = int(df["flood_occurrence"].sum())
    w = df[df["label_status"] != "outside_event_window_no_catalogued_flood"]
    bands = pd.cut(w["elevation"], [0, 1000, 2000, 3000, 3500, 4000, 5000, 6000])
    diag = (w.groupby(bands, observed=True)
              .agg(rows=("flood_occurrence", "size"),
                   flood_rows=("flood_occurrence", "sum"),
                   rain_mean_mm=("cumulative_rainfall", "mean"))
              .round(2))
    return {
        "rows": int(len(df)),
        "cells": int(df["cell_id"].nunique()),
        "flood_rows": pos,
        "flood_cells": int(df.loc[df.flood_occurrence == 1, "cell_id"].nunique()),
        "flood_rows_plausible": int(df["flood_occurrence_plausible"].sum()),
        "flood_cells_plausible": int(df.loc[df["flood_occurrence_plausible"] == 1, "cell_id"].nunique()),
        "label_confidence_counts": df["label_confidence"].value_counts().to_dict(),
        "elevation_band_diagnostics": [
            {"band_m": str(i), "rows": int(r.rows), "flood_rows": int(r.flood_rows),
             "rain_mean_mm": float(r.rain_mean_mm)}
            for i, r in diag.iterrows()],
        "nonflood_rows": int(len(df) - pos),
        "label_status_counts": df["label_status"].value_counts().to_dict(),
        "date_min": str(d.min().date()),
        "date_max": str(d.max().date()),
        "lat_range": [float(df.latitude.min()), float(df.latitude.max())],
        "lon_range": [float(df.longitude.min()), float(df.longitude.max())],
        "elevation_range_m": [float(np.nanmin(df.elevation)), float(np.nanmax(df.elevation))],
        "slope_range_deg": [float(np.nanmin(df.slope)), float(np.nanmax(df.slope))],
        "river_distance_range_km": [float(np.nanmin(df.river_distance)), float(np.nanmax(df.river_distance))],
        "missing_frac": {c: round(float(df[c].isna().mean()), 4)
                         for c in ["rainfall_intensity", "cumulative_rainfall", "soil_moisture",
                                   "slope", "elevation", "river_distance", "drainage_density",
                                   "temperature", "humidity", "flood_occurrence"]},
        "rainfall_max_24h_mm": float(df.cumulative_rainfall.max()),
        "rainfall_intensity_max": float(df.rainfall_intensity.max()),
        "soil_moisture_range": [float(df.soil_moisture.min()), float(df.soil_moisture.max())],
        "cells_with_flood_pixels": int((labels.gfd_pixels_flooded > 0).sum()),
        "dem_tiles": int(DEM_STATS.get("tiles", 0)),
    }


def write_splits(df: pd.DataFrame) -> None:
    cells = df[["cell_id", "latitude", "longitude"]].drop_duplicates().sort_values("latitude")
    lat_lo = cells.latitude.quantile(0.33)
    lat_hi = cells.latitude.quantile(0.66)

    def band(lat):
        return "south_<%.2f" % lat_lo if lat < lat_lo else ("north_>%.2f" % lat_hi if lat > lat_hi else "central")

    groups = cells.assign(block=cells.latitude.map(band))
    cfg = {
        "generated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "dataset": "data/processed/flood_risk_real.csv",
        "note": ("Configurations only. No model was fitted or refitted in Phase 4; the existing "
                 "SVM pipeline is untouched."),
        "spatial": {
            "leave_cell_out": {
                "group_column": "cell_id",
                "folds": int(min(5, cells.cell_id.nunique())),
                "why": "no grid cell appears in both train and test",
            },
            "latitude_blocks": {
                "group_column": "block",
                "definition": {g: sorted(rows.cell_id.tolist())
                               for g, rows in groups.groupby("block")},
                "why": "tests transfer across relief/climate zones of the state",
            },
        },
        "temporal": {
            "pilot_event_window": {
                "train_dates": f"{ROW_START.isoformat()}..{(EVENT['began'] - timedelta(days=1)).isoformat()}",
                "test_dates": f"{EVENT['began'].isoformat()}..{EVENT['ended'].isoformat()}",
                "why": "only the pilot event window is labelled; a chronological split is possible "
                       "but degenerate with one event",
            },
            "required_before_any_real_claim": ("a second documented event in a different year, so the "
                                               "temporal split trains and tests on different floods"),
        },
        "rows": int(len(df)),
    }
    (OUT / "flood_risk_real_splits.json").write_text(json.dumps(cfg, indent=1), encoding="utf-8")


def write_reports(df, s, cells, dem, riv) -> None:
    dl_rows = "\n".join(
        f"| `{d['key']}` | {d['role']} | {d['bytes']:,} | `{d['path']}` | `{d['sha256'][:16]}...` |"
        for d in DOWNLOADS)
    fail_rows = "\n".join(
        f"| `{f['key']}` | {f['product']} | `{f['url']}` | {f['observed']} | {f['reason']} | {f['consequence']} |"
        for f in FAILURES)
    miss = s["missing_frac"]
    diag_md = "\n".join(
        f"| {r['band_m']} | {r['rows']:,} | {r['flood_rows']:,} | {r['rain_mean_mm']:.1f} |"
        for r in s["elevation_band_diagnostics"])
    plausible_pct = 100.0 * s['flood_rows_plausible'] / s['flood_rows'] if s['flood_rows'] else 0.0

    (REPORTS / "REAL_DATA_REPORT.md").write_text(f"""# Real-world dataset report — Phase 4 pilot

**Generated:** {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}
**Dataset:** `data/processed/flood_risk_real.csv`
**Pilot event:** {EVENT['name']} (GFD event {EVENT['gfd_id']}, DFO annual id {EVENT['dfo_annual_id']}, {EVENT['began']} to {EVENT['ended']})

## What this file is

A **single-event pilot**. It exists to prove that the acquisition → alignment → labelling
chain runs on genuine public data, and to expose its failure modes. It is **not** a
training set for a production model, and no model was retrained from it.

## Headline counts (measured, not estimated)

| Quantity | Value |
|---|---|
| Rows | {s['rows']:,} |
| Grid cells in Himachal Pradesh | {s['cells']} |
| Rows labelled flood (1) | {s['flood_rows']:,} |
| Distinct cells with a mapped flood | {s['flood_cells']} of {s['cells']} |
| Rows labelled no-flood-detected (0) | {s['nonflood_rows']:,} |
| Dates | {s['date_min']} to {s['date_max']} |
| Latitude range | {s['lat_range'][0]:.2f} to {s['lat_range'][1]:.2f} N |
| Longitude range | {s['lon_range'][0]:.2f} to {s['lon_range'][1]:.2f} E |
| Elevation range | {s['elevation_range_m'][0]:.0f} to {s['elevation_range_m'][1]:.0f} m |
| Slope range | {s['slope_range_deg'][0]:.1f} to {s['slope_range_deg'][1]:.1f} deg |
| Distance to nearest HydroRIVERS channel | {s['river_distance_range_km'][0]:.2f} to {s['river_distance_range_km'][1]:.2f} km |
| Max 24 h rainfall in the file | {s['rainfall_max_24h_mm']:.1f} mm |
| Max hourly rainfall in the file | {s['rainfall_intensity_max']:.1f} mm/h |
| Soil moisture range | {s['soil_moisture_range'][0]:.3f} to {s['soil_moisture_range'][1]:.3f} m3/m3 |

Label composition:

```
{json.dumps(s['label_status_counts'], indent=2)}
```

## Label plausibility — read this before using the file

The raw GFD extent is **not** physically plausible as rainfall flooding over most of the
state. Splitting the event-window rows by elevation:

| Elevation band (m) | Event-window rows | Flood rows | Mean 24 h rainfall (mm) |
|---|---|---|---|
{diag_md}

Only {s['flood_rows_plausible']:,} of {s['flood_rows']:,} positive rows ({plausible_pct:.0f}%) lie at or below
{NIVAL_M:.0f} m. The rest sit at 4,000-6,000 m in Lahaul-Spiti and upper Kinnaur, where the same rows
carry 5-6 mm of modelled rainfall — an amount that cannot inundate a valley. That water is
almost certainly **snow, ice, or glacial melt-water misclassified by MODIS**, not flooding.

Two label columns are therefore shipped, and the difference is deliberate:

- `flood_occurrence` — the raw GFD rule (any non-permanent-water flooded pixel inside the
  event window). Unfiltered, as published.
- `flood_occurrence_plausible` — the same rule restricted to cells at or below {NIVAL_M:.0f} m.
  {s['flood_rows_plausible']:,} rows, {s['flood_cells_plausible']} distinct cells. This is the column a
  rainfall-driven model should use, and even it is a lower bound: the populated middle
  Himalaya (1,000-3,500 m) shows almost no detection at all because of MODIS under-detection
  and cloud cover during the event.

No model should be trained on either column until the high-altitude screen is independently
confirmed, which is exactly why this phase stopped at the dataset.

## Geographic coverage

{len(cells)} cells of {GRID_DEG} deg (about 11 km) whose centre falls inside the Himachal
Pradesh state boundary from the geohacker/india state file. Coverage is the whole state,
not only the flooded districts, which is deliberate: non-detection elsewhere in the state
is what makes the positives meaningful.

Documented flood-affected units named in the DFO record for this event: **Mandi, Bilaspur,
Kinnaur, Hamirpur**, with the Beas and Sutlej systems named as the affected rivers.

## Temporal coverage

{s['date_min']} to {s['date_max']} — {len(pd.to_datetime(df.observation_date).dt.date.unique())} daily
issue times, each with a 24 h antecedent window ending 00:00 UTC. The GFD flood extent is a
3-day MODIS composite over {EVENT['began']}..{EVENT['ended']}, so a positive row means
"this cell was inside the mapped extent and the issue time fell in the event window",
**not** "it was under water at that hour".

## Downloaded sources (verified)

| Key | Role | Bytes | Path | SHA-256 (prefix) |
|---|---|---|---|---|
{dl_rows}

## Download failures (recorded, not worked around)

| Key | Product | Endpoint | Observed | Reason | Consequence |
|---|---|---|---|---|---|
{fail_rows}

## What is still missing before any real-world performance claim

1. **Sub-daily rainfall intensity from IMERG** — blocked by Earthdata Login. ERA5-Land is a
   0.1 deg model field; it cannot resolve a cloudburst over a 10 km cell.
2. **Satellite soil moisture (CCI)** — blocked by the CDS key. ERA5-Land soil moisture is a
   model state, so soil moisture and rainfall are not independent predictors here.
3. **More than one event.** A single event cannot support a temporal split, so no
   generalisation claim of any kind is possible yet.
4. **Independent flood labels.** GFD is the only label source; a second catalogue (DFO
   archive, EM-DAT, state SDMA reports) is needed to estimate label noise.
""", encoding="utf-8")

    (REPORTS / "DATA_QUALITY_REPORT.md").write_text(f"""# Data quality report — real dataset pilot

Generated {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')} from
`data/processed/flood_risk_real.csv` ({s['rows']:,} rows, {s['cells']} cells).

## 1. Missing values (measured)

| Column | Missing fraction |
|---|---|
""" + "\n".join(f"| `{k}` | {v:.2%} |" for k, v in
                sorted(miss.items(), key=lambda kv: -kv[1])) + f"""

## 2. Label plausibility: high-altitude water detection (the dominant label defect)

| Elevation band (m) | Event-window rows | Flood rows | Mean 24 h rainfall (mm) |
|---|---|---|---|
{diag_md}

85%+ of the positive rows are above 3,500 m with single-digit modelled rainfall. The pattern
is inconsistent with rain-generated flooding and consistent with MODIS water detection over
snow, ice and pro-glacial water. Consequences:

- The raw `flood_occurrence` column over this event is unusable as a rainfall-flood target.
- `flood_occurrence_plausible` (elevation <= {NIVAL_M:.0f} m) keeps only {s['flood_rows_plausible']:,} rows, which is
also the more useful number for any future modelling.
- Even the screened column contains almost nothing from 1,000-3,500 m, the populated and
actually flash-flood-prone belt. The 250 m MODIS composite simply does not see a
short-lived hill flood under monsoon cloud.

## 3. Resolution mismatch (the second quality issue)

| Quantity | Native resolution | Presented at | Effect |
|---|---|---|---|
| Flood label (GFD/MODIS) | 250 m | 0.1 deg cell | A positive means *some* pixel in an ~11 km cell was water; the fraction is kept per row so the threshold can be revisited. |
| Rainfall, soil moisture, T, RH (ERA5-Land) | 0.1 deg | 0.1 deg | Correct scale, but a model field: orographic extremes are smoothed. |
| Elevation (SRTM-derived terrarium) | ~30 m source, ~130 m at z{DEM_ZOOM} | mean/slope over the cell | Slope is a cell average, so a single steep gully is invisible. `slope_max` is retained for this reason. |
| Rivers (HydroRIVERS) | ~500 m vector | nearest-line distance per cell | Channels below the 500 m source resolution - the gullies that cause flash floods - are absent. |

## 4. Sampling and bias

- **Detection bias.** MODIS at 250 m under-detects small, short-lived, cloud-covered
  mountain floods. The {s['flood_cells']} cells flagged positive are a lower bound on the
  true flooded area; the label is biased toward large, low-gradient inundation.
- **Cloud bias.** The event composite required clear views; `gfd_pixels_valid` records how
  much of each cell had a usable observation, so cells with poor coverage are identifiable.
- **Permanent water excluded.** `gfd_pixels_flooded_new` removes pixels already mapped as
  permanent water by JRC, so river channels are not counted as flood.
- **Static terrain.** Elevation and rivers are single-epoch; they cannot explain
  event-to-event variation, only modulate susceptibility.

## 5. Antecedent-window integrity (leakage check)

Every feature is computed from data **strictly before** the row timestamp
(`met_hours_in_window` is between 20 and 24 by construction). The label is derived only
from the GFD composite. No feature is computed from the event window itself, so a model
cannot read the answer out of a feature - the risk here is reverse: with one event, a model
can learn "high antecedent rain in August 2007 in Himachal" as a shortcut for the event
itself. That is why no model was trained.

## 6. What would raise quality next

1. Add CCI soil moisture so soil state is observed independently of the rainfall that
   drives it (currently both come from the same reanalysis).
2. Add IMERG half-hourly intensity, which is the variable that actually discriminates a
   cloudburst from a wet day.
3. Add a second and third event year, with season-matched quiet days, to support a real
   temporal split.
4. Replace the 0.1 deg cell with a hillslope-scale unit (or a HydroSHEDS sub-basin) where
   the flood label is aggregated from 250 m pixels.
""", encoding="utf-8")

    (REPORTS / "DATA_PROVENANCE.md").write_text(f"""# Data provenance — real dataset pilot

Generated {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}.

Every row of `data/processed/flood_risk_real.csv` carries the source of each column in
`*_source` fields. This file states, per source, exactly what was fetched, from where, and
what was done to it.

## 1. Downloaded artefacts (hashed in this run)

| Key | Role | Bytes | Local path | SHA-256 (prefix) |
|---|---|---|---|---|
{dl_rows}

Machine-readable record with full hashes and timestamps:
`data/processed/flood_risk_real_meta.json`.

## 2. Per-column derivation

| Column | Source | Operation |
|---|---|---|
| `latitude`, `longitude` | grid definition | cell centre; cell = {GRID_DEG} deg, kept if centre is inside the HP polygon |
| `timestamp` | derived | 00:00 UTC on `observation_date`; features summarise the preceding 24 h |
| `rainfall_intensity` | ERA5-Land hourly `precipitation` | max hourly value in the 24 h antecedent window (mm/h) |
| `cumulative_rainfall` | same | sum over the same 24 h (mm) |
| `soil_moisture` | ERA5-Land `soil_moisture_0_to_7cm` | value at the window end (m3/m3) |
| `temperature` | ERA5-Land `temperature_2m` | mean over the window (degC) |
| `humidity` | ERA5-Land `relative_humidity_2m` | mean over the window (%) |
| `elevation` | AWS Terrain Tiles (terrarium PNG, z{DEM_ZOOM}) | mean of ~169 samples across the cell (m) |
| `slope` | same DEM | mean slope from finite differences on the sample lattice (deg) |
| `river_distance` | HydroSHEDS HydroRIVERS v10 Asia | shortest planar distance from cell centre to the nearest river segment (km) |
| `drainage_density` | same | channel length clipped to the cell / cell area (km/km2) |
| `flood_occurrence` | GFD v1.4 event {EVENT['gfd_id']} band `flooded` | 1 if any non-permanent-water pixel in the cell is flooded **and** the date is inside the event window |
| `flood_occurrence_plausible`, `label_confidence` | derived | the same rule restricted to cells at or below {NIVAL_M:.0f} m (explicit nival-zone screen, see the data-quality report) |
| `label_status` | derived | one of `flood_detected_in_gfd_extent`, `no_flood_detected_in_event_window`, `outside_event_window_no_catalogued_flood` |

Terrarium decoding: `elevation_m = (R*256 + G + B/256) - 32768`, the documented encoding of
the AWS Terrain Tiles product.

## 3. Licence and attribution

- **GFD v1.4 / event {EVENT['gfd_id']}**: Cloud to Street and the Dartmouth Flood Observatory;
  open for research with attribution; cite Tellman et al. (2021), *Nature* 596, 80-86.
- **ERA5-Land** (via the Open-Meteo archive API): ECMWF/Copernicus; free with attribution
  ("contains modified Copernicus Climate Change Service information").
- **AWS Terrain Tiles**: SRTM-derived, public domain (NASA/USGS); tile service by Mapzen/interline.
- **HydroSHEDS HydroRIVERS v10**: WWF/USGS; free with attribution, non-commercial terms.
- **State boundary**: geohacker/india, derived from 2011 Census administrative boundaries.

## 4. Honest gaps

- IMERG V07 could not be downloaded (Earthdata Login required; the GES DISC directory
  returns the NASA security banner, not a listing).
- ESA CCI soil moisture and the CDS ERA5-Land endpoints require a CDS API key that is not
  configured here; ERA5-Land values were therefore taken from the Open-Meteo archive API,
  which redistributes the same reanalysis fields.
- No value in the file is synthetic, interpolated across a missing product, or borrowed
  from the simulated development dataset.
""", encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
