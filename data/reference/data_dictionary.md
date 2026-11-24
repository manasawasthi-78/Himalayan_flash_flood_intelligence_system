# Data Dictionary

**Rows:** 16,800 &nbsp;|&nbsp; **Positive rate:** 19.0% &nbsp;|&nbsp; **Source:** PHYSICS-INFORMED SIMULATION (development only)

> If `is_synthetic = 1`, every row is **simulated** by a physics-informed
> process (see `docs/PROVENANCE.md`). It must never be described as a real
> observation.

## Columns

| Column | Type | Unit / values | Description |
| --- | --- | --- | --- |
| `event_id` | string | - | unique row identifier |
| `observation_date` | date (YYYY-MM-DD) | - | date of the forecast issue time |
| `location_name` | string | - | hilly station / grid-cell name |
| `state` | string | - | administrative region of the station |
| `latitude` | float | degrees | station latitude (decimal degrees) |
| `longitude` | float | degrees | station longitude (decimal degrees) |
| `elevation_m` | float | m a.s.l. | station elevation (m above sea level) |
| `rainfall_intensity_mm_hr` | float | mm/hr | rainfall rate at issue time (mm/hr) |
| `cumulative_rainfall_mm` | float | mm | rain accumulated over the event window (mm) |
| `prev_rainfall_history_mm` | float | mm | rain in the previous 7 days (mm) |
| `soil_moisture_pct` | float | % (volumetric) | volumetric soil moisture, top layer (%) |
| `slope_deg` | float | degrees | mean terrain slope around the station (degrees) |
| `river_proximity_m` | float | m | distance to nearest river channel (m) |
| `drainage_density_km_per_km2` | float | km/km2 | channel length per unit area (km/km2) |
| `temperature_c` | float | degC | air temperature (degC) |
| `humidity_pct` | float | % | relative humidity (%) |
| `land_cover` | category | category | Forest | Shrubland | Grassland | Agriculture | Barren | Urban |
| `prediction_window_hr` | int | hours | forecast lead-time window: 1, 3, 6, 12 or 24 h |
| `flood_within_window` | int (0/1) | - | 1 = flash flood occurs at this location within the window, else 0 |
| `data_source` | string | - | provenance label; 'PHYSICS-INFORMED SIMULATION' for the dev dataset |
| `is_synthetic` | int (0/1) | - | 1 = simulated row, 0 = real observation |

## Why each feature matters for flash floods

**`rainfall_intensity_mm_hr`** -- Rainfall rate is the primary trigger of flash floods. Intensity (not just daily total) decides whether the soil infiltration capacity is exceeded, so a short 60 mm/hr burst is often more dangerous than 60 mm spread over a day.

**`cumulative_rainfall_mm`** -- Total rainfall over the event window. Once the catchment is saturated, additional rain is converted almost entirely to surface runoff.

**`soil_moisture_pct`** -- Antecedent soil wetness controls the infiltration-excess threshold. Wet soil (> 35 %) cannot absorb new rain, so the same storm produces a much larger flood peak.

**`slope_deg`** -- Steep hill slopes shorten the time of concentration: water reaches the channel in minutes instead of hours, which is exactly what makes a flood 'flashy'.

**`elevation_m`** -- Elevation drives orographic enhancement of rainfall and temperature; it also positions a site relative to the valley floor where water accumulates.

**`river_proximity_m`** -- Distance to the nearest stream/river channel. Small values mean the site is in the floodplain, so it responds almost immediately to upstream runoff.

**`drainage_density_km_per_km2`** -- Length of channels per unit area. High drainage density means water is concentrated quickly into channels, raising peak discharge.

**`temperature_c`** -- Controls evapotranspiration and snow/glacier melt contribution; warm humid air also supports deeper convective cells that produce cloudbursts.

**`humidity_pct`** -- Near-saturated air is a precondition for extreme convective rainfall and slows evaporation from the soil, keeping the catchment primed.

**`land_cover`** -- Vegetation and imperviousness set the runoff coefficient. Forest intercepts and infiltrates rain; urban/bare surfaces shed 70-90 % of it immediately.

**`prev_rainfall_history_mm`** -- Rain in the preceding 7 days ('antecedent moisture'). It is the single best predictor of how much of today's rain will become runoff.

**`latitude`** -- Geographical location: latitude/longitude place the site in a rainfall regime (monsoon belt, Western Ghats, Himalayan front) and let the model learn location-specific risk.

**`longitude`** -- See latitude: together they act as a learned spatial prior, similar to a low-resolution location embedding.

**`prediction_window_hr`** -- Lead time being forecast. A 24 h window is easier to satisfy than a 1 h window, so the window is a genuine feature, and evaluating per-window is the honest lead-time analysis.

## Engineered features

| Feature | Formula | Physical meaning |
| --- | --- | --- |
| `runoff_index` | cumulative_rainfall x runoff_coefficient(land_cover) | rain that actually becomes surface runoff |
| `saturation_pressure` | soil_moisture x cumulative_rainfall / 100 | how much rain falls onto already-wet soil |
| `concentration_time_hr` | (river_distance_km) / (0.35 + 0.08 x slope) | proxy for how fast water reaches the channel |
| `flashiness_index` | rainfall_intensity x slope / 10 | steep + intense = flash flood |
| `antecedent_wetness` | prev_7day_rain / (soil_moisture + 1) | catchment priming |
| `month_sin`, `month_cos` | sin/cos(2*pi*month/12) | cyclical seasonality, keeps December adjacent to January |

## Label definition

`flood_within_window` = 1 if a flash flood is observed at the location **within** `prediction_window_hr` hours of the issue time, else 0. The label is binary by construction: risk *levels* (Low/Moderate/High) are a dashboard interpretation of the probability, not a third class.