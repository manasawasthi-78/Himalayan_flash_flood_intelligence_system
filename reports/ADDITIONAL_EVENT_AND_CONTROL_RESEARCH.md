# Additional Event and Control Research

**Result: WARN - candidates documented; no external records were silently ingested or relabelled.**

## Independent-event candidates

These sources identify events that may expand an event catalogue only after location, date window, extent, licensing, and independence are manually verified. They are not cell-level flood labels.

| Candidate | Source | Potential use | Current decision |
| --- | --- | --- | --- |
| 12 September 2010 Kharahal Valley flood | [HPSDMA flood hazards](https://hpsdma.nic.in/Index1.aspx?langid=1&lev=3&lid=4762&lsid=4864&pid=70) | Event context and a candidate acquisition window | Catalog candidate only. |
| 15–17 June 2013 flash-flood period | [HPSDMA 2013 report](https://hpsdma.nic.in/admnis/admin/showimg.aspx?ID=3633) | Broad event/date context across all 12 districts | Not suitable as a cell-level extent without independent spatial evidence. |
| 2021 Kangra flooding | [HPCCC reports page](https://www.hpccc.hp.gov.in/Reports.aspx) | Possible local-event evidence | Locate the underlying report and validate coverage first. |
| 2021 Lahaul-Spiti river blockade / landslide | [NRSC Bhuvan event 13-FLD-2021-HP](https://bhuvan.nrsc.gov.in/landslide/Himachal_landslide_16Aug21.pdf) | Hazard context | Not automatically a flood-extent label. |
| Kullu historical flood-hazard inventory | [GBPIHED HiFlo-DAT description](https://www.gbpihed.gov.in/Key_research_detail.php?Res_id=Res_6173920861756561534) | Potential research catalogue | Verify access, provenance, and licence before use. |

## Independent flood-extent leads

- [Copernicus Global Flood Monitoring](https://emergency.copernicus.eu/data/) provides observed Sentinel-1 flood/reference-water products and metadata. Confirm geographic/temporal coverage and product quality before using it as an independent label source.
- [NASA HydroSAR classifications](https://science.data.nasa.gov/disasters/data-gallery/hydrosar-s1-classifications) are post-event inundation classifications; treat them as research/experimental evidence, not ground truth.
- [NASA LANCE Flood Products](https://lance.modaps.eosdis.nasa.gov/flood/) provide daily MODIS/VIIRS observations at roughly 250 m. Cloud, shadow, and surface-condition masks must be retained.
- [GloFAS](https://global-flood.emergency.copernicus.eu/general-information/about-glofas) is useful contextual hydrological information but does not supply an operational flash-flood label or independent high-resolution extent for this project.

## Dry-control protocol before training

No candidate dry cells are created by this research note. A future control must have: (1) temporal separation from every known event and acquisition gap, (2) an independently clear observation with QA masks, (3) no mapped inundation in an independent extent source, (4) no ambiguous SAR/optical condition, (5) spatial grouping away from the matching event footprint, and (6) retained source/date/quality provenance. Missing detection is not a negative label.

## Phase 4.7 decision

The above research does **not** change the real-data training NO-GO. The project still lacks sufficiently independent adjudicated event extents, verified dry controls, robust temporal alignment, and leakage-safe event-held-out validation.

