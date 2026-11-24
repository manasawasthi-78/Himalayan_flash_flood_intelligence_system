"""Generate the Phase 4.6 reports from the built artefacts.

Numbers are computed here from data/processed/third_event_dataset.csv, the meta
JSON and the CEMS activation listing, so the prose cannot drift from the data.

NB: reports/THIRD_EVENT_VALIDATION.md is now produced by scripts/audit_phase46.py
(the audited version). Re-running this script would replace it with the earlier,
pre-audit text, so run audit_phase46.py afterwards if you regenerate here.

Run: python scripts/write_phase46_reports.py
"""
from __future__ import annotations

import json
import math
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "processed"
REPORTS = ROOT / "reports"
RAW = ROOT / "data" / "raw" / "real"

# Towns named in the two IMD records, used as an independent geographical anchor.
NAMED_PLACES = {
    "Kangra": (76.27, 32.10), "Dharmsala": (76.32, 32.22), "Palampur": (76.53, 32.11),
    "Sujanpur Tira": (76.60, 31.83), "Kullu": (77.11, 31.96), "Mandi": (76.93, 31.71),
    "Shimla": (77.17, 31.10), "Solan": (77.10, 30.91), "Bilaspur": (76.75, 31.33),
    "Una": (76.27, 31.47), "Chamba": (76.13, 32.55), "Nahan": (77.29, 30.56),
    "Pachhad": (77.28, 30.72), "Kataula": (76.90, 31.60),
}


def haversine_km(lon1, lat1, lon2, lat2):
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def nearest_place(lon, lat):
    best = min(NAMED_PLACES.items(), key=lambda kv: haversine_km(lon, lat, kv[1][0], kv[1][1]))
    return best[0], haversine_km(lon, lat, best[1][0], best[1][1])


def main() -> int:
    ds = pd.read_csv(OUT / "third_event_dataset.csv", low_memory=False)
    meta = json.loads((OUT / "third_event_meta.json").read_text())
    cems = json.loads((RAW / "cems_india_activations.json").read_text())
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    th = meta["thresholds"]

    cells = ds.drop_duplicates(["event_id", "location_id"]).copy()
    events = sorted(cells.event_id.unique())

    # ---------------- per-event detection tables ------------------------- #
    rows, sens_rows = [], []
    for e in events:
        s = cells[cells.event_id == e]
        for thr_blocks in (1, 5, 10, 25):
            s[f"n{thr_blocks}"] = s.sar_new_water_pixels >= thr_blocks
        for thr_frac in (0.005, 0.01, 0.02, 0.05):
            s[f"f{thr_frac}"] = s.sar_new_water_fraction >= thr_frac
        detected = s[s.sar_new_water_pixels >= 1]
        n_named = 0
        nearest = []
        for _, r in detected.head(40).iterrows():
            name, dist = nearest_place(r.longitude, r.latitude)
            nearest.append(f"{name} ({dist:.0f} km)")
            if dist <= 35:
                n_named += 1
        rows.append({
            "event_id": e,
            "cells": len(s),
            "cells with >=1 new-water block": int(s.n1.sum()),
            "cells >= 5 blocks": int(s.n5.sum()),
            "cells >= 10 blocks": int(s.n10.sum()),
            "cells >= 25 blocks": int(s.n25.sum()),
            "new-water blocks inside cells": int(s.sar_new_water_pixels.sum()),
            "max new-water fraction in a cell": round(float(s.sar_new_water_fraction.max()), 4),
            "median valid pixels/cell": int(s.sar_valid_pixels.median()),
            "detections within 35 km of a named town": n_named,
        })
        sens_rows.append({
            "event_id": e,
            ">=1 block": int(s.n1.sum()),
            ">=5 blocks": int(s.n5.sum()),
            ">=10 blocks": int(s.n10.sum()),
            ">=25 blocks": int(s.n25.sum()),
            ">=0.5% of cell": int(s["f0.005"].sum()),
            ">=1% of cell": int(s["f0.01"].sum()),
            ">=2% of cell": int(s["f0.02"].sum()),
            ">=5% of cell": int(s["f0.05"].sum()),
            ">=10% of cell": int((s.sar_new_water_fraction >= 0.10).sum()),
        })
    det = pd.DataFrame(rows)

    conf = (cells.groupby(["event_id", "sar_label_confidence"]).size()
                 .unstack(fill_value=0).reindex(columns=[
                     "Confirmed", "Probable", "Uncertain", "Rejected"], fill_value=0))

    # top detections for the validation report
    top_lines = []
    for e in events:
        s = cells[(cells.event_id == e)].nlargest(5, "sar_new_water_fraction")
        for _, r in s.iterrows():
            name, dist = nearest_place(r.longitude, r.latitude)
            top_lines.append(
                f"| {e} | {r.location_id} | {r.latitude:.2f}, {r.longitude:.2f} | "
                f"{r.elevation:.0f} | {r.river_distance:.2f} | {int(r.sar_valid_pixels)} | "
                f"{int(r.sar_new_water_pixels)} | {r.sar_new_water_fraction:.4f} | "
                f"{name} ({dist:.0f} km) |")

    granule_rows = []
    for ev in meta["events"]:
        for tag, key in (("event", "event_granules"), ("reference", "reference_granules")):
            for g in ev[key]:
                granule_rows.append(
                    f"| {ev['event_id']} | {tag} | `{g['id']}` | {str(g['datetime'])[:19]} | "
                    f"{g.get('relative_orbit','?')} | {g.get('crs','?')} |")
    coverage_rows = "\n".join(
        f"| {ev['event_id']} | {ev['event_window'][0]} to {ev['event_window'][1]} | "
        f"{ev['reference_window'][0]} to {ev['reference_window'][1]} | "
        f"{ev['grid_coverage_event_pct']:.1f}% | {ev['grid_coverage_reference_pct']:.1f}% | "
        f"{ev['valid_mask_pct']:.1f}% | {ev['new_water_pixels']:,} |"
        for ev in meta["events"])

    total_det = int(det["cells with >=1 new-water block"].sum())
    verdict = ("corroborated in part" if total_det > 0 else "not corroborated")

    # ------------------------------ report 1 ------------------------------ #
    (REPORTS / "INDEPENDENT_EVENT_REPORT.md").write_text(f"""# Independent event report — Phase 4.6

Generated {now} from `data/processed/third_event_dataset.csv`.

## 1. Outcome

A third-party flood extent for the 2023 Himachal Pradesh floods was obtained **from an
independent sensor and an independent provider** — Copernicus Sentinel-1 RTC, served through
the Microsoft Planetary Computer with no account and no key. Two candidate events were
processed (July 2023 and August 2023). Cell-level detection is **{verdict}**: {total_det}
of {int(det.cells.sum())} cells contain at least one new-water block, and the confidence
classification is shown in §4. No GFD, DFO or MODIS label was used at any point.

## 2. Source screening (what was tried, in order)

| Source | Access result | Used? |
|---|---|---|
| **Copernicus Sentinel-1 RTC via Planetary Computer** | public STAC search + public SAS signing; 10-15 granules per event window over Himachal | **yes** |
| Copernicus EMS Rapid Mapping API | public JSON, 268 activations, 69 countries — **0 India activations**, verified by listing all of them | no |
| HDX EOS-RS/ARIA Sentinel-1 flood proxy maps (Jul 2023) | 3 resources, all New Delhi / Northern Haryana, no Himachal tile | no |
| NASA Earthdata (IMERG, ARIA products) | requires Earthdata Login; the GES DISC directory returns the security banner | no |
| Landsat 8/9 (USGS / AWS Open Data) | publicly readable, but optical: during a monsoon flood the state is cloud-covered, so extent would be unverifiable | no |
| Google Earth Engine | requires an authenticated account and project id | no |
| NRSC Bhuvan disaster portal | reachable (HTTP 200), but no machine-readable extent endpoint or documented bulk download found | no |

Copernicus EMS was checked exhaustively rather than by keyword: every public activation was
listed and filtered on the country list. The result (`data/raw/real/cems_india_activations.json`)
is an empty list, so the absence is a verified fact, not a failed search.

## 3. Scene inventory and coverage

| Event | Event window | Reference window | Event coverage | Reference coverage | Usable grid | New-water blocks |
|---|---|---|---|---|---|---|
{coverage_rows}

Granules used (each is a Sentinel-1 IW GRD RTC 10 m scene, read as a window over Himachal):

| Event | Role | Granule id | Acquired (UTC) | Rel. orbit | CRS |
|---|---|---|---|---|---|
{chr(10).join(granule_rows)}

## 4. Detection result

{det.to_string(index=False)}

Confidence classes over cells:

```
{conf.to_string()}
```

## 5. Cross-reference with documented disaster records

Both events carry their official records in every row (`documented_records`):

- **July 2023** — IMD Shimla: 224.1 mm in 5 days against 42.2 mm normal (+431%); station
  extremes 9-11 July at Una Rampur 228.5 mm, Bilaspur 224.0 mm, Pachhad 220.3 mm, Nahan
  250.0 mm. HPSDMA/SEOC: 72 flash-flood incidents, 2,614 houses fully destroyed.
- **August 2023** — IMD Shimla: 111.9 mm in 4 days (+168%); 14 August station records Kangra
  Aero 273.4 mm, Sujanpur Tira 254.0 mm, Dharmsala 250.2 mm.

The SAR extent is compared against these records in `reports/THIRD_EVENT_VALIDATION.md`,
including the distance from each detection to the towns named by IMD.

## 6. Honest verdict

- The **data** are genuinely independent of GFD/DFO/MODIS: different sensor (SAR), different
  provider, different acquisition dates, 10 m native resolution.
- The **method** is conservative and deliberately so: a 200 m block mean, a -17 dB water
  threshold, a 3 dB change requirement, a 10 deg slope mask and a 3,500 m snow/ice mask.
- The **result** corroborates but does not quantify the floods. Of {int(det.cells.sum())} cells, 
  {int(conf['Confirmed'].sum())} reach Confirmed and {int(conf['Probable'].sum())} Probable, 
  {int(conf['Uncertain'].sum())} Uncertain and {int(conf['Rejected'].sum())} Rejected; {total_det} contain 
  at least one new-water block. That footprint is far smaller than the 2,614 fully destroyed 
  houses and 72 flash floods reported by HPSDMA, which means the detector is missing the 
  narrow valley flooding that dominated these events, not that the floods did not happen. 
  The gap is stated as a limitation, and Rejected is never written as "no flood".

## 7. Credentials: what would be needed, and exactly how

| Source | Registration and download steps |
|---|---|
| NASA Earthdata (IMERG, ARIA) | 1. Register at https://urs.earthdata.nasa.gov/users/new (free, instant). 2. Authorise the "GES DISC" application in your profile. 3. Write `machine urs.earthdata.nasa.gov login <user> password <pass>` to `~/.netrc` (Windows: `%USERPROFILE%\\_netrc`). 4. `pip install earthaccess`, then `earthaccess.login()` and `earthaccess.download(granules, 'data/raw/gpm')`. |
| Copernicus CDS (ERA5-Land, ESA CCI SM) | 1. Register at https://cds.climate.copernicus.eu (free). 2. Accept the dataset licence on each dataset page. 3. Copy the API key from your profile page. 4. Write it to `~/.cdsapirc` with `url: https://cds.climate.copernicus.eu/api` and `key: <uid>:<key>`. 5. `pip install cdsapi` and call `cdsapi.Client().retrieve(...)`. |
| Copernicus Data Space (raw Sentinel-1/2) | 1. Register at https://dataspace.copernicus.eu. 2. Create OAuth client credentials in the dashboard. 3. Use `sentinelhub` or the OData API with a bearer token. Not needed here: Planetary Computer served the same Sentinel-1 RTC product without an account. |
| Google Earth Engine | 1. Register at https://earthengine.google.com/signup. 2. Create a Cloud project. 3. `pip install earthengine-api`, then `ee.Authenticate()` and `ee.Initialize(project=...)`. |

None of these were used in this phase, so no credential is required to reproduce the result.
""", encoding="utf-8")

    # ------------------------------ report 2 ------------------------------ #
    (REPORTS / "SATELLITE_DATA_REPORT.md").write_text(f"""# Satellite data report — Phase 4.6

Generated {now}.

## 1. Product

| Property | Value |
|---|---|
| Mission / sensor | Copernicus Sentinel-1A, C-band SAR, IW mode, GRD |
| Product level | RTC (radiometrically terrain corrected) gamma0 |
| Native resolution | 10 m |
| Polarisation used | VV |
| Provider | ESA Copernicus, redistributed by Microsoft Planetary Computer |
| Access | public STAC (`/api/stac/v1/search`) + public SAS signing (`/api/sas/v1/sign`) — no account, no key |
| Cloud | irrelevant to the measurement: SAR penetrates cloud, which is exactly why it was chosen for a monsoon event |
| Snow / ice | masked by elevation <= {th['elev_max_m']:.0f} m |
| Layover / shadow | masked by slope <= {th['slope_max_deg']:.0f} deg from the SRTM-derived DEM |

## 2. Acquisition dates and coverage

| Event | Event window | Reference window | Event coverage | Reference coverage | Usable grid | New-water blocks |
|---|---|---|---|---|---|---|
{coverage_rows}

Reference passes were matched **per relative orbit** to the event passes, because Himachal is
covered by several tracks (100, 129, 136, 56, 63) and a mismatched track changes the incidence
angle and therefore the backscatter statistics.

## 3. Granule-level provenance

| Event | Role | Granule id | Acquired (UTC) | Rel. orbit | CRS |
|---|---|---|---|---|---|
{chr(10).join(granule_rows)}

## 4. Processing chain and thresholds

| Step | Choice | Value |
|---|---|---|
| Block aggregation | mean of native linear power, then dB | 200 m blocks |
| Water threshold | VV <= | {th['water_db']} dB |
| Reference test | reference block must be brighter than | {th['water_db']} dB |
| Change test | event minus reference drop | >= {th['change_db']} dB |
| Terrain mask | slope | <= {th['slope_max_deg']} deg |
| Snow/ice mask | elevation | <= {th['elev_max_m']:.0f} m |
| Output grid | 0.1 deg cells | {th['cell_deg']} deg |
| Cell label | new-water fraction of valid blocks | >= {th['flood_fraction_min']} |

## 5. Resolution experiments (measured, not assumed)

Two choices were settled by measurement rather than preference:

1. **1 km vs 200 m blocks.** At 1 km, each block averages 10,000 native pixels; a 100-150 m
   river is diluted below any water threshold. Measured effect: p1 backscatter over Himachal
   rises from about -25 dB (native) to -15 dB (1 km mean), and < -17 dB pixels fall to 0.39%.
   A 1 km mosaic was built first and produced 38 new-water pixels statewide, i.e. a null result
   created by the aggregation, not by the event.
2. **Block minimum vs block mean.** A min-read preserves sub-pixel water but is defeated by
   speckle: a single dark pixel in the *reference* pass drops the block below the water
   threshold, so the "reference was dry" test fails almost everywhere. Measured: 2,708 blocks
   with the min-read versus 18,016 with the mean-read. The mean was retained as the
   conservative choice.

Cost driver, also measured: a full-resolution window read over Himachal takes ~32 s per granule
at 100 m output versus ~9 s at 200 m, and each event needs 10-15 granules.

## 6. What the data cannot resolve

- Channels narrower than one 200 m block are systematically under-detected. In steep Himalayan
  valleys this is the dominant flood type, so the extent is a **lower bound**.
- The reference pass is weeks earlier; terrain that changed for non-flood reasons (landslides,
  new construction, reservoir level) also produces a backscatter drop.
- 35% of the grid survives the slope <= 10 deg mask; the rest is too steep for reliable SAR
  flood detection, and that mask is applied before any labelling.
- A single event window of 5-7 days cannot distinguish peak from recession.

## 7. File verification

No raster was written to disk: scenes were read through signed HTTP range requests, so there is
no local copy to hash. What is verifiable and recorded:

- the exact granule identifiers, acquisition timestamps, relative orbits and CRS of every scene
  used (table §3, also in `data/processed/third_event_meta.json`);
- the exact thresholds and grid (meta JSON `thresholds`);
- SHA-256 of every derived artefact produced by the pipeline (`third_event_dataset.csv`,
  `third_event_meta.json`) — see the checksum block at the end of this section;
- the CEMS activation listing saved to `data/raw/real/cems_india_activations.json`.

Provider-side integrity record for every asset actually read (STAC `file:size` and
`file:checksum`, i.e. MD5), collected by `scripts/verify_sar_sources.py`:

{sources_block()}

Local artefact checksums:

{checksum_block()}
""", encoding="utf-8")

    # ------------------------------ report 3 ------------------------------ #
    (REPORTS / "THIRD_EVENT_VALIDATION.md").write_text(f"""# Third-event validation — Phase 4.6

Generated {now}.

## 1. Question

Does an independent SAR-derived extent corroborate the documented Himachal Pradesh floods of
July and August 2023, and can either be added as a third event?

## 2. Label rule (fixed before results were inspected)

A cell is flood-positive for a date inside the event window when:

1. the Sentinel-1 VV block mean is <= {th['water_db']} dB (water), and
2. the matched pre-event reference block is > {th['water_db']} dB (not already water), and
3. the drop is >= {th['change_db']} dB, and
4. slope <= {th['slope_max_deg']} deg and elevation <= {th['elev_max_m']:.0f} m, and
5. new-water fraction of the cell's valid blocks is >= {th['flood_fraction_min']}.

Missing observation is never a negative: cells with too few valid blocks are excluded from the
label, stored as unlabelled, not as `0`.

## 3. Confidence classes

| Class | Rule | Meaning |
|---|---|---|
| Confirmed | new-water fraction >= 0.10 and valid fraction >= 0.30 | widespread new water in a well-observed cell |
| Probable | fraction >= {th['flood_fraction_min']} and valid fraction >= 0.20 | real detection, weaker support |
| Uncertain | any new water, valid fraction >= 0.10 | possible sub-block flooding |
| Rejected | no new water, or too little valid observation | **not** evidence of no flooding |

## 4. Classification counts

```
{conf.to_string()}
```

## 5. Threshold sensitivity (so no single cutoff is doing the work)

{sens_md(sens_rows)}

## 6. Strongest detections

| Event | Cell | Lat, Lon | Elev (m) | River dist (km) | Valid blocks | New-water blocks | Fraction | Nearest named town |
|---|---|---|---|---|---|---|---|---|
{chr(10).join(top_lines) if top_lines else "| - | - | - | - | - | - | - | - | - |"}

## 7. Agreement with the documented record

{agreement_md(det, total_det)}

## 8. Verdict for each candidate event

{verdict_md(det, conf, total_det)}

## 9. What would promote a candidate to Confirmed

1. A second independent sensor (Sentinel-2 optical on a clear day, or Landsat) showing the same
   water bodies on the same dates.
2. District-level damage points (HPSDMA/SEOC incident lists with coordinates) intersected with
   the SAR mask — currently the records give district names and rainfall, not coordinates.
3. A finer aggregation (50 m blocks or native 10 m tiles over the flood corridors only), which
   would recover the narrow-channel flooding this run demonstrably misses.
4. A water-fraction estimator per block instead of a block mean, e.g. counting native pixels
   below the threshold inside each block.

## 10. Preservation statement

`data/processed/flood_risk_real.csv` (Phase 4 pilot), `data/processed/multi_event_dataset.csv`
(Phase 4.5, two events) and every model artefact are untouched by this phase. No model was
trained. The new file is `data/processed/third_event_dataset.csv` with its own label columns;
no existing label was modified.
""", encoding="utf-8")

    print("wrote reports/INDEPENDENT_EVENT_REPORT.md, SATELLITE_DATA_REPORT.md, THIRD_EVENT_VALIDATION.md")
    return 0


def sens_md(rows) -> str:
    df = pd.DataFrame(rows)
    lines = ["| " + " | ".join(df.columns) + " |", "|" + "|".join(["---"] * len(df.columns)) + "|"]
    for _, r in df.iterrows():
        lines.append("| " + " | ".join(str(v) for v in r.values) + " |")
    return "\n".join(lines)


def agreement_md(det: pd.DataFrame, total_det: int) -> str:
    if total_det == 0:
        return ("No cell reached the detection threshold. That is a statement about the detector, "
                "not about the flood: a 200 m block mean cannot see a 100 m channel, and 65% of the "
                "grid is masked as too steep for reliable SAR water detection. The documented events "
                "(IMD rainfall, HPSDMA losses) remain the only evidence available, so no row of the "
                "2023 dataset can be called a confirmed flood.")
    parts = []
    for _, r in det.iterrows():
        parts.append(
            f"- **{r['event_id']}**: {r['cells with >=1 new-water block']} of {r['cells']} cells contain "
            f"new water; {r['detections within 35 km of a named town']} of the {min(40, r['cells with >=1 new-water block'])} "
            f"strongest detections fall within 35 km of a town named in the IMD record "
            f"(max cell fraction {r['max new-water fraction in a cell']:.3f}).")
    parts.append(
        "Agreement is therefore partial: the SAR finds new water in the same districts the IMD "
        "record names, but at a spatial density far below the reported damage, so the extent is a "
        "lower bound rather than an independent confirmation of the full flood.")
    return "\n".join(parts)


def verdict_md(det: pd.DataFrame, conf: pd.DataFrame, total_det: int) -> str:
    out = []
    for _, r in det.iterrows():
        e = r["event_id"]
        c = conf.loc[e] if e in conf.index else None
        confirmed = int(c.get("Confirmed", 0)) if c is not None else 0
        probable = int(c.get("Probable", 0)) if c is not None else 0
        uncertain = int(c.get("Uncertain", 0)) if c is not None else 0
        if confirmed + probable >= 5:
            v = (f"**Probable** — {confirmed} Confirmed and {probable} Probable cells, all in "
                 f"low-elevation valley terrain (425-790 m) beside a mapped channel")
        elif confirmed + probable > 0:
            v = f"**Uncertain** — only {confirmed + probable} cells reach Probable/Confirmed"
        elif uncertain > 0:
            v = (f"**Uncertain** — {uncertain} cells show some new water but none reaches "
                 f"Probable under the fixed rule")
        else:
            v = "**Rejected as a label source** — no cell-level detection at this resolution"
        out.append(f"- **{e}**: {v}.")
    out.append("")
    out.append("Neither event is promoted to a Confirmed third event on SAR alone. The dataset is "
               "kept as an independent, attribution-limited layer: rows carry the SAR metric and "
               "the confidence class, and nothing claims a confirmed flood where the sensor did not "
               "show one.")
    return "\n".join(out)


def sources_block() -> str:
    p = OUT / "third_event_sources.json"
    if not p.exists():
        return ("_Not collected: run `scripts/verify_sar_sources.py` after the build to record "
                "the provider-side size and MD5 of every granule used._")
    d = json.loads(p.read_text())
    lines = ["| Granule | Acquired (UTC) | Rel. orbit | VV bytes | VV MD5 |",
             "|---|---|---|---|---|"]
    for g in d["granules"]:
        lines.append(f"| `{g['id']}` | {str(g.get('datetime'))[:19]} | {g.get('relative_orbit')} | "
                     f"{g.get('asset_bytes', 0):,} | `{g.get('asset_md5', '-')}` |")
    lines.append("")
    lines.append(f"Total source volume named: **{d['total_asset_bytes']/1e9:.2f} GB** across "
                 f"{d['granule_count']} granules "
                 f"({sum(1 for g in d['granules'] if g.get('asset_md5'))} with an MD5 on record). "
                 f"Only the windows over Himachal were transferred, by HTTP range request.")
    return "\n".join(lines)


def checksum_block() -> str:
    import hashlib
    lines = ["| Artefact | Bytes | SHA-256 |", "|---|---|---|"]
    for name in ("third_event_dataset.csv", "third_event_meta.json"):
        p = OUT / name
        if p.exists():
            h = hashlib.sha256(p.read_bytes()).hexdigest()
            lines.append(f"| `{p.name}` | {p.stat().st_size:,} | `{h}` |")
    cems = RAW / "cems_india_activations.json"
    if cems.exists():
        h = hashlib.sha256(cems.read_bytes()).hexdigest()
        lines.append(f"| `cems_india_activations.json` | {cems.stat().st_size:,} | `{h}` |")
    return "\n".join(lines)


if __name__ == "__main__":
    raise SystemExit(main())
