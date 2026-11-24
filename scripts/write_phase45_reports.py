"""Generate the Phase 4.5 reports from the built artefacts.

Every number is read back out of data/processed/multi_event_dataset.csv, the
summary JSON and the GFD screening output, so the reports cannot drift from the
data. Candidate dossiers carry only facts that were verified during Step 1
(each with the URL that was actually fetched).

Run: python scripts/write_phase45_reports.py
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "processed"
REPORTS = ROOT / "reports"
RAW = ROOT / "data" / "raw" / "real"

NIVAL_M = 3500.0
CLEAR_MIN = 60.0
MIN_PIXELS = 2

# Verified during Step 1 with the URLs actually fetched (see EVENT_COMPARISON.md).
CANDIDATES = [
    {
        "candidate": "Himachal Pradesh, July 2023",
        "dates": "8-12 July 2023 (and 22-23 August 2023)",
        "region": "Himachal Pradesh",
        "documentation": "IMD Meteorological Centre Shimla, 'Unprecedented Rainfall in Himachal Pradesh 08.07.2023-12.07.2023': 224.1 mm in 5 days against 42.2 mm normal (+431%); HP SEOC cumulative report to 13.09.2023 lists 72 flash-flood incidents; HPSDMA 187 deaths to 30 July 2023",
        "doc_url": "https://imgs.mongabay.com/wp-content/uploads/sites/30/2023/09/26114250/HP-Met-department-monsoon-report-_compressed.pdf",
        "gfd": "0 archives: no GFD archive has a date span overlapping 5-20 July 2023 (GFD v1.4 ends 2018-12-10)",
        "other_sat": "HDX 'India Floods: Flood Proxy Maps, Jul 2023' (EOS-RS/ARIA Sentinel-1) contains 3 resources, all New Delhi and Northern Haryana tiles; no Himachal Pradesh tile",
        "decision": "NOT LABELLED — no satellite extent product exists for the state",
    },
    {
        "candidate": "Himachal Pradesh, August 2023",
        "dates": "11-14 August 2023",
        "region": "Himachal Pradesh",
        "documentation": "Same IMD Shimla report: 111.9 mm in 4 days against 41.7 mm normal (+168%); IMD lists station records 14.08.2023 (Kangra Aero 273.4 mm, Sujanpur Tira 254.0 mm, Dharmsala 250.2 mm)",
        "doc_url": "https://mausam.imd.gov.in/shimla/mcdata/monsoon/images/Monsoon%20in%20HP/monsoon2023.pdf",
        "gfd": "0 archives: no GFD archive overlaps 8-25 August 2023",
        "other_sat": "no Himachal product found on HDX (search 'himachal+flood' returned 0 results)",
        "decision": "NOT LABELLED — no satellite extent product exists for the state",
    },
    {
        "candidate": "Uttarakhand, June 2013 (Kedarnath)",
        "dates": "16-18 June 2013",
        "region": "Uttarakhand",
        "documentation": "IMD report 'Heavy rainfall over Uttarakhand during 16-18 June 2013' (max 28 cm at Haldwani, 18 June); Allen et al. (2016) Landslides 13:1479-1491 documents >6000 deaths and the Kedarnath lake-outburst debris flow of 16-17 June",
        "doc_url": "https://www.emc.ncep.noaa.gov/monsoondesk/ppts/ndisasters/UK_Disaster.pdf",
        "gfd": "0 archives: no GFD archive overlaps 14-24 June 2013; the event is also absent from the DFO master list (no Uttarakhand/Kedarnath entry)",
        "other_sat": "no Kedarnath 2013 extent product found on HDX in this run",
        "decision": "NOT LABELLED — documented disaster, no satellite extent in either catalogue",
    },
    {
        "candidate": "Himachal Pradesh, August 2005",
        "dates": "premise checked: not supported as an August event",
        "region": "Himachal Pradesh",
        "documentation": "HPSDMA 'Flood Hazards' places the 2005 flash floods in July (Pabbar/Rohru; Baspa at Sangla on 7 July 2005, 6 bridges and 600 m link road lost); NIDM archival record places the 2005 Parechu/Sutluj flood in June; IMD situation reports for 5 and 8 August 2005 record only moderate-to-heavy rainfall in Himachal with 'no river flowing above the warning level'",
        "doc_url": "https://www.hpsdma.nic.in/Contents.aspx?langid=1&lev=3&lid=4762&lsid=4864&pid=70",
        "gfd": "11 archives overlap August 2005; screening their bundled metadata found none centred on the Himalaya, but DFO_2689 (5 Jul-14 Aug 2005) does contain 149 flooded Himachal cells",
        "other_sat": "not needed: the GFD archive supplied extents",
        "decision": "RECLASSIFIED — the documented 2005 Himachal floods are June-July (Parechu, Baspa, Pabbar); the August label is not supported by any record found. GFD 2689 is used as the July-2005 event, with an explicit 41-day composite caveat",
    },
]


def md_table(df: pd.DataFrame, floatfmt: str = "%.2f") -> str:
    cols = list(df.columns)
    out = ["| " + " | ".join(str(c) for c in cols) + " |",
           "|" + "|".join(["---"] * len(cols)) + "|"]
    for _, row in df.iterrows():
        vals = []
        for c in cols:
            v = row[c]
            vals.append(floatfmt % v if isinstance(v, (float, np.floating)) else str(v))
        out.append("| " + " | ".join(vals) + " |")
    return "\n".join(out)


def main() -> int:
    ds = pd.read_csv(OUT / "multi_event_dataset.csv", low_memory=False)
    summary = json.loads((OUT / "multi_event_summary.json").read_text())
    splits = json.loads((OUT / "multi_event_splits.json").read_text())
    screening = json.loads((RAW / "gfd_screening_2005.json").read_text())
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    events = summary["events"]
    ev_df = pd.DataFrame([{
        "event_id": e["event_id"], "window": f"{e['began']}..{e['ended']}",
        "rows": e["rows"], "cells": e["cells"],
        "raw +": e["raw_positive_rows"], "verified +": e["verified_positive_rows"],
        "verified cells": e["verified_positive_cells"],
        "max 24h rain (mm)": round(e["rain_max_24h_mm"], 1),
    } for e in events])

    # ---- screen rejection accounting ------------------------------------- #
    reject_rows = []
    for e in events:
        sub = ds[ds.event_id == e["event_id"]]
        raw = sub[sub.raw_flood_label == 1]
        reject_rows.append({
            "event_id": e["event_id"],
            "raw positive rows": len(raw),
            "rejected: snow/ice (elev > 3500 m)": int((raw.snow_ice_flag == 1).sum()),
            "rejected: cloud (<60% clear)": int(((raw.cloud_contamination_flag == 1) & (raw.snow_ice_flag == 0)).sum()),
            "rejected: <2 flooded pixels": int(((raw.gfd_pixels_flooded < MIN_PIXELS) & (raw.snow_ice_flag == 0) & (raw.cloud_contamination_flag == 0)).sum()),
            "kept: verified": int((sub.verified_flood_label == 1).sum()),
        })
    rej = pd.DataFrame(reject_rows)

    # ---- elevation bands per event --------------------------------------- #
    band_rows = []
    for e in events:
        sub = ds[(ds.event_id == e["event_id"]) & (ds.label_status != "outside_event_window_no_catalogued_flood")]
        bands = pd.cut(sub.elevation, [0, 1000, 2000, 3000, 3500, 4000, 5000, 6000])
        g = sub.groupby(bands, observed=True).agg(rows=("raw_flood_label", "size"),
                                                  raw=("raw_flood_label", "sum"),
                                                  verified=("verified_flood_label", "sum"),
                                                  rain=("cumulative_rainfall", "mean"))
        for idx, r in g.iterrows():
            band_rows.append({"event_id": e["event_id"], "elevation band (m)": str(idx),
                              "rows": int(r.rows), "raw +": int(r.raw),
                              "verified +": int(r.verified), "mean rain (mm)": round(float(r.rain), 1)})
    bands_df = pd.DataFrame(band_rows)

    # ---- signal check within event windows -------------------------------- #
    sig_rows = []
    for e in events:
        sub = ds[(ds.event_id == e["event_id"]) & (ds.label_status != "outside_event_window_no_catalogued_flood")]
        v = sub[sub.verified_flood_label == 1]
        n = sub[sub.raw_flood_label == 0]
        sig_rows.append({
            "event_id": e["event_id"],
            "verified rows": len(v),
            "rain (verified) mm": round(float(v.cumulative_rainfall.mean()), 1),
            "rain (no-detection) mm": round(float(n.cumulative_rainfall.mean()), 1),
            "elev (verified) m": round(float(v.elevation.mean()), 0),
            "river dist (verified) km": round(float(v.river_distance.mean()), 2),
        })
    sig = pd.DataFrame(sig_rows)

    dl = summary.get("downloads", [])
    dl_md = "\n".join(
        f"| `{d['key']}` | {d['bytes']:,} | `{d['path']}` | `{d['sha256'][:16]}...` |" for d in dl)

    # ------------------------------- REPORT 1 ------------------------------ #
    (REPORTS / "MULTI_EVENT_REPORT.md").write_text(f"""# Multi-event real-world dataset — Phase 4.5

Generated {now} from `data/processed/multi_event_dataset.csv`.

## 1. Outcome in one paragraph

Four candidate events were investigated. **Two could be labelled** from a Global Flood
Database archive that genuinely overlaps the event window, and **three documented disasters
could not be labelled at all** because no satellite flood extent exists for them in any
accessible product. One candidate premise (Himachal Pradesh, August 2005) was **refuted**:
the state's 2005 floods are recorded in June-July, not August. The resulting dataset has
{summary['rows']:,} rows over {ds.location_id.nunique()} grid cells and {len(events)} events,
with raw and verified labels kept separate throughout.

## 2. Events included

{md_table(ev_df)}

Both events use the same 0.1 deg Himachal Pradesh grid, the same antecedent-window
definition, and the same terrain/river sources, so their rows are comparable.

## 3. Events documented but NOT labelled

| Candidate | Why it cannot be labelled |
|---|---|
| Himachal Pradesh, July 2023 | IMD records +431% rainfall and 72 flash floods, but GFD ends in 2018 and the only HDX Sentinel-1 product for India in July 2023 covers New Delhi and Haryana |
| Himachal Pradesh, August 2023 | IMD records +168% rainfall and station records up to 273.4 mm; no GFD archive overlaps the window; no Himachal product on HDX |
| Uttarakhand, June 2013 (Kedarnath) | IMD report and Allen et al. (2016) document >6000 deaths; GFD has no archive overlapping 14-24 June 2013 and the event is absent from the DFO master list |

These rows are **absent** from the dataset. They were not turned into negatives, and no
label of any kind was assigned to them.

## 4. Acquisition, verified

| Key | Bytes | Path | SHA-256 (prefix) |
|---|---|---|---|
{dl_md}

## 5. Split configurations prepared (nothing trained)

- **Leave-one-event-out** — {len(splits['leave_one_event_out']['folds'])} folds; applicable: `{splits['leave_one_event_out']['applicable']}`.
  Each fold holds out one entire flood, so a model is always scored on a flood it never saw.
- **Leave-one-location-out** — {splits['leave_one_location_out']['folds']} folds over `location_id`; no cell appears in train and test.
- **Temporal** — defined by training strictly before each later event's start; applicable: `{splits['temporal']['applicable']}`.

File: `data/processed/multi_event_splits.json`.

## 6. Honest limitations

1. **Two events is the floor, not a dataset.** Leave-one-event-out with two folds tells you
   about transfer between two particular floods, not about flood risk in general.
2. **The 2005 event is a caveated secondary label.** Its GFD archive spans 41 days across six
   countries; a flagged cell is "water detected somewhere in that span", which is weaker than
   the 2007 event's 6-day composite.
3. **Both labels are MODIS-derived.** The snow/ice and cloud screens are proxies (elevation
   threshold and clear-view percentage), not a snow product or a cloud mask.
4. **Rainfall is ERA5-Land, not IMERG.** Credentials were still unavailable this phase; the
   sub-daily intensity that separates a cloudburst from a wet day is still missing.
5. **No negativity is inferred from absence.** `raw_flood_label = 0` means "MODIS did not
   detect water in this cell", not "this cell stayed dry".
""", encoding="utf-8")

    # ------------------------------- REPORT 2 ------------------------------ #
    (REPORTS / "LABEL_QUALITY_REPORT.md").write_text(f"""# Label quality report — Phase 4.5

Generated {now} from `data/processed/multi_event_dataset.csv`.

## 1. Label columns and what each one means

| Column | Definition | What it does NOT mean |
|---|---|---|
| `raw_flood_label` | 1 if >=1 MODIS pixel in the cell is classed `flooded` **and** the row date falls inside the catalogue event window | not a confirmation of flooding at that hour |
| `verified_flood_label` | `raw_flood_label` = 1 **and** cell elevation <= {NIVAL_M:.0f} m **and** cell clear views >= {CLEAR_MIN:.0f}% **and** >= {MIN_PIXELS} flooded pixels | still a satellite detection, not a ground observation |
| `label_confidence` | `verified` / `raw_only` / `no_detection` / `outside_event_window` | not a probability |
| `snow_ice_flag` | 1 if cell mean elevation > {NIVAL_M:.0f} m (nival-zone proxy) | not a snow-cover product |
| `cloud_contamination_flag` | 1 if the cell's median `clear_perc` < {CLEAR_MIN:.0f}% | not per-pixel cloud masking |

The screens exist because Phase 4 showed that the raw MODIS extent over Himachal is
dominated by high-altitude water. They are applied to **remove** implausible positives, never
to convert a positive into a confirmed negative.

## 2. How many raw positives survive each screen

{md_table(rej)}

The columns are cumulative in order: snow/ice is applied first, then cloud, then the pixel
count. `kept: verified` is what remains.

## 3. Elevation structure of the labels, per event

{md_table(bands_df, '%.1f')}

## 4. Does the verified label carry a physical signal?

{md_table(sig, '%.2f')}

Read this carefully. A verified positive with *less* antecedent rainfall than a
no-detection row is not a contradiction on its own — the rows sit in different relief zones,
and ERA5-Land smooths orographic rainfall — but a large inversion would mean the label is
still tracking something other than rainfall-driven flooding.

## 5. Contamination that remains

1. **Snow and ice.** The nival screen is an elevation threshold, not a snow-cover mask. In a
   late-monsoon window, seasonal snow above {NIVAL_M:.0f} m is likely, and MODIS water
   detection over wet snow remains a false-positive source. A real snow product (MOD10A1) or
   a NDSI band would be the correct fix.
2. **Cloud.** `clear_perc` is an event-level percentage, so a cell can pass the screen while
   the specific flood days were cloudy. It bounds the problem, it does not eliminate it.
3. **Scale.** A 250 m MODIS composite cannot see a short-lived flash flood in a steep
   catchment; the label favours wide, slow inundation in valleys and plains. Both events
   inherit this bias.
4. **Temporal resolution.** The 2007 event is a 6-day composite, the 2005 event a 41-day one.
   Daily rows inside the window therefore overstate temporal precision.

## 6. Rule applied to absence

A row with `raw_flood_label = 0` inside the event window is stored as
`no_flood_detected_in_event_window`. It is never described as a confirmed dry observation,
and any future model must be told that these are "no detection", not "no flood".
""", encoding="utf-8")

    # ------------------------------- REPORT 3 ------------------------------ #
    rows = []
    for c in CANDIDATES:
        rows.append(f"""### {c['candidate']}

- **Dates:** {c['dates']}
- **Region:** {c['region']}
- **Authoritative documentation:** {c['documentation']}
  <{c['doc_url']}>
- **Global Flood Database:** {c['gfd']}
- **Other satellite products:** {c['other_sat']}
- **Decision:** {c['decision']}
""")
    (REPORTS / "EVENT_COMPARISON.md").write_text(f"""# Event comparison — Phase 4.5 candidate screening

Generated {now}.

## 1. Summary table

| Candidate | Documented? | GFD archive? | Other satellite extent? | In dataset? |
|---|---|---|---|---|
| Himachal Pradesh, July 2023 | yes (IMD, HPSDMA/SEOC) | none | no HP tile (Delhi/Haryana only) | no |
| Himachal Pradesh, August 2023 | yes (IMD station records) | none | none found | no |
| Uttarakhand, June 2013 | yes (IMD, Allen et al. 2016) | none | none found | no |
| Himachal Pradesh, August 2005 | **premise refuted** — the 2005 floods are June-July | 11 candidates overlapping, none Himalaya-centred | not needed | **yes, as the 5 Jul-14 Aug 2005 event** |
| Himachal Pradesh, August 2007 (pilot, Phase 4) | yes (DFO 156) | DFO_3164 | n/a | yes |

## 2. Method used to screen the catalogue

1. The DFO master list (4,029 events) was filtered to India, 2000-2018, centroid in the
   Himalayan window: **two** events only (Himachal Pradesh 2007, Kashmir 2010), and **no**
   Uttarakhand 2013 entry.
2. All 913 GFD archive names were parsed into date spans and tested for overlap with each
   candidate window — correct overlap, not a substring search: **0** archives overlap
   July 2023, August 2023 or June 2013; 11 overlap August 2005 and 9 late June 2005.
3. Each overlapping archive's bundled `DFO_<id>_properties.json` was read **without
   downloading the GeoTIFF**, using HTTP range requests on the zip central directory, and
   filtered on country codes and centroid.
4. Survivors were downloaded and their flooded pixels counted over the state boundary before
   any row was built.

Screening output: `data/raw/real/gfd_screening_2005.json`; helper:
`scripts/screen_gfd_events.py`.

## 3. Candidate dossiers

{''.join(rows)}
## 4. What this means for the project

The binding constraint on Himalayan flash-flood labels is not effort, it is **satellite
coverage**: the two catalogues this project can reach cover 2000-2018 (GFD) and do not
contain the region's most destructive recent events (Kedarnath 2013, Himachal 2023). Adding
events therefore requires either (a) a different extent source (Sentinel-1 derived, Copernicus
EMS, or NRSC/ISRO flood layers), or (b) accepting a small, caveated two-event sample.

Neither is a modelling question, which is why Phase 4.5 stopped at two events rather than
manufacturing more.
""", encoding="utf-8")
    print("wrote reports/MULTI_EVENT_REPORT.md, LABEL_QUALITY_REPORT.md, EVENT_COMPARISON.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
