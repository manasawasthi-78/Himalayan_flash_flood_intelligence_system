# Independent event report — Phase 4.6

Generated 2026-11-15 20:14 UTC from `data/processed/third_event_dataset.csv`.

## 1. Outcome

A third-party flood extent for the 2023 Himachal Pradesh floods was obtained **from an
independent sensor and an independent provider** — Copernicus Sentinel-1 RTC, served through
the Microsoft Planetary Computer with no account and no key. Two candidate events were
processed (July 2023 and August 2023). Cell-level detection is **corroborated in part**: 83
of 1056 cells contain at least one new-water block, and the confidence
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
| HP_2023_07_SAR | 2023-07-08 to 2023-07-13 | 2023-06-05 to 2023-07-07 | 94.4% | 94.4% | 35.0% | 18,016 |
| HP_2023_08_SAR | 2023-08-11 to 2023-08-17 | 2023-07-10 to 2023-08-10 | 94.4% | 94.5% | 35.1% | 3,132 |

Granules used (each is a Sentinel-1 IW GRD RTC 10 m scene, read as a window over Himachal):

| Event | Role | Granule id | Acquired (UTC) | Rel. orbit | CRS |
|---|---|---|---|---|---|
| HP_2023_07_SAR | event | `S1A_IW_GRDH_1SDV_20230712T005208_20230712T005233_049383_05F03C_rtc` | 2023-07-12T00:52:20 | 136 | EPSG:32643 |
| HP_2023_07_SAR | event | `S1A_IW_GRDH_1SDV_20230712T005143_20230712T005208_049383_05F03C_rtc` | 2023-07-12T00:51:55 | 136 | EPSG:32643 |
| HP_2023_07_SAR | event | `S1A_IW_GRDH_1SDV_20230712T005118_20230712T005143_049383_05F03C_rtc` | 2023-07-12T00:51:30 | 136 | EPSG:32643 |
| HP_2023_07_SAR | event | `S1A_IW_GRDH_1SDV_20230711T124854_20230711T124919_049376_05F006_rtc` | 2023-07-11T12:49:07 | 129 | EPSG:32643 |
| HP_2023_07_SAR | event | `S1A_IW_GRDH_1SDV_20230711T124829_20230711T124854_049376_05F006_rtc` | 2023-07-11T12:48:42 | 129 | EPSG:32644 |
| HP_2023_07_SAR | event | `S1A_IW_GRDH_1SDV_20230711T124804_20230711T124829_049376_05F006_rtc` | 2023-07-11T12:48:17 | 129 | EPSG:32644 |
| HP_2023_07_SAR | event | `S1A_IW_GRDH_1SDV_20230711T124739_20230711T124804_049376_05F006_rtc` | 2023-07-11T12:47:52 | 129 | EPSG:32644 |
| HP_2023_07_SAR | event | `S1A_IW_GRDH_1SDV_20230709T130454_20230709T130519_049347_05EF22_rtc` | 2023-07-09T13:05:07 | 100 | EPSG:32643 |
| HP_2023_07_SAR | event | `S1A_IW_GRDH_1SDV_20230709T130429_20230709T130454_049347_05EF22_rtc` | 2023-07-09T13:04:42 | 100 | EPSG:32643 |
| HP_2023_07_SAR | event | `S1A_IW_GRDH_1SDV_20230709T130404_20230709T130429_049347_05EF22_rtc` | 2023-07-09T13:04:17 | 100 | EPSG:32643 |
| HP_2023_07_SAR | reference | `S1A_IW_GRDH_1SDV_20230630T005117_20230630T005142_049208_05EACB_rtc` | 2023-06-30T00:51:29 | 136 | EPSG:32643 |
| HP_2023_07_SAR | reference | `S1A_IW_GRDH_1SDV_20230630T005142_20230630T005207_049208_05EACB_rtc` | 2023-06-30T00:51:54 | 136 | EPSG:32643 |
| HP_2023_07_SAR | reference | `S1A_IW_GRDH_1SDV_20230630T005207_20230630T005232_049208_05EACB_rtc` | 2023-06-30T00:52:19 | 136 | EPSG:32643 |
| HP_2023_07_SAR | reference | `S1A_IW_GRDH_1SDV_20230629T124738_20230629T124803_049201_05EA97_rtc` | 2023-06-29T12:47:51 | 129 | EPSG:32644 |
| HP_2023_07_SAR | reference | `S1A_IW_GRDH_1SDV_20230629T124803_20230629T124828_049201_05EA97_rtc` | 2023-06-29T12:48:16 | 129 | EPSG:32644 |
| HP_2023_07_SAR | reference | `S1A_IW_GRDH_1SDV_20230629T124828_20230629T124853_049201_05EA97_rtc` | 2023-06-29T12:48:41 | 129 | EPSG:32644 |
| HP_2023_07_SAR | reference | `S1A_IW_GRDH_1SDV_20230629T124853_20230629T124918_049201_05EA97_rtc` | 2023-06-29T12:49:06 | 129 | EPSG:32643 |
| HP_2023_07_SAR | reference | `S1A_IW_GRDH_1SDV_20230627T130403_20230627T130428_049172_05E9BE_rtc` | 2023-06-27T13:04:15 | 100 | EPSG:32643 |
| HP_2023_07_SAR | reference | `S1A_IW_GRDH_1SDV_20230627T130428_20230627T130453_049172_05E9BE_rtc` | 2023-06-27T13:04:40 | 100 | EPSG:32643 |
| HP_2023_07_SAR | reference | `S1A_IW_GRDH_1SDV_20230627T130453_20230627T130518_049172_05E9BE_rtc` | 2023-06-27T13:05:05 | 100 | EPSG:32643 |
| HP_2023_08_SAR | event | `S1A_IW_GRDH_1SDV_20230817T005210_20230817T005235_049908_0600D4_rtc` | 2023-08-17T00:52:22 | 136 | EPSG:32643 |
| HP_2023_08_SAR | event | `S1A_IW_GRDH_1SDV_20230817T005145_20230817T005210_049908_0600D4_rtc` | 2023-08-17T00:51:57 | 136 | EPSG:32643 |
| HP_2023_08_SAR | event | `S1A_IW_GRDH_1SDV_20230817T005120_20230817T005145_049908_0600D4_rtc` | 2023-08-17T00:51:32 | 136 | EPSG:32643 |
| HP_2023_08_SAR | event | `S1A_IW_GRDH_1SDV_20230816T124856_20230816T124921_049901_06009F_rtc` | 2023-08-16T12:49:09 | 129 | EPSG:32643 |
| HP_2023_08_SAR | event | `S1A_IW_GRDH_1SDV_20230816T124831_20230816T124856_049901_06009F_rtc` | 2023-08-16T12:48:44 | 129 | EPSG:32644 |
| HP_2023_08_SAR | event | `S1A_IW_GRDH_1SDV_20230816T124806_20230816T124831_049901_06009F_rtc` | 2023-08-16T12:48:19 | 129 | EPSG:32644 |
| HP_2023_08_SAR | event | `S1A_IW_GRDH_1SDV_20230816T124741_20230816T124806_049901_06009F_rtc` | 2023-08-16T12:47:54 | 129 | EPSG:32644 |
| HP_2023_08_SAR | event | `S1A_IW_GRDH_1SDV_20230814T130456_20230814T130521_049872_05FF9B_rtc` | 2023-08-14T13:05:08 | 100 | EPSG:32643 |
| HP_2023_08_SAR | event | `S1A_IW_GRDH_1SDV_20230814T130431_20230814T130456_049872_05FF9B_rtc` | 2023-08-14T13:04:43 | 100 | EPSG:32643 |
| HP_2023_08_SAR | event | `S1A_IW_GRDH_1SDV_20230814T130406_20230814T130431_049872_05FF9B_rtc` | 2023-08-14T13:04:18 | 100 | EPSG:32643 |
| HP_2023_08_SAR | event | `S1A_IW_GRDH_1SDV_20230812T004403_20230812T004428_049835_05FE52_rtc` | 2023-08-12T00:44:15 | 63 | EPSG:32644 |
| HP_2023_08_SAR | event | `S1A_IW_GRDH_1SDV_20230812T004338_20230812T004403_049835_05FE52_rtc` | 2023-08-12T00:43:50 | 63 | EPSG:32644 |
| HP_2023_08_SAR | event | `S1A_IW_GRDH_1SDV_20230812T004313_20230812T004338_049835_05FE52_rtc` | 2023-08-12T00:43:25 | 63 | EPSG:32644 |
| HP_2023_08_SAR | event | `S1A_IW_GRDH_1SDV_20230811T124022_20230811T124047_049828_05FE11_rtc` | 2023-08-11T12:40:34 | 56 | EPSG:32644 |
| HP_2023_08_SAR | reference | `S1A_IW_GRDH_1SDV_20230805T005120_20230805T005145_049733_05FAF9_rtc` | 2023-08-05T00:51:32 | 136 | EPSG:32643 |
| HP_2023_08_SAR | reference | `S1A_IW_GRDH_1SDV_20230805T005145_20230805T005210_049733_05FAF9_rtc` | 2023-08-05T00:51:57 | 136 | EPSG:32643 |
| HP_2023_08_SAR | reference | `S1A_IW_GRDH_1SDV_20230805T005210_20230805T005235_049733_05FAF9_rtc` | 2023-08-05T00:52:22 | 136 | EPSG:32643 |
| HP_2023_08_SAR | reference | `S1A_IW_GRDH_1SDV_20230804T124741_20230804T124806_049726_05FAC0_rtc` | 2023-08-04T12:47:54 | 129 | EPSG:32644 |
| HP_2023_08_SAR | reference | `S1A_IW_GRDH_1SDV_20230804T124806_20230804T124831_049726_05FAC0_rtc` | 2023-08-04T12:48:19 | 129 | EPSG:32644 |
| HP_2023_08_SAR | reference | `S1A_IW_GRDH_1SDV_20230804T124831_20230804T124856_049726_05FAC0_rtc` | 2023-08-04T12:48:44 | 129 | EPSG:32644 |
| HP_2023_08_SAR | reference | `S1A_IW_GRDH_1SDV_20230804T124856_20230804T124921_049726_05FAC0_rtc` | 2023-08-04T12:49:09 | 129 | EPSG:32643 |
| HP_2023_08_SAR | reference | `S1A_IW_GRDH_1SDV_20230802T130405_20230802T130430_049697_05F9E1_rtc` | 2023-08-02T13:04:17 | 100 | EPSG:32643 |
| HP_2023_08_SAR | reference | `S1A_IW_GRDH_1SDV_20230802T130430_20230802T130455_049697_05F9E1_rtc` | 2023-08-02T13:04:42 | 100 | EPSG:32643 |
| HP_2023_08_SAR | reference | `S1A_IW_GRDH_1SDV_20230802T130455_20230802T130520_049697_05F9E1_rtc` | 2023-08-02T13:05:07 | 100 | EPSG:32643 |
| HP_2023_08_SAR | reference | `S1A_IW_GRDH_1SDV_20230731T004313_20230731T004338_049660_05F8B9_rtc` | 2023-07-31T00:43:25 | 63 | EPSG:32644 |
| HP_2023_08_SAR | reference | `S1A_IW_GRDH_1SDV_20230731T004338_20230731T004403_049660_05F8B9_rtc` | 2023-07-31T00:43:50 | 63 | EPSG:32644 |
| HP_2023_08_SAR | reference | `S1A_IW_GRDH_1SDV_20230731T004403_20230731T004428_049660_05F8B9_rtc` | 2023-07-31T00:44:15 | 63 | EPSG:32644 |
| HP_2023_08_SAR | reference | `S1A_IW_GRDH_1SDV_20230730T123957_20230730T124022_049653_05F87E_rtc` | 2023-07-30T12:40:09 | 56 | EPSG:32644 |
| HP_2023_08_SAR | reference | `S1A_IW_GRDH_1SDV_20230730T124022_20230730T124047_049653_05F87E_rtc` | 2023-07-30T12:40:34 | 56 | EPSG:32644 |

## 4. Detection result

      event_id  cells  cells with >=1 new-water block  cells >= 5 blocks  cells >= 10 blocks  cells >= 25 blocks  new-water blocks inside cells  max new-water fraction in a cell  median valid pixels/cell  detections within 35 km of a named town
HP_2023_07_SAR    528                              36                 21                  16                  12                           1288                            0.1224                        56                                       34
HP_2023_08_SAR    528                              47                 26                  19                  16                            983                            0.0620                        56                                       39

Confidence classes over cells:

```
sar_label_confidence  Confirmed  Probable  Uncertain  Rejected
event_id                                                      
HP_2023_07_SAR                1         7         22       498
HP_2023_08_SAR                0        10         25       493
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
- The **result** corroborates but does not quantify the floods. Of 1056 cells, 
  1 reach Confirmed and 17 Probable, 
  47 Uncertain and 991 Rejected; 83 contain 
  at least one new-water block. That footprint is far smaller than the 2,614 fully destroyed 
  houses and 72 flash floods reported by HPSDMA, which means the detector is missing the 
  narrow valley flooding that dominated these events, not that the floods did not happen. 
  The gap is stated as a limitation, and Rejected is never written as "no flood".

## 7. Credentials: what would be needed, and exactly how

| Source | Registration and download steps |
|---|---|
| NASA Earthdata (IMERG, ARIA) | 1. Register at https://urs.earthdata.nasa.gov/users/new (free, instant). 2. Authorise the "GES DISC" application in your profile. 3. Write `machine urs.earthdata.nasa.gov login <user> password <pass>` to `~/.netrc` (Windows: `%USERPROFILE%\_netrc`). 4. `pip install earthaccess`, then `earthaccess.login()` and `earthaccess.download(granules, 'data/raw/gpm')`. |
| Copernicus CDS (ERA5-Land, ESA CCI SM) | 1. Register at https://cds.climate.copernicus.eu (free). 2. Accept the dataset licence on each dataset page. 3. Copy the API key from your profile page. 4. Write it to `~/.cdsapirc` with `url: https://cds.climate.copernicus.eu/api` and `key: <uid>:<key>`. 5. `pip install cdsapi` and call `cdsapi.Client().retrieve(...)`. |
| Copernicus Data Space (raw Sentinel-1/2) | 1. Register at https://dataspace.copernicus.eu. 2. Create OAuth client credentials in the dashboard. 3. Use `sentinelhub` or the OData API with a bearer token. Not needed here: Planetary Computer served the same Sentinel-1 RTC product without an account. |
| Google Earth Engine | 1. Register at https://earthengine.google.com/signup. 2. Create a Cloud project. 3. `pip install earthengine-api`, then `ee.Authenticate()` and `ee.Initialize(project=...)`. |

None of these were used in this phase, so no credential is required to reproduce the result.
