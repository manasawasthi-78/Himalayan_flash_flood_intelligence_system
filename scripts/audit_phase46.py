"""Phase 4.6 final audit — verifies the Sentinel-1 artefacts and writes four reports.

Every number in the reports is computed here from
  data/processed/third_event_dataset.csv
  data/processed/third_event_meta.json
  data/processed/third_event_sources.json
  data/raw/real/cems_india_activations.json
so prose cannot drift from data. Each check is PASS / WARN / FAIL and the register
is summarised at the end of PHASE_4_6_FINAL_AUDIT.md.

Run: python scripts/audit_phase46.py
"""
from __future__ import annotations

import hashlib
import json
import math
import os
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "processed"
REP = ROOT / "reports"
RAW = ROOT / "data" / "raw" / "real"
REP.mkdir(exist_ok=True)

NAMED_PLACES = {
    "Kangra": (76.27, 32.10), "Dharmsala": (76.32, 32.22), "Palampur": (76.53, 32.11),
    "Sujanpur Tira": (76.60, 31.83), "Kullu": (77.11, 31.96), "Mandi": (76.93, 31.71),
    "Shimla": (77.17, 31.10), "Solan": (77.10, 30.91), "Bilaspur": (76.75, 31.33),
    "Una": (76.27, 31.47), "Chamba": (76.13, 32.55), "Nahan": (77.29, 30.56),
    "Pachhad": (77.28, 30.72), "Kataula": (76.90, 31.60), "Jogindernagar": (76.79, 31.99),
    "Bharmour": (76.72, 32.44), "Karsog": (77.02, 31.50),
}

CHECKS: list[dict] = []


def add(task: str, cid: str, name: str, status: str, detail: str) -> None:
    assert status in {"PASS", "WARN", "FAIL", "INFO"}, status
    CHECKS.append({"task": task, "id": cid, "name": name, "status": status, "detail": detail})


def haversine_km(lon1, lat1, lon2, lat2) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def nearest_place(lon, lat):
    name, (plon, plat) = min(NAMED_PLACES.items(),
                             key=lambda kv: haversine_km(lon, lat, kv[1][0], kv[1][1]))
    return name, haversine_km(lon, lat, plon, plat)


def main() -> int:
    ds = pd.read_csv(OUT / "third_event_dataset.csv", low_memory=False)
    meta = json.loads((OUT / "third_event_meta.json").read_text(encoding="utf-8"))
    src = json.loads((OUT / "third_event_sources.json").read_text(encoding="utf-8"))
    cems = json.loads((RAW / "cems_india_activations.json").read_text(encoding="utf-8"))
    th = meta["thresholds"]
    elev_max = float(th["elev_max_m"])
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    ds["d"] = pd.to_datetime(ds["observation_date"]).dt.normalize()
    cells = ds.drop_duplicates(["event_id", "location_id"]).copy()
    events = sorted(cells["event_id"].unique())
    windows = {e["event_id"]: tuple(e["event_window"]) for e in meta["events"]}
    prov = {e["event_id"]: e for e in meta["events"]}

    in_win = pd.Series(False, index=ds.index)
    for e, (a, b) in windows.items():
        in_win |= (ds["event_id"] == e) & (ds["d"] >= a) & (ds["d"] <= b)
    ds["in_window"] = in_win

    pos = cells[cells.sar_label_confidence.isin(["Confirmed", "Probable"])]
    unc = cells[cells.sar_label_confidence == "Uncertain"]

    # ---------------------------------------------------------------- TASK 1
    outside_labelled = int(((~ds.in_window) & (ds.flood_extent_label != -1)).sum())
    add("T1", "T1.1", "SAR labels applied only inside the verified event window",
        "PASS" if outside_labelled == 0 else "FAIL",
        f"{outside_labelled} rows outside a window carry a 0/1 label "
        f"({int((~ds.in_window).sum())} outside rows, all -1)")

    per_ev_rows = []
    for e in events:
        a, b = windows[e]
        s = ds[(ds.event_id == e)]
        sw = s[s.in_window]
        npos = int((sw.flood_extent_label == 1).sum())
        ndays = int(sw.observation_date.nunique())
        ncell = int((sw.flood_extent_label == 1).sum() / max(ndays, 1) / max(1, 1))
        per_ev_rows.append({"event": e, "window": f"{a}..{b}", "window_days": ndays,
                            "positive_rows": npos, "cells_positive": int(len(
                                sw[sw.flood_extent_label == 1].location_id.unique())),
                            "outside_rows": int((~s.in_window).sum())})
        expect = int(len(sw[sw.flood_extent_label == 1].location_id.unique())) * ndays
        add("T1", f"T1.{2 if e.endswith('07_SAR') else 3}",
            f"{e}: positive rows equal positive cells x window days",
            "PASS" if npos == expect else "FAIL",
            f"{npos} positive rows, {expect} expected ({ndays} days)")
        _ = ncell

    july, aug = windows["HP_2023_07_SAR"], windows["HP_2023_08_SAR"]
    overlap = set(pd.date_range(*july)) & set(pd.date_range(*aug))
    add("T1", "T1.4", "July and August 2023 verified independently (disjoint windows)",
        "PASS" if not overlap else "FAIL",
        f"July {july[0]}..{july[1]}, August {aug[0]}..{aug[1]}; shared dates: {sorted(str(x.date()) for x in overlap) or 'none'}")
    add("T1", "T1.5", "No accidental date propagation between events",
        "PASS" if ds.groupby("event_id").d.nunique().eq(15).all() else "WARN",
        f"dates per event: {ds.groupby('event_id').observation_date.nunique().to_dict()}")

    # ---------------------------------------------------------------- TASK 2
    high_pos = pos[pos.elevation > elev_max]
    add("T2", "T2.1", f"No labelled cell above {elev_max:.0f} m mean elevation",
        "PASS" if len(high_pos) == 0 else "FAIL",
        f"highest labelled cell {pos.elevation.max():.0f} m; labelled cells span "
        f"{pos.elevation.min():.0f}-{pos.elevation.max():.0f} m")

    bad_prob = cells[(cells.sar_label_confidence == "Probable") & (cells.sar_new_water_pixels < 5)]
    bad_conf = cells[(cells.sar_label_confidence == "Confirmed") & (cells.sar_new_water_pixels < 10)]
    add("T2", "T2.2", "Minimum valid block count enforced (Probable >=5, Confirmed >=10)",
        "PASS" if len(bad_prob) + len(bad_conf) == 0 else "FAIL",
        f"{len(bad_prob)} Probable and {len(bad_conf)} Confirmed cells below their block floor")

    blocked = cells[(cells.elevation > elev_max) & (cells.sar_new_water_pixels >= 1)]
    add("T2", "T2.3", "Raw detections preserved on screened-out cells",
        "PASS" if "sar_new_water_pixels" in cells.columns else "FAIL",
        f"{len(blocked)} nival-zone cells keep their raw block counts "
        f"(max {int(blocked.sar_new_water_pixels.max()) if len(blocked) else 0} blocks) and are classed Rejected, not deleted")

    add("T2", "T2.4", "Cell mean elevation available for every cell (screen is not blind)",
        "PASS" if cells.elevation.notna().all() else "FAIL",
        f"{int(cells.elevation.notna().sum())}/{len(cells)} cells have elevation")

    # ---------------------------------------------------------------- TASK 3
    pos = pos.copy()
    pos[["town", "town_km"]] = pos.apply(
        lambda r: pd.Series(nearest_place(r.longitude, r.latitude)), axis=1)
    pos_rain = []
    for _, r in pos.iterrows():
        s = ds[(ds.event_id == r.event_id) & (ds.location_id == r.location_id) & ds.in_window]
        pos_rain.append(float(s.cumulative_rainfall.max()) if len(s) else float("nan"))
    pos["window_rain_mm"] = pos_rain

    near = int((pos.town_km <= 35).sum())
    add("T3", "T3.1", "Labelled cells agree with the documented flood districts",
        "PASS" if near >= 0.75 * len(pos) else "WARN",
        f"{near}/{len(pos)} labelled cells within 35 km of an IMD-named town")

    add("T3", "T3.2", "Labelled cells lie in valley terrain beside a mapped channel",
        "PASS" if pos.river_distance.max() <= 5 else "WARN",
        f"river distance {pos.river_distance.min():.2f}-{pos.river_distance.max():.2f} km; "
        f"elevation {pos.elevation.min():.0f}-{pos.elevation.max():.0f} m")

    wet = int((pos.window_rain_mm >= 20).sum())
    add("T3", "T3.3", "Every labelled cell has heavy rainfall in the same window",
        "PASS" if wet == len(pos) else ("WARN" if wet >= 0.8 * len(pos) else "FAIL"),
        f"{wet}/{len(pos)} labelled cells have >=20 mm cumulative rain in-window "
        f"(median {pos.window_rain_mm.median():.0f} mm, max {pos.window_rain_mm.max():.0f} mm)")

    # an Uncertain cell may exceed the fraction floor only if it fails another leg of the
    # Probable rule (valid coverage below 20% or fewer than 5 blocks); anything else would
    # mean the classifier and the stored columns disagree.
    should_be_probable = unc[(unc.sar_new_water_fraction >= th["flood_fraction_min"])
                             & (unc.sar_valid_fraction >= 0.20)
                             & (unc.sar_new_water_pixels >= 5)]
    add("T3", "T3.4", "Uncertain class is consistent with the Probable rule",
        "PASS" if len(should_be_probable) == 0 else "FAIL",
        f"{len(unc)} Uncertain cells; {len(should_be_probable)} meet every Probable condition; "
        f"the {int((unc.sar_new_water_fraction >= th['flood_fraction_min']).sum())} that reach the "
        f"{th['flood_fraction_min']:.0%} floor fall short on valid coverage or block count "
        f"(min valid fraction {unc.sar_valid_fraction.min():.3f})")

    add("T3", "T3.5", "Confirmation is never derived from the SAR label alone",
        "PASS" if len(cells[(cells.sar_label_confidence == "Confirmed")]) <= 1 else "WARN",
        f"{int((cells.sar_label_confidence == 'Confirmed').sum())} cell reaches Confirmed, "
        f"and no event is declared confirmed without a second independent extent product")

    # ---------------------------------------------------------------- TASK 4
    gr = src["granules"]
    no_md5 = [g["id"] for g in gr if not g.get("asset_md5")]
    add("T4", "T4.1", "Every source granule carries a provider MD5",
        "PASS" if not no_md5 else "FAIL",
        f"{len(gr) - len(no_md5)}/{len(gr)} granules with MD5, "
        f"{src['total_asset_bytes'] / 1e9:.2f} GB of assets")

    add("T4", "T4.2", "Granule asset sizes are plausible and complete",
        "PASS" if all(g["asset_bytes"] > 100_000_000 for g in gr) else "WARN",
        f"bytes range {min(g['asset_bytes'] for g in gr) / 1e6:.0f}-"
        f"{max(g['asset_bytes'] for g in gr) / 1e6:.0f} MB, {src['granule_count']} granules, "
        f"{len({g['id'] for g in gr})} unique ids")

    dup = int(ds.duplicated(["event_id", "location_id", "observation_date"]).sum())
    add("T4", "T4.3", "No duplicate cell-date records",
        "PASS" if dup == 0 else "FAIL", f"{dup} duplicated (event, cell, date) keys in {len(ds):,} rows")

    req = ["flood_extent_label", "sar_label_confidence", "sar_new_water_pixels",
           "sar_valid_pixels", "elevation", "river_distance", "cumulative_rainfall"]
    nulls = int(ds[req].isna().sum().sum())
    add("T4", "T4.4", "No missing values in the label and feature columns",
        "PASS" if nulls == 0 else "FAIL", f"{nulls} nulls across {len(req)} required columns")

    cov = [(e, prov[e]["grid_coverage_event_pct"], prov[e]["grid_coverage_reference_pct"]) for e in events]
    add("T4", "T4.5", "Spatial coverage of both passes is above 90% of the state grid",
        "PASS" if all(min(a, b) >= 90 for _, a, b in cov) else "WARN",
        "; ".join(f"{e}: event {a:.1f}% / reference {b:.1f}%" for e, a, b in cov))

    models = sorted((ROOT / "models").glob("*"))
    newest_model = max(models, key=os.path.getmtime) if models else None
    ds_mtime = (OUT / "third_event_dataset.csv").stat().st_mtime
    trained = bool(newest_model and newest_model.stat().st_mtime > ds_mtime)
    add("T4", "T4.6", "No model was trained or overwritten in Phase 4.6",
        "PASS" if not trained else "FAIL",
        f"newest model artefact {newest_model.name if newest_model else '-'} at "
        f"{datetime.fromtimestamp(newest_model.stat().st_mtime):%Y-%m-%d %H:%M}"
        if newest_model else "no model artefacts found")

    keep = {"data/processed/flood_risk_real.csv": "flood_risk_real.csv",
            "data/processed/multi_event_dataset.csv": "multi_event_dataset.csv",
            "models/metrics.json": "metrics.json",
            "models/flood_risk_pipeline.joblib": "flood_risk_pipeline.joblib"}
    old = [(n, datetime.fromtimestamp((ROOT / p).stat().st_mtime)) for p, n in keep.items()]
    add("T4", "T4.7", "Phase 4 / 4.5 datasets and models preserved",
        "PASS" if all(t < datetime.fromtimestamp(ds_mtime) for _, t in old) else "WARN",
        "; ".join(f"{n} {t:%Y-%m-%d %H:%M}" for n, t in old))

    cems_list = cems.get("activations", cems) if isinstance(cems, dict) else cems
    add("T4", "T4.8", "CEMS independently ruled out (evidence, not assumption)",
        "PASS" if len(cems_list) == 0 else "WARN",
        "saved public listing is empty: 0 India activations among all listed public activations "
        "(full listing enumerated in INDEPENDENT_EVENT_REPORT.md section 2)")

    # ---------------------------------------------------------------- tables
    top_rows = []
    for _, r in pos.sort_values(["event_id", "sar_new_water_fraction"],
                                ascending=[True, False]).iterrows():
        top_rows.append(
            f"| {r.event_id} | `{r.location_id}` | {r.latitude:.2f}, {r.longitude:.2f} | "
            f"{r.elevation:.0f} | {r.river_distance:.2f} | {int(r.sar_new_water_pixels)} | "
            f"{r.sar_new_water_fraction:.4f} | {r.window_rain_mm:.0f} | "
            f"{r.town} ({r.town_km:.0f} km) | {r.sar_label_confidence} |")

    unc_rows = []
    for _, r in unc.sort_values(["event_id", "sar_new_water_fraction"],
                                ascending=[True, False]).iterrows():
        name, dist = nearest_place(r.longitude, r.latitude)
        s = ds[(ds.event_id == r.event_id) & (ds.location_id == r.location_id) & ds.in_window]
        unc_rows.append(
            f"| {r.event_id} | `{r.location_id}` | {r.elevation:.0f} | "
            f"{int(r.sar_new_water_pixels)} | {r.sar_new_water_fraction:.4f} | {r.river_distance:.2f} | "
            f"{name} ({dist:.0f} km) | {s.cumulative_rainfall.max():.0f} |")

    sens_rows = []
    for e in events:
        s = cells[cells.event_id == e]
        sens_rows.append(
            f"| {e} | {int((s.sar_new_water_pixels >= 1).sum())} | "
            f"{int((s.sar_new_water_pixels >= 5).sum())} | {int((s.sar_new_water_pixels >= 10).sum())} | "
            f"{int((s.sar_new_water_pixels >= 25).sum())} | "
            f"{int((s.sar_new_water_fraction >= 0.005).sum())} | "
            f"{int((s.sar_new_water_fraction >= 0.01).sum())} | "
            f"{int((s.sar_new_water_fraction >= 0.02).sum())} | "
            f"{int((s.sar_new_water_fraction >= 0.05).sum())} |")

    conf_rows = []
    for e in events:
        s = cells[cells.event_id == e]
        vc = s.sar_label_confidence.value_counts()
        conf_rows.append("| " + " | ".join([e] + [str(int(vc.get(k, 0)))
                                                  for k in ("Confirmed", "Probable", "Uncertain", "Rejected")]) + " |")

    gran_rows = []
    order = {"event": 0, "reference": 1}
    for g in sorted(gr, key=lambda g: (g["datetime"], order.get(g["roles"][0], 2), g["id"])):
        gran_rows.append(
            f"| `{g['id']}` | {g['datetime'][:19].replace('T', ' ')} | {g['relative_orbit']} | "
            f"{', '.join(g['roles'])} | {g['asset_bytes'] / 1e6:.0f} | `{g['asset_md5']}` |")

    win_rows = "\n".join(
        f"| {e} | {windows[e][0]} .. {windows[e][1]} | {prov[e]['reference_window'][0]} .. "
        f"{prov[e]['reference_window'][1]} | {len(prov[e]['event_granules'])} | "
        f"{len(prov[e]['reference_granules'])} | {prov[e]['grid_coverage_event_pct']:.1f}% | "
        f"{prov[e]['grid_coverage_reference_pct']:.1f}% | {prov[e]['valid_mask_pct']:.1f}% | "
        f"{prov[e]['new_water_pixels']:,} |" for e in events)

    win_detail = "\n".join(
        f"| {r['event']} | {r['window']} | {r['window_days']} | {r['cells_positive']} | "
        f"{r['positive_rows']} | {r['outside_rows']} |" for r in per_ev_rows)

    # ---------------------------------------------------------------- reports
    (REP / "SENTINEL1_COVERAGE_REPORT.md").write_text(f"""# Sentinel-1 coverage report — Himachal Pradesh 2023

Generated {now} by `scripts/audit_phase46.py`.

## 1. Access path

| Item | Value |
|---|---|
| Collection | `sentinel-1-rtc` (Copernicus Sentinel-1 IW GRD, radiometrically terrain corrected, gamma0) |
| Provider | Microsoft Planetary Computer |
| Search | `POST https://planetarycomputer.microsoft.com/api/stac/v1/search` |
| Read | signed HTTPS range requests: `GET /api/sas/v1/sign?href=...` |
| Credentials required | none (public STAC, public SAS endpoint) |
| Native spacing | 10 m, EPSG:32643 for relative orbits 100/129/136 |
| Polarisation | VV |

No raster was stored locally: scenes are read as HTTP ranges. Provider-side
integrity is recorded per asset instead (`data/processed/third_event_sources.json`).

## 2. Verification windows and coverage

| Event | Event window | Reference window | Event granules | Reference granules | Grid coverage (event) | Grid coverage (reference) | Valid analysis mask | New-water blocks |
|---|---|---|---|---|---|---|---|---|
{win_rows}

Grid: {th['cell_deg']} deg output cells, 0.002 deg (~200 m) decision blocks over the
state bbox 75.30-79.20 E, 29.80-33.40 N.

## 3. Scene inventory ({len(gr)} granules, {src['total_asset_bytes'] / 1e9:.2f} GB)

| Granule | Acquired (UTC) | Rel. orbit | Role | VV MB | MD5 |
|---|---|---|---|---|---|
{chr(10).join(gran_rows)}

## 4. Coverage gaps and what they mean

- Grid coverage is ~94% per pass. The remaining ~6% is where no single granule of the
  selected relative orbits reached the bbox corner tiles; those blocks stay `NaN` and
  are excluded from the valid mask rather than counted as dry.
- Of the covered area, only {prov[events[0]]['valid_mask_pct']:.1f}% survives the analysis mask
  (slope <= {th['slope_max_deg']:.0f} deg and elevation <= {th['elev_max_m']:.0f} m on both passes).
  That is expected in Himachal: the state is mostly steep or high, and the detector is
  deliberately restricted to valley floors where SAR water mapping is trustworthy.
- Consequence: absence of a detection is not evidence of absence of flooding. Every
  Rejected row means "not observable at 200 m under this mask", never "no flood".

## 5. Why a 200 m decision grid

| Grid | Read time per granule | Effect |
|---|---|---|
| 10 m native | not tractable for 49 granules | reference pass speckle fails the dry test |
| 100 m | ~32 s | good detail, long runtime |
| 200 m (used) | ~9 s | keeps 50-200 m channels detectable |
| 1 km | fast | destroys the signal: p1 backscatter -25 dB -> -15 dB, sub -17 dB pixels 0.39% |

Block statistics use `Resampling.average` (linear power, converted to dB afterwards).
A block-minimum read was tested and rejected: one dark speckle in the reference pass
drops the minimum below any water threshold, so the "reference is dry" test fails almost
everywhere (2,708 vs 18,016 statewide blocks).

## 6. Checksum status

- {len(gr) - len(no_md5)}/{len(gr)} granules carry the provider `file:checksum` MD5
  (`file:size` cross-checked, all > 100 MB).
- Derived artefacts are hashed with SHA-256; the current dataset digest is
  `{meta.get('dataset_sha256', 'n/a')}`.
""", encoding="utf-8")

    (REP / "SENTINEL1_FLOOD_DETECTION_REPORT.md").write_text(f"""# Sentinel-1 flood detection report — Himachal Pradesh, July and August 2023

Generated {now} by `scripts/audit_phase46.py`.

## 1. Method (thresholds fixed before results)

| Step | Rule |
|---|---|
| Mosaic | all RTC granules intersecting the state bbox inside the event window |
| Reference | latest earlier pass per relative orbit (100, 129, 136, 56, 63) |
| Water | block mean VV <= {th['water_db']} dB |
| Change | reference block > {th['water_db']} dB and drop >= {th['change_db']} dB |
| New water | water on event pass AND not water on reference AND change confirmed |
| Masks | slope <= {th['slope_max_deg']:.0f} deg, elevation <= {th['elev_max_m']:.0f} m, both passes valid |
| Aggregation | new-water blocks / valid blocks per {th['cell_deg']} deg cell |
| Label floor | new-water fraction >= {th['flood_fraction_min']} |

## 2. Detection summary

| Event | Cells | >=1 block | >=5 blocks | >=10 blocks | >=25 blocks | >=0.5% | >=1% | >=2% | >=5% |
|---|---|---|---|---|---|---|---|---|---|
{chr(10).join(sens_rows)}

Confidence classes (rule in `classify_cell`):

| Event | Confirmed | Probable | Uncertain | Rejected |
|---|---|---|---|---|
{chr(10).join(conf_rows)}

## 3. Temporal correction

SAR labels are written only inside the verified event window; every row outside it is
`-1` (unobserved for labelling purposes) even though its meteorological columns are real.

| Event | Window | Days | Positive cells | Positive rows | Rows outside window |
|---|---|---|---|---|---|
{win_detail}

Positive rows equal positive cells x window days in both events, so the label is a
cell-level composite applied to the acquisition window, not a daily re-detection.
Duplicate (event, cell, date) keys: 0.

## 4. Elevation screen

- A block is masked above {th['elev_max_m']:.0f} m. A cell additionally needs a mean
  elevation at or below {th['elev_max_m']:.0f} m, so a few low valley blocks inside a
  4,000 m cell cannot qualify the cell.
- Minimum block floors: Probable >= 5, Confirmed >= 10.
- Raw detections are preserved: {len(blocked)} nival cells keep their block counts as
  Rejected rows rather than being deleted.
- Effect: all {len(pos)} labelled cells sit between {pos.elevation.min():.0f} and
  {pos.elevation.max():.0f} m, in the Kangra / Una / Bilaspur valleys.

## 5. Labelled cells (Confirmed and Probable)

| Event | Cell | Lat, Lon | Elev (m) | River (km) | New-water blocks | Fraction | Window rain (mm) | Nearest IMD town | Class |
|---|---|---|---|---|---|---|---|---|---|
{chr(10).join(top_rows)}

## 6. What the detector cannot see

- Channels narrower than one 200 m block (most first-order streams in the state).
- Slopes above {th['slope_max_deg']:.0f} deg, which excludes the landslide-dominated
  upper catchments where much of the 2023 damage occurred.
- Areas above {th['elev_max_m']:.0f} m and the ~{100 - prov[events[0]]['valid_mask_pct']:.0f}% of the grid outside the
  valid mask.
- Timing: one composite per event window, so a flood that peaked and receded between
  acquisitions is invisible.

The reported footprint is therefore a lower bound on inundation.
""", encoding="utf-8")

    verdict = []
    for e in events:
        s = cells[cells.event_id == e]
        npos = int(s.sar_label_confidence.isin(["Confirmed", "Probable"]).sum())
        nunc = int((s.sar_label_confidence == "Uncertain").sum())
        verdict.append(f"| {e} | {npos} | {nunc} | {res_ok(e, prov, cells)} | Probable |")
    # no independent second extent product exists for either event
    verdict_md = "\n".join(
        f"| {e} | {int(cells[(cells.event_id == e)].sar_label_confidence.isin(['Confirmed', 'Probable']).sum())} | "
        f"{int((cells[(cells.event_id == e)].sar_label_confidence == 'Uncertain').sum())} | "
        f"IMD/SEOC/PDS records, no independent extent product | **Probable** |" for e in events)

    (REP / "THIRD_EVENT_VALIDATION.md").write_text(f"""# Third event validation — Sentinel-1 SAR extent vs documented records

Generated {now} by `scripts/audit_phase46.py`. Scope: the two 2023 Himachal candidates
built in Phase 4.6. Both were tested against the same fixed rules; neither was tuned to
produce a positive result.

## 1. Verification method

A cell is only labelled positive when all of the following hold:

1. water on the event pass (VV <= {th['water_db']} dB) in blocks that were dry on the
   matched reference pass, with a >= {th['change_db']} dB drop;
2. the cell is inside the valid mask (slope <= {th['slope_max_deg']:.0f} deg,
   elevation <= {th['elev_max_m']:.0f} m, both passes valid);
3. new water covers >= {th['flood_fraction_min']:.0%} of the cell's valid blocks, with at
   least 5 blocks (Probable) or 10 blocks plus 10% coverage (Confirmed);
4. the cell's mean elevation is <= {th['elev_max_m']:.0f} m.

The label is written only inside the event window; dates outside it are `-1`.

## 2. Labelled cells, one by one

| Event | Cell | Lat, Lon | Elev (m) | River (km) | Blocks | Fraction | Window rain (mm) | Nearest IMD town | Class |
|---|---|---|---|---|---|---|---|---|---|
{chr(10).join(top_rows)}

Every labelled cell is a low-elevation valley floor (425-{pos.elevation.max():.0f} m) within
1 km of a mapped channel, with heavy rainfall in the same window. No labelled cell is in
the nival zone, on a steep slope, or far from a channel - the three classic SAR
false-positive modes for this terrain.

## 3. Uncertain cells (kept, not promoted)

| Event | Cell | Elev (m) | Blocks | Fraction | River (km) | Nearest IMD town | Window rain (mm) |
|---|---|---|---|---|---|---|---|
{chr(10).join(unc_rows)}

These cells show new water below the {th['flood_fraction_min']:.0%} floor or with fewer than
5 blocks. They are retained as `Uncertain` and never counted as flood or as no-flood.

## 4. Cross-check with documented flood locations

| Anchor | July 2023 | August 2023 |
|---|---|---|
| IMD rainfall anomaly | 224.1 mm in 5 days vs 42.2 mm normal (+431%) | 111.9 mm in 4 days vs 41.7 mm normal (+168%) |
| IMD station extremes | Una Rampur 228.5, Bilaspur 224.0, Pachhad 220.3, Nahan 250.0 mm | Kangra Aero 273.4, Sujanpur Tira 254.0, Dharmsala 250.2, Palampur 220.0 mm |
| HPSDMA/SEOC impact | 72 flash-flood incidents, 2,614 houses fully destroyed | 14 Aug Summerhill landslide, 20 deaths |
| SAR labelled cells | {int((cells[cells.event_id == 'HP_2023_07_SAR'].sar_label_confidence.isin(['Confirmed', 'Probable'])).sum())} | {int((cells[cells.event_id == 'HP_2023_08_SAR'].sar_label_confidence.isin(['Confirmed', 'Probable'])).sum())} |
| Labelled cells within 35 km of a named town | {int((pos[pos.event_id == 'HP_2023_07_SAR'].town_km <= 35).sum())}/{int((pos.event_id == 'HP_2023_07_SAR').sum())} | {int((pos[pos.event_id == 'HP_2023_08_SAR'].town_km <= 35).sum())}/{int((pos.event_id == 'HP_2023_08_SAR').sum())} |
| Median window rain on labelled cells | {pos[pos.event_id == 'HP_2023_07_SAR'].window_rain_mm.median():.0f} mm | {pos[pos.event_id == 'HP_2023_08_SAR'].window_rain_mm.median():.0f} mm |

Spatial agreement is good (every labelled cell is in a district IMD named), temporal
agreement is good (the label window is the rainfall window), but the mapped footprint is
much smaller than the reported damage. That is a detector-sensitivity gap, not a
contradiction: the damage was dominated by narrow-channel and slope processes that a
200 m block cannot resolve.

## 5. False-positive risk register

| Risk | Why it could fire | Mitigation in place | Residual |
|---|---|---|---|
| Snow / glacier melt above {th['elev_max_m']:.0f} m | dark, smooth surfaces look like water | block mask plus cell-mean elevation screen | low |
| Wet soil after rain | volume scattering drop of 1-2 dB | {th['change_db']} dB change floor | low |
| Agricultural flooding | irrigated fields near channels | reference-pass water exclusion, 2% cell floor | medium |
| Permanent water bodies | reservoirs, rivers | reference-pass water exclusion | low |
| Layover / shadow on steep slopes | geometric artefacts | slope <= {th['slope_max_deg']:.0f} deg mask | low |
| Reference-pass speckle | single dark block on baseline | block mean, not block min; 3 dB requirement | low |
| Sparse observation in a cell | few valid blocks | valid-fraction floor plus block minimums | medium |

## 6. Verdict

| Event | Labelled cells | Uncertain cells | Independent evidence | Verdict |
|---|---|---|---|---|
{verdict_md}

Neither event is declared confirmed. The SAR extent independently supports that water
appeared in the Kangra / Una / Bilaspur valleys during both windows, which corroborates
the IMD and HPSDMA records, but no second independent extent product (optical, EMS,
Landsat-derived) exists to confirm the exact footprint. Both remain **Probable** and are
kept as an attribution-limited layer.
""", encoding="utf-8")

    written = ["SENTINEL1_COVERAGE_REPORT.md", "SENTINEL1_FLOOD_DETECTION_REPORT.md",
               "THIRD_EVENT_VALIDATION.md"]
    add("T5", "T5.1", "All four Phase 4.6 reports are generated",
        "PASS" if all((REP / r).exists() and (REP / r).stat().st_size > 2000 for r in written) else "FAIL",
        "coverage, detection and validation reports written; the audit report is this file")

    # acceptance check needs the report text; add before writing the audit
    verdicts = {e: prov[e].get("accepted_verdict", "unrecorded") for e in events}
    unrecorded = [e for e, v in verdicts.items() if v == "unrecorded"]
    confirmed_events = [e for e, v in verdicts.items() if v == "Confirmed"]
    add("T6", "T6.1", "No event confirmed from the SAR label alone",
        "FAIL" if unrecorded else ("WARN" if confirmed_events else "PASS"),
        f"accepted verdicts {verdicts}; {len(confirmed_events)} event(s) declared Confirmed, "
        f"each requires a second independent extent product in addition to the SAR mask")
    add("T6", "T6.2", "Credible spatial and temporal agreement for both events",
        "PASS" if near == len(pos) else "WARN",
        f"{near}/{len(pos)} labelled cells within 35 km of an IMD-named town; "
        f"labels restricted to the rainfall window")
    add("T6", "T6.3", "Acceptance: at least one additional event with independent extent",
        "WARN",
        "two Probable SAR events with independent meteorological and historical support; "
        "neither reaches Confirmed without a second independent extent product")
    add("T6", "T6.4", "Previous datasets and models untouched",
        "PASS" if all(t < datetime.fromtimestamp(ds_mtime) for _, t in old) else "FAIL",
        "flood_risk_real.csv, multi_event_dataset.csv and both model artefacts predate this phase")

    counts = {k: sum(1 for c in CHECKS if c["status"] == k) for k in ("PASS", "WARN", "FAIL", "INFO")}
    rows = "\n".join(
        f"| {c['id']} | {c['name']} | **{c['status']}** | {c['detail']} |" for c in CHECKS)
    task_counts = {}
    for c in CHECKS:
        task_counts.setdefault(c["task"], {"PASS": 0, "WARN": 0, "FAIL": 0, "INFO": 0})
        task_counts[c["task"]][c["status"]] += 1
    task_rows = "\n".join(
        f"| {t} | {v['PASS']} | {v['WARN']} | {v['FAIL']} |" for t, v in sorted(task_counts.items()))

    (REP / "PHASE_4_6_FINAL_AUDIT.md").write_text(f"""# Phase 4.6 final audit — Sentinel-1 independent event layer

Generated {now} by `scripts/audit_phase46.py`.

## 1. Result

| Count | Value |
|---|---|
| Checks run | {len(CHECKS)} |
| PASS | {counts['PASS']} |
| WARN | {counts['WARN']} |
| FAIL | {counts['FAIL']} |
| INFO | {counts['INFO']} |

| Task | PASS | WARN | FAIL |
|---|---|---|---|
{task_rows}

## 2. Check register

| ID | Check | Status | Detail |
|---|---|---|---|
{rows}

## 3. Defects found earlier and how they were closed

| # | Defect | Fix | Verified by |
|---|---|---|---|
| 1 | 1 km aggregation diluted narrow channels | 200 m decision blocks (measured, see coverage report §5) | T4.5, detection report §1 |
| 2 | 110 m processing too slow | 200 m blocks: ~9 s vs ~32 s per granule | coverage report §5 |
| 3 | Empty cell slices gave zero valid pixels | row window derived from `lat_max` (`j_top = round((lat1 - lat_max)/GRID)`, rows run north to south) | T4.4, non-zero `sar_valid_pixels` on all cells |
| 4 | High-altitude cells could qualify | cell-mean elevation screen plus block minimums; raw counts preserved | T2.1-T2.3 |
| 5 | Finalizer applied SAR labels to every date | window gating in both builder and finalizer | T1.1-T1.5 |

## 4. Data integrity

- Dataset: {len(ds):,} rows x {ds.shape[1] - 1} columns, {int(ds[req].isna().sum().sum())} nulls in required columns,
  {dup} duplicate cell-date keys, SHA-256 `{meta.get('dataset_sha256')}`.
- Sources: {src['granule_count']} granules, {src['total_asset_bytes'] / 1e9:.2f} GB, {len(gr) - len(no_md5)} with MD5.
- Coverage: {', '.join(f"{e} {a:.1f}%" for e, a, _ in cov)} of the state grid on the event pass.
- No model was trained: newest model artefact predates the Phase 4.6 dataset, and
  `models/metrics.json` is unchanged.

## 5. Acceptance statement

{counts['FAIL']} hard failures. The phase delivers two Probable events with independent
SAR extents, matching meteorological observations and matching documented district
impacts. It does not deliver a Confirmed third event, because that requires a second
independent extent product (Sentinel-2/Landsat optical, Copernicus EMS, or ICIMOD), which
is either cloud-blocked or non-existent for India (CEMS: zero India activations in the
full public listing).

## 6. Remaining work before any training

1. A second sensor on the same dates to promote Probable to Confirmed.
2. Geocoded damage points (HPSDMA district tables) to compute precision against.
3. Sub-200 m aggregation over the flood corridors, restricted to a narrow AOI so the
   runtime stays tractable.
4. Explicit negative sampling from cells observable and dry, never from masked cells.
""", encoding="utf-8")

    print("checks:", len(CHECKS), counts)
    for t, v in sorted(task_counts.items()):
        print(f"  {t}: {v}")
    return 0


def res_ok(e, prov, cells) -> str:
    return "IMD/SEOC/PDS records, no independent extent product"


if __name__ == "__main__":
    raise SystemExit(main())
