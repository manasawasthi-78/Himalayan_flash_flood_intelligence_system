# Event comparison — Phase 4.5 candidate screening

Generated 2026-11-15 12:50 UTC.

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

### Himachal Pradesh, July 2023

- **Dates:** 8-12 July 2023 (and 22-23 August 2023)
- **Region:** Himachal Pradesh
- **Authoritative documentation:** IMD Meteorological Centre Shimla, 'Unprecedented Rainfall in Himachal Pradesh 08.07.2023-12.07.2023': 224.1 mm in 5 days against 42.2 mm normal (+431%); HP SEOC cumulative report to 13.09.2023 lists 72 flash-flood incidents; HPSDMA 187 deaths to 30 July 2023
  <https://imgs.mongabay.com/wp-content/uploads/sites/30/2023/09/26114250/HP-Met-department-monsoon-report-_compressed.pdf>
- **Global Flood Database:** 0 archives: no GFD archive has a date span overlapping 5-20 July 2023 (GFD v1.4 ends 2018-12-10)
- **Other satellite products:** HDX 'India Floods: Flood Proxy Maps, Jul 2023' (EOS-RS/ARIA Sentinel-1) contains 3 resources, all New Delhi and Northern Haryana tiles; no Himachal Pradesh tile
- **Decision:** NOT LABELLED — no satellite extent product exists for the state
### Himachal Pradesh, August 2023

- **Dates:** 11-14 August 2023
- **Region:** Himachal Pradesh
- **Authoritative documentation:** Same IMD Shimla report: 111.9 mm in 4 days against 41.7 mm normal (+168%); IMD lists station records 14.08.2023 (Kangra Aero 273.4 mm, Sujanpur Tira 254.0 mm, Dharmsala 250.2 mm)
  <https://mausam.imd.gov.in/shimla/mcdata/monsoon/images/Monsoon%20in%20HP/monsoon2023.pdf>
- **Global Flood Database:** 0 archives: no GFD archive overlaps 8-25 August 2023
- **Other satellite products:** no Himachal product found on HDX (search 'himachal+flood' returned 0 results)
- **Decision:** NOT LABELLED — no satellite extent product exists for the state
### Uttarakhand, June 2013 (Kedarnath)

- **Dates:** 16-18 June 2013
- **Region:** Uttarakhand
- **Authoritative documentation:** IMD report 'Heavy rainfall over Uttarakhand during 16-18 June 2013' (max 28 cm at Haldwani, 18 June); Allen et al. (2016) Landslides 13:1479-1491 documents >6000 deaths and the Kedarnath lake-outburst debris flow of 16-17 June
  <https://www.emc.ncep.noaa.gov/monsoondesk/ppts/ndisasters/UK_Disaster.pdf>
- **Global Flood Database:** 0 archives: no GFD archive overlaps 14-24 June 2013; the event is also absent from the DFO master list (no Uttarakhand/Kedarnath entry)
- **Other satellite products:** no Kedarnath 2013 extent product found on HDX in this run
- **Decision:** NOT LABELLED — documented disaster, no satellite extent in either catalogue
### Himachal Pradesh, August 2005

- **Dates:** premise checked: not supported as an August event
- **Region:** Himachal Pradesh
- **Authoritative documentation:** HPSDMA 'Flood Hazards' places the 2005 flash floods in July (Pabbar/Rohru; Baspa at Sangla on 7 July 2005, 6 bridges and 600 m link road lost); NIDM archival record places the 2005 Parechu/Sutluj flood in June; IMD situation reports for 5 and 8 August 2005 record only moderate-to-heavy rainfall in Himachal with 'no river flowing above the warning level'
  <https://www.hpsdma.nic.in/Contents.aspx?langid=1&lev=3&lid=4762&lsid=4864&pid=70>
- **Global Flood Database:** 11 archives overlap August 2005; screening their bundled metadata found none centred on the Himalaya, but DFO_2689 (5 Jul-14 Aug 2005) does contain 149 flooded Himachal cells
- **Other satellite products:** not needed: the GFD archive supplied extents
- **Decision:** RECLASSIFIED — the documented 2005 Himachal floods are June-July (Parechu, Baspa, Pabbar); the August label is not supported by any record found. GFD 2689 is used as the July-2005 event, with an explicit 41-day composite caveat

## 4. What this means for the project

The binding constraint on Himalayan flash-flood labels is not effort, it is **satellite
coverage**: the two catalogues this project can reach cover 2000-2018 (GFD) and do not
contain the region's most destructive recent events (Kedarnath 2013, Himachal 2023). Adding
events therefore requires either (a) a different extent source (Sentinel-1 derived, Copernicus
EMS, or NRSC/ISRO flood layers), or (b) accepting a small, caveated two-event sample.

Neither is a modelling question, which is why Phase 4.5 stopped at two events rather than
manufacturing more.
