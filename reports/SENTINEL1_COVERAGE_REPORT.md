# Sentinel-1 coverage report — Himachal Pradesh 2023

Generated 2026-11-23 19:32 UTC by `scripts/audit_phase46.py`.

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
| HP_2023_07_SAR | 2023-07-08 .. 2023-07-13 | 2023-06-05 .. 2023-07-07 | 10 | 10 | 94.4% | 94.4% | 35.0% | 18,016 |
| HP_2023_08_SAR | 2023-08-11 .. 2023-08-17 | 2023-07-10 .. 2023-08-10 | 14 | 15 | 94.4% | 94.5% | 35.1% | 3,132 |

Grid: 0.1 deg output cells, 0.002 deg (~200 m) decision blocks over the
state bbox 75.30-79.20 E, 29.80-33.40 N.

## 3. Scene inventory (49 granules, 90.80 GB)

| Granule | Acquired (UTC) | Rel. orbit | Role | VV MB | MD5 |
|---|---|---|---|---|---|
| `S1A_IW_GRDH_1SDV_20230627T130403_20230627T130428_049172_05E9BE_rtc` | 2023-06-27 13:04:15 | 100 | reference | 1862 | `a908bbde161fcbb2de29eed8edf7e366` |
| `S1A_IW_GRDH_1SDV_20230627T130428_20230627T130453_049172_05E9BE_rtc` | 2023-06-27 13:04:40 | 100 | reference | 1872 | `81a4453716ef0caffd88e9a87b0081a2` |
| `S1A_IW_GRDH_1SDV_20230627T130453_20230627T130518_049172_05E9BE_rtc` | 2023-06-27 13:05:05 | 100 | reference | 1870 | `201381c08a65b5517eed0f2458b06b1e` |
| `S1A_IW_GRDH_1SDV_20230629T124738_20230629T124803_049201_05EA97_rtc` | 2023-06-29 12:47:51 | 129 | reference | 1872 | `195f8fa9b9fbf9b97ac1702a31d4ff29` |
| `S1A_IW_GRDH_1SDV_20230629T124803_20230629T124828_049201_05EA97_rtc` | 2023-06-29 12:48:16 | 129 | reference | 1883 | `c7da55ae5ddd78d7157529a7dca9ee3f` |
| `S1A_IW_GRDH_1SDV_20230629T124828_20230629T124853_049201_05EA97_rtc` | 2023-06-29 12:48:41 | 129 | reference | 1850 | `c5e1ace89653301da03ae762aadf8091` |
| `S1A_IW_GRDH_1SDV_20230629T124853_20230629T124918_049201_05EA97_rtc` | 2023-06-29 12:49:06 | 129 | reference | 1852 | `b94c39e5369d27804a6a823e55bbae9e` |
| `S1A_IW_GRDH_1SDV_20230630T005117_20230630T005142_049208_05EACB_rtc` | 2023-06-30 00:51:29 | 136 | reference | 1843 | `d8ecb4b06a346d79c0ab6f71fc66fb9e` |
| `S1A_IW_GRDH_1SDV_20230630T005142_20230630T005207_049208_05EACB_rtc` | 2023-06-30 00:51:54 | 136 | reference | 1832 | `822aed12319093598f96cfd8d269278c` |
| `S1A_IW_GRDH_1SDV_20230630T005207_20230630T005232_049208_05EACB_rtc` | 2023-06-30 00:52:19 | 136 | reference | 1860 | `37713ed6c558a8f5960210a528f7f9d9` |
| `S1A_IW_GRDH_1SDV_20230709T130404_20230709T130429_049347_05EF22_rtc` | 2023-07-09 13:04:17 | 100 | event | 1858 | `c59fff22e57c3f21be04775a2e091a1c` |
| `S1A_IW_GRDH_1SDV_20230709T130429_20230709T130454_049347_05EF22_rtc` | 2023-07-09 13:04:42 | 100 | event | 1871 | `646da1536f80789c54df12f6c0851af6` |
| `S1A_IW_GRDH_1SDV_20230709T130454_20230709T130519_049347_05EF22_rtc` | 2023-07-09 13:05:07 | 100 | event | 1872 | `c1220b81b1831c1b63f897fbd5e3b475` |
| `S1A_IW_GRDH_1SDV_20230711T124739_20230711T124804_049376_05F006_rtc` | 2023-07-11 12:47:52 | 129 | event | 1870 | `8449ac2d9fc9ae622b9635bc60071b45` |
| `S1A_IW_GRDH_1SDV_20230711T124804_20230711T124829_049376_05F006_rtc` | 2023-07-11 12:48:17 | 129 | event | 1883 | `74d643b53f125b23c77630f5b1c99a53` |
| `S1A_IW_GRDH_1SDV_20230711T124829_20230711T124854_049376_05F006_rtc` | 2023-07-11 12:48:42 | 129 | event | 1850 | `7fdb855a6f828e1e2c4d554681aa1ef1` |
| `S1A_IW_GRDH_1SDV_20230711T124854_20230711T124919_049376_05F006_rtc` | 2023-07-11 12:49:07 | 129 | event | 1852 | `e229635abe68a4e7e48215728250f2d2` |
| `S1A_IW_GRDH_1SDV_20230712T005118_20230712T005143_049383_05F03C_rtc` | 2023-07-12 00:51:30 | 136 | event | 1842 | `2adafcb79bad92c8fcd8037d94cf0c6e` |
| `S1A_IW_GRDH_1SDV_20230712T005143_20230712T005208_049383_05F03C_rtc` | 2023-07-12 00:51:55 | 136 | event | 1833 | `e2c6cb3c3d6bb3e6c9f23a83c0c8635e` |
| `S1A_IW_GRDH_1SDV_20230712T005208_20230712T005233_049383_05F03C_rtc` | 2023-07-12 00:52:20 | 136 | event | 1857 | `bdd0388f12e6c1a4881d54a9b187e86e` |
| `S1A_IW_GRDH_1SDV_20230730T123957_20230730T124022_049653_05F87E_rtc` | 2023-07-30 12:40:09 | 56 | reference | 1829 | `c919da88ddef4284f10210c5e6f0c99a` |
| `S1A_IW_GRDH_1SDV_20230730T124022_20230730T124047_049653_05F87E_rtc` | 2023-07-30 12:40:34 | 56 | reference | 1827 | `f693bed3180acf5bc2e2f4fe70353b46` |
| `S1A_IW_GRDH_1SDV_20230731T004313_20230731T004338_049660_05F8B9_rtc` | 2023-07-31 00:43:25 | 63 | reference | 1831 | `96f7d9da30a639a32057b50b9e00f7e3` |
| `S1A_IW_GRDH_1SDV_20230731T004338_20230731T004403_049660_05F8B9_rtc` | 2023-07-31 00:43:50 | 63 | reference | 1839 | `86cf3abff16133598dac17cdef53b292` |
| `S1A_IW_GRDH_1SDV_20230731T004403_20230731T004428_049660_05F8B9_rtc` | 2023-07-31 00:44:15 | 63 | reference | 1846 | `edf0503baa5c77b3c47d8aab1635b171` |
| `S1A_IW_GRDH_1SDV_20230802T130405_20230802T130430_049697_05F9E1_rtc` | 2023-08-02 13:04:17 | 100 | reference | 1850 | `f0074529b5f68b8d897a885730905a9f` |
| `S1A_IW_GRDH_1SDV_20230802T130430_20230802T130455_049697_05F9E1_rtc` | 2023-08-02 13:04:42 | 100 | reference | 1861 | `73a0c3cd960c8287cffba4cc1d491447` |
| `S1A_IW_GRDH_1SDV_20230802T130455_20230802T130520_049697_05F9E1_rtc` | 2023-08-02 13:05:07 | 100 | reference | 1867 | `8279e87dbfddfb04f1a0901069fd06ab` |
| `S1A_IW_GRDH_1SDV_20230804T124741_20230804T124806_049726_05FAC0_rtc` | 2023-08-04 12:47:54 | 129 | reference | 1871 | `7cffa178762cdbae0a6590da7da04ce6` |
| `S1A_IW_GRDH_1SDV_20230804T124806_20230804T124831_049726_05FAC0_rtc` | 2023-08-04 12:48:19 | 129 | reference | 1882 | `e14f54c9b9e66dd7624049813dabdd32` |
| `S1A_IW_GRDH_1SDV_20230804T124831_20230804T124856_049726_05FAC0_rtc` | 2023-08-04 12:48:44 | 129 | reference | 1847 | `a0d64c011edb767ed9a5ec14d7771290` |
| `S1A_IW_GRDH_1SDV_20230804T124856_20230804T124921_049726_05FAC0_rtc` | 2023-08-04 12:49:09 | 129 | reference | 1849 | `3b00485bccf1e462ee4f456ffb609b1a` |
| `S1A_IW_GRDH_1SDV_20230805T005120_20230805T005145_049733_05FAF9_rtc` | 2023-08-05 00:51:32 | 136 | reference | 1841 | `0d7a09175f8594cb6ca6e0a5e6a53d48` |
| `S1A_IW_GRDH_1SDV_20230805T005145_20230805T005210_049733_05FAF9_rtc` | 2023-08-05 00:51:57 | 136 | reference | 1830 | `3d893257572aab3ba5869f0712d3a443` |
| `S1A_IW_GRDH_1SDV_20230805T005210_20230805T005235_049733_05FAF9_rtc` | 2023-08-05 00:52:22 | 136 | reference | 1849 | `8451bacad26510756d5d3d2598c9d744` |
| `S1A_IW_GRDH_1SDV_20230811T124022_20230811T124047_049828_05FE11_rtc` | 2023-08-11 12:40:34 | 56 | event | 1826 | `9a77edcaf6c36b976cdbb8c36b6adbb7` |
| `S1A_IW_GRDH_1SDV_20230812T004313_20230812T004338_049835_05FE52_rtc` | 2023-08-12 00:43:25 | 63 | event | 1832 | `c169bf465c28976f10b48380264f1604` |
| `S1A_IW_GRDH_1SDV_20230812T004338_20230812T004403_049835_05FE52_rtc` | 2023-08-12 00:43:50 | 63 | event | 1840 | `fb78e5996e9613875d790a7272f963ad` |
| `S1A_IW_GRDH_1SDV_20230812T004403_20230812T004428_049835_05FE52_rtc` | 2023-08-12 00:44:15 | 63 | event | 1850 | `449b658afa9626fb4c9c57cbf12278dd` |
| `S1A_IW_GRDH_1SDV_20230814T130406_20230814T130431_049872_05FF9B_rtc` | 2023-08-14 13:04:18 | 100 | event | 1850 | `18f399f44382dfc8fc93a70975a4b877` |
| `S1A_IW_GRDH_1SDV_20230814T130431_20230814T130456_049872_05FF9B_rtc` | 2023-08-14 13:04:43 | 100 | event | 1858 | `fd50d9ec02016262c05a7a8cef4ef547` |
| `S1A_IW_GRDH_1SDV_20230814T130456_20230814T130521_049872_05FF9B_rtc` | 2023-08-14 13:05:08 | 100 | event | 1864 | `ec23458b258dad930b337b95b4b37c40` |
| `S1A_IW_GRDH_1SDV_20230816T124741_20230816T124806_049901_06009F_rtc` | 2023-08-16 12:47:54 | 129 | event | 1873 | `49fbc7ef9662ca3dad9e131a66d83225` |
| `S1A_IW_GRDH_1SDV_20230816T124806_20230816T124831_049901_06009F_rtc` | 2023-08-16 12:48:19 | 129 | event | 1882 | `99676b23778c18288148e9a074aa672b` |
| `S1A_IW_GRDH_1SDV_20230816T124831_20230816T124856_049901_06009F_rtc` | 2023-08-16 12:48:44 | 129 | event | 1848 | `cf2aecaeb40062c8247a4a9731e782a5` |
| `S1A_IW_GRDH_1SDV_20230816T124856_20230816T124921_049901_06009F_rtc` | 2023-08-16 12:49:09 | 129 | event | 1850 | `6f3e29ce9c722115071a37d22f3f7378` |
| `S1A_IW_GRDH_1SDV_20230817T005120_20230817T005145_049908_0600D4_rtc` | 2023-08-17 00:51:32 | 136 | event | 1840 | `581055316be79bdad8db35cccc3f05a9` |
| `S1A_IW_GRDH_1SDV_20230817T005145_20230817T005210_049908_0600D4_rtc` | 2023-08-17 00:51:57 | 136 | event | 1830 | `1514c446e12a4d74f2f086c1addb0574` |
| `S1A_IW_GRDH_1SDV_20230817T005210_20230817T005235_049908_0600D4_rtc` | 2023-08-17 00:52:22 | 136 | event | 1851 | `0fb7fae7e8cab7e02c1ae47e5c13d6ef` |

## 4. Coverage gaps and what they mean

- Grid coverage is ~94% per pass. The remaining ~6% is where no single granule of the
  selected relative orbits reached the bbox corner tiles; those blocks stay `NaN` and
  are excluded from the valid mask rather than counted as dry.
- Of the covered area, only 35.0% survives the analysis mask
  (slope <= 10 deg and elevation <= 3500 m on both passes).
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

- 49/49 granules carry the provider `file:checksum` MD5
  (`file:size` cross-checked, all > 100 MB).
- Derived artefacts are hashed with SHA-256; the current dataset digest is
  `aacc21d9d30e6341ab66fe990f23699cc3c64b463d472e9cac2f48a223520bfe`.
