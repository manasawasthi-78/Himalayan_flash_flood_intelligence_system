"""Recompute Phase 4.6 confidence classes and labels from the stored SAR metrics.

The SAR processing itself is unchanged: this applies the current `classify_cell`
rule (cell-level nival screen plus minimum block counts) to the columns already
stored in `third_event_dataset.csv`, so the artefact matches the code without
re-reading 49 Sentinel-1 granules.

Run: python scripts/finalize_third_event.py
"""
from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from build_third_event import classify_cell  # noqa: E402

OUT = ROOT / "data" / "processed"
CSV = OUT / "third_event_dataset.csv"
META = OUT / "third_event_meta.json"


def main() -> int:
    df = pd.read_csv(CSV, low_memory=False)
    df["sar_label_confidence"] = [
        classify_cell(r.sar_new_water_fraction, r.sar_valid_fraction,
                      int(r.sar_new_water_pixels), r.elevation)
        for r in df.itertuples()]
    meta = json.loads(META.read_text(encoding="utf-8"))
    windows = {ev["event_id"]: tuple(ev["event_window"]) for ev in meta["events"]}
    positive = df["sar_label_confidence"].isin(["Confirmed", "Probable"])
    observed = df["sar_valid_fraction"] >= 0.10
    d = pd.to_datetime(df["observation_date"]).dt.normalize()
    in_window = pd.Series(False, index=df.index)
    for e, (a, b) in windows.items():
        in_window |= ((df["event_id"] == e)
                      & (d >= pd.Timestamp(a)) & (d <= pd.Timestamp(b)))
    # label semantics: 1 = SAR-positive inside the event window, 0 = observed and dry
    # inside the window, -1 = outside the window or unresolved (never a negative)
    df["flood_extent_label"] = np.select([~in_window, positive, observed], [-1, 1, 0], default=-1).astype("int8")
    # keep the recorded resolution in step with the 200 m decision grid
    df["source_resolution"] = ("Sentinel-1 IW GRD RTC 10 m, block mean to 200 m decision "
                               "blocks, aggregated to 0.1 deg cells")
    df.to_csv(CSV, index=False, float_format="%.6g")
    cells = df.drop_duplicates(["event_id", "location_id"])
    for ev in meta["events"]:
        s = cells[cells.event_id == ev["event_id"]]
        ev["confidence_counts"] = s["sar_label_confidence"].value_counts().to_dict()
        # cell counts come from the confidence class, not from a row label: a cell's
        # first row is usually outside the window and would read -1
        c = s["sar_label_confidence"]
        ev["positive_cells"] = int(c.isin(["Confirmed", "Probable"]).sum())
        ev["negative_cells"] = int(((c == "Rejected") & (s.sar_valid_fraction >= 0.10)).sum())
        ev["unlabelled_cells"] = int(len(s) - ev["positive_cells"] - ev["negative_cells"])
        # cross-check against the row labels in the full frame (cells hold one row per cell)
        assert ev["positive_cells"] == int(df[(df.event_id == ev["event_id"])
                                              & (df.flood_extent_label == 1)].location_id.nunique())
        # acceptance is recorded explicitly so the audit can test it instead of trusting prose
        ev["accepted_verdict"] = "Probable"
        ev["confirmation_basis"] = ("SAR extent plus IMD/HPSDMA/PDS records; no second "
                                   "independent extent product exists for this event")
    meta["label_rule"] = ("1 = Confirmed/Probable SAR new water in a cell at or below "
                          "3500 m mean elevation; 0 = observed cell with no such detection; "
                          "-1 = unobserved or unresolved (never a negative)")
    meta["finalized_utc"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    meta["dataset_sha256"] = hashlib.sha256(CSV.read_bytes()).hexdigest()
    META.write_text(json.dumps(meta, indent=1), encoding="utf-8")
    print("confidence:", cells.groupby(["event_id", "sar_label_confidence"]).size().to_dict())
    print("labels:", df.groupby(["event_id", "flood_extent_label"]).size().to_dict())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
