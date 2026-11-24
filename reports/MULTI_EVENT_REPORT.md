# Multi-event real-world dataset — Phase 4.5

Generated 2026-11-15 12:50 UTC from `data/processed/multi_event_dataset.csv`.

## 1. Outcome in one paragraph

Four candidate events were investigated. **Two could be labelled** from a Global Flood
Database archive that genuinely overlaps the event window, and **three documented disasters
could not be labelled at all** because no satellite flood extent exists for them in any
accessible product. One candidate premise (Himachal Pradesh, August 2005) was **refuted**:
the state's 2005 floods are recorded in June-July, not August. The resulting dataset has
35,376 rows over 528 grid cells and 2 events,
with raw and verified labels kept separate throughout.

## 2. Events included

| event_id | window | rows | cells | raw + | verified + | verified cells | max 24h rain (mm) |
|---|---|---|---|---|---|---|---|
| HP_2007_08_DFO156 | 2007-08-12..2007-08-17 | 8448 | 528 | 834 | 120 | 20 | 179.70 |
| HP_2005_07_DFO2689 | 2005-07-05..2005-08-14 | 26928 | 528 | 6109 | 861 | 21 | 183.90 |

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
| `HP_2007_08_DFO156` | 26,140,903 | `data/raw/real/gfd/DFO_3164_From_20070812_to_20070817.zip` | `175d72f4bf7511e7...` |
| `HP_2005_07_DFO2689` | 49,324,923 | `data/raw/real/gfd/DFO_2689_From_20050705_to_20050814.zip` | `1cc63a6ab4546778...` |

## 5. Split configurations prepared (nothing trained)

- **Leave-one-event-out** — 2 folds; applicable: `True`.
  Each fold holds out one entire flood, so a model is always scored on a flood it never saw.
- **Leave-one-location-out** — 5 folds over `location_id`; no cell appears in train and test.
- **Temporal** — defined by training strictly before each later event's start; applicable: `True`.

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
