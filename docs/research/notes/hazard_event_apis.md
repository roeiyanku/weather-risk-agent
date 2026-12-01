# Free US Natural-Hazard Event & Exposure APIs/Datasets (developer profiles, as of 2026-11-30)

Method note: Most facts below were verified by **live HTTP calls made on 2026-11-30** (marked "live test"), plus official pages. `hazards.fema.gov` (NRI website + the NFHL ArcGIS server) and `msc.fema.gov` **refused connections from the researcher's network** (connection reset) on every attempt, while `www.fema.gov`, `services.arcgis.com`, NOAA and USGS hosts all worked. This may be network/geo-filtering on FEMA's side rather than a full outage, but it is a real reliability risk for a prototype; working mirrors are given below.

## Q1. Which single source gives the most cross-hazard coverage with the least effort? (FEMA National Risk Index) — and its limits

### Takeaway
FEMA's National Risk Index (NRI), current version **"December 2025"**, is the best one-stop source: 18 hazards, per-hazard risk score/rating, annualized frequency, exposure and Expected Annual Loss (EAL) in dollars, at county (3,2xx rows) and census-tract (85,154 rows) level, queryable by lat/lon via a public ArcGIS FeatureServer with no key. Limits: it is a modeled, static snapshot (not events), field names changed in the Dec-2025 release (RFLD → IFLD), the standalone NRI site was de-emphasized in favor of FEMA's RAPT tool, and the Future Risk Index was removed.

### Cited Findings
**Version / status**
- Live NRI county service returns `NRI_VER = "December 2025"` for every queried record; service item last modified 2025-12-18 (epoch 1766093159000) — [AGOL search, live test](https://www.arcgis.com/sharing/rest/search?q=%22National%20Risk%20Index%22&f=json); [NRI Counties FeatureServer](https://services.arcgis.com/XG15cJAlne2vxtgt/arcgis/rest/services/National_Risk_Index_Counties/FeatureServer/0?f=json)
- As of Dec 15, 2025 FEMA moved NRI data into the Resilience Analysis and Planning Tool (RAPT); the Dec-2025 update included improved methods for tsunami, inland flooding, landslide and volcanic hazards — [NACCHO summary](https://www.naccho.org/blog/articles/fema-updates-national-risk-index-other-agency-tools); [FEMA bulletin Dec 17 2025](https://content.govdelivery.com/accounts/USDHSFEMA/bulletins/400281e)
- A prior change summary page exists for v1.19 — [NRI change summary v1.19](https://hazards.fema.gov/nri/change-summary-v119) (could not be fetched; connection reset)
- FEMA removed the Future Risk Index from its website in Feb 2025; a recreated version is hosted by Harvard's EJ tracker — [Harvard EELP tracker](https://eelp.law.harvard.edu/?p=10432)
- GAO-26-107894 (Sept 10, 2026), "Improvements Needed to Enhance FEMA's National Risk Index," reviewed the Dec-2025 technical documentation and describes NRI as the only national index combining loss with social vulnerability and resilience — [GAO-26-107894](https://www.gao.gov/products/gao-26-107894)
- A commercial vendor claims FEMA in 2025 "discontinued the standalone NRI website" and reduced access to EAL ratings; however the NRI FeatureServers were live and returning EAL fields on 2026-11-30 — [vendor press release (low reliability)](https://lifestyle.kotaradio.com/story/60665/riskfootprint-releases-version-18-restoring-femas-discontinued-national-risk-index-loss-data/); contradicted in practice by live test of [NRI Counties FeatureServer](https://services.arcgis.com/XG15cJAlne2vxtgt/arcgis/rest/services/National_Risk_Index_Counties/FeatureServer/0)

**Hazard codes (live field list, Dec-2025 schema, 467 fields in county layer)**
- 18 hazard prefixes: AVLN (avalanche), CFLD (coastal flooding), CWAV (cold wave), DRGT (drought), ERQK (earthquake), HAIL, HRCN (hurricane), HWAV (heat wave), **IFLD (Inland Flooding — replaces the older RFLD "Riverine Flooding")**, ISTM (ice storm), LNDS (landslide), LTNG (lightning), SWND (strong wind), TRND (tornado), TSUN (tsunami), VLCN (volcanic), WFIR (wildfire), WNTW (winter weather); plus composite RISK_*, EAL_*, SOVI_*, RESL_* — [NRI Counties layer metadata, live test](https://services.arcgis.com/XG15cJAlne2vxtgt/arcgis/rest/services/National_Risk_Index_Counties/FeatureServer/0?f=json)
- Note: there is no `RFLD_*` or `ICST_*` field in the current service; `outFields=RFLD_EALT` returns HTTP 400 "outFields parameter is invalid" — live test, same URL.
- Per-hazard field suffixes (e.g., for HRCN): `_EVNTS` (number of events), `_AFREQ` (annualized frequency), `_EXP_AREA`, `_EXPB/_EXPP/_EXPPE/_EXPA/_EXPT` (exposure: building $, population, pop-equivalence $, agriculture $, total), `_HLRB/_HLRP/_HLRA/_HLRR` (historic loss ratio), `_EALB/_EALP/_EALPE/_EALA/_EALT` (expected annual loss $), `_EALS/_EALR` (EAL score/rating), `_ALRB/_ALRP/_ALR_NPCTL` (EAL rate & national percentile), `_RISKV/_RISKS/_RISKR` (hazard risk value/score 0–100/rating) — same metadata URL.
- Identifier fields: `STCOFIPS` (5-digit county FIPS), `STATEFIPS`, `COUNTYFIPS`, `POPULATION`, `BUILDVALUE`, `AREA`; tract layer uses `TRACTFIPS` (11-digit) — live test.

**Access**
- County FeatureServer: `https://services.arcgis.com/XG15cJAlne2vxtgt/arcgis/rest/services/National_Risk_Index_Counties/FeatureServer/0` (maxRecordCount 2000, no key). Tract: `.../National_Risk_Index_Census_Tracts/FeatureServer/0` (85,154 features). Also States EAL, Tribal Counties/Tracts, and per-hazard "Annualized Frequency" layers under owner `FEMA_NationalRiskIndex` — [AGOL search, live test](https://www.arcgis.com/sharing/rest/search?q=%22National%20Risk%20Index%22&f=json)
- Point-in-polygon by lat/lon works server-side: `.../National_Risk_Index_Counties/FeatureServer/0/query?geometry=-95.3698,29.7604&geometryType=esriGeometryPoint&inSR=4326&spatialRel=esriSpatialRelIntersects&outFields=COUNTY,STCOFIPS&returnGeometry=false&f=json` returned Harris / 48201 — live test.
- Attribute query: `.../query?where=STCOFIPS IN ('12086','48201')&outFields=...&returnGeometry=false&f=json` — live test.
- Bulk CSV/shapefile/GDB downloads are published on the Data Resources page — [NRI Data Resources](https://hazards.fema.gov/nri/data-resources) (page unreachable from researcher's network; file names/sizes NOT verified).

**Live results (Dec-2025 NRI), Miami-Dade vs Harris County** — [NRI Counties FeatureServer, live test](https://services.arcgis.com/XG15cJAlne2vxtgt/arcgis/rest/services/National_Risk_Index_Counties/FeatureServer/0)

| Field | Miami-Dade (12086) | Harris (48201) |
|---|---|---|
| POPULATION | 2,698,679 | 4,726,200 |
| BUILDVALUE | $358.7B | $838.8B |
| RISK_SCORE / rating | 99.62 Very High | 99.94 Very High |
| EAL_VALT (all hazards, $/yr) | $824.7M | $2,217.7M |
| HRCN_AFREQ (events/yr) | 0.305 | 0.184 |
| HRCN_EALT ($/yr) | $330.6M | $457.9M |
| HRCN_RISKS | 99.96 | 100.0 |
| CFLD_AFREQ | 2.25 | 3.76 |
| CFLD_EALT | $22.8M | $2.5M |
| CFLD_RISKS / rating | 99.6 Very High | 83.2 Relatively High |
| IFLD_AFREQ | 4.0 | 5.14 |
| IFLD_EALT | $355.8M | $1,122.1M |
| IFLD_RISKS | 99.71 | 99.97 |
| SOVI_SCORE | 75.86 | 67.94 |
| RESL_SCORE | 42.91 | 17.88 |

- Tract-level example: the tract containing downtown Miami (25.7617,-80.1918) is 12086006713 with RISK_SCORE 21.9, HRCN_RISKS 90.2, CFLD_RISKS 92.9, IFLD_RISKS 3.9 — shows how much tract values differ from county values — [NRI Census Tracts FeatureServer, live test](https://services.arcgis.com/XG15cJAlne2vxtgt/arcgis/rest/services/National_Risk_Index_Census_Tracts/FeatureServer/0)

### Inferences
- For a 15-hub prototype, NRI alone (one point query per hub against the tract or county layer) gives normalized 0–100 per-hazard scores and $ EAL for hurricane, coastal/inland flood, tornado, hail, strong wind, winter weather, ice storm, heat wave, cold wave — covering essentially every hazard in scope, in ~15 HTTP calls.
- Risk scores are percentile ranks (national), so they saturate near 100 for big metros; EAL in $ and `_EALT/BUILDVALUE` (or `_ALRB`) are better for discriminating among high-risk hubs. County EAL scales with exposure (Harris has 2.3x Miami-Dade's building value), so use rates (`_ALRB`) or tract-level values for "hazard intensity" comparisons.
- Code written against older NRI CSVs (RFLD_*) will break; map RFLD → IFLD.
- NRI is modeled/historical-average, not an event feed; it says nothing about recent events or hub-site flood zone.

### Gaps
- Exact bulk CSV file names/sizes and the numeric version label (e.g., "v1.20") for the Dec-2025 release could not be verified (hazards.fema.gov unreachable). Historically the all-counties CSV zip is tens of MB and the tract CSV a few hundred MB, but this is unverified for Dec-2025.
- Exact methodological changes behind RFLD→IFLD (e.g., whether pluvial/flash flooding is now included) not confirmed; see the NRI Technical Documentation (Dec 2025).

## Q2. Profiles of the other sources (access, format, auth, limits, mapping, caveats)

### Takeaway
All sources are free and keyless. OpenFEMA (declarations, NFIP claims v3) and NOAA bulk files (HURDAT2, IBTrACS, Storm Events CSV, SPC SVRGIS) are fast and reliable and good for event counts; NFHL is the only site-specific flood-zone source but FEMA's own server is flaky and an Esri Living Atlas mirror works; USGS legacy WaterServices is being decommissioned (Q1 2027) in favor of api.waterdata.usgs.gov; NWPS gauge API returns live flood categories.

### Cited Findings

**OpenFEMA — Disaster Declarations Summaries (v2)**
- Endpoint: `https://www.fema.gov/api/open/v2/DisasterDeclarationsSummaries`; 70,620 records, last refresh 2026-11-18 — [OpenFEMA DataSets metadata, live test](https://www.fema.gov/api/open/v1/DataSets?$filter=name%20eq%20%27DisasterDeclarationsSummaries%27)
- OData filtering works: `?$filter=fipsStateCode eq '12' and fipsCountyCode eq '086'&$top=3&$count=true` returned count=43 for Miami-Dade, most recent DR-4834-FL Hurricane Milton (declared 2024-10-11) — live test, [OpenFEMA API](https://www.fema.gov/api/open/v2/DisasterDeclarationsSummaries?$filter=fipsStateCode%20eq%20%2712%27%20and%20fipsCountyCode%20eq%20%27086%27&$top=3&$count=true)
- Key fields (live): femaDeclarationString, disasterNumber, state, declarationType (DR/EM/FM), declarationDate, fyDeclared, incidentType (e.g., "Hurricane", "Flood", "Severe Storm"), declarationTitle, ihProgramDeclared/iaProgramDeclared/paProgramDeclared/hmProgramDeclared, incidentBeginDate/EndDate, fipsStateCode (2-digit), fipsCountyCode (3-digit), placeCode, designatedArea, designatedIncidentTypes (codes like "F,H"), region, lastRefresh — same live test.
- Caveat: one row per declaration per designated area; statewide/tribal declarations use fipsCountyCode "000"; declarations are political/administrative events, not hazard measurements — inference from field structure.
- No API key; rate limit 200 requests per 5 min per IP, max 2 concurrent; NFIP Claims & Policies limited to 100 requests/5 min; HTTP 429 when exceeded; deprecated datasets stay 3 months then 404 — [OpenFEMA API docs](https://www.fema.gov/about/openfema/api) (page last updated Nov 19, 2026)

**OpenFEMA — NFIP Claims (flood-loss proxy)**
- **The dataset is now `NfipClaims` v3** (not `FimaNfipClaims`): `https://www.fema.gov/api/open/v3/NfipClaims`; 2,731,064 records; last refresh 2026-08-04. `/v1|v2|v3/FimaNfipClaims` all return 404 — [OpenFEMA DataSets metadata, live test](https://www.fema.gov/api/open/v1/DataSets?$filter=contains(name,%27Nfip%27)); [data dictionary](https://www.fema.gov/openfema-data-page/nfip-redacted-claims-v3)
- `$filter=countyCode eq '12086'` → 62,063 claims (Miami-Dade); `countyCode eq '48201'` → 170,862 claims (Harris) — live test.
- Fields include dateOfLoss, yearOfLoss, countyCode (5-digit), censusGeoid, latitude/longitude (rounded), floodZoneCurrent, ratedFloodZone, amountPaidOnBuildingClaim, amountPaidOnContentsClaim, buildingDamageAmount, causeOfDamage, floodEvent, waterDepth, reportedZipCode, nfipCommunityName — live test.
- Companion datasets: NfipPolicies v3 (74.8M records), NfipMultipleLossProperties v1, NfipResidentialPenetrationRates v1 — live test.
- Caveat: insured losses only (depends on policy take-up); claims-heavy counties partly reflect NFIP penetration; NFIP Claims endpoint has the lower 100 req/5 min limit — [OpenFEMA API docs](https://www.fema.gov/about/openfema/api).

**FEMA National Flood Hazard Layer (NFHL)**
- Official service: `https://hazards.fema.gov/arcgis/rest/services/public/NFHL/MapServer`; supports map, data and query requests — [FEMA flood map services page](https://hazards.fema.gov/femaportal/resources/flood_map_svc.htm); layer 28 is commonly used as "Flood Hazard Zones" but confirm via `.../MapServer?f=json` (search did not confirm the layer id).
- Typical point query: `.../NFHL/MapServer/28/query?geometry=LON,LAT&geometryType=esriGeometryPoint&inSR=4326&spatialRel=esriSpatialRelIntersects&outFields=FLD_ZONE,ZONE_SUBTY,SFHA_TF,STATIC_BFE&returnGeometry=false&f=json` — **failed (connection reset) from researcher's network on 2026-11-30**, as did msc.fema.gov — live test.
- FEMA has had planned NFHL outages (e.g., Sep 2024 notice) — [FEMA notice](https://www.fema.gov/print/pdf/node/684042); [NFHL status page](https://floodmaps.fema.gov/NFHL/status.shtml)
- **Working mirror (Esri Living Atlas "USA Flood Hazard Areas", reduced set):** `https://services.arcgis.com/P3ePLMYs2RVChkJx/arcgis/rest/services/USA_Flood_Hazard_Reduced_Set_gdb/FeatureServer/0/query?geometry=-80.1918,25.7617&geometryType=esriGeometryPoint&inSR=4326&spatialRel=esriSpatialRelIntersects&outFields=FLD_ZONE,ZONE_SUBTY,SFHA_TF,STATIC_BFE,DFIRM_ID&returnGeometry=false&f=json` returned FLD_ZONE "AE", SFHA_TF "T", STATIC_BFE 12 ft (NGVD29), DFIRM_ID 12086C for downtown Miami; downtown Houston (29.7604,-95.3698) returned no feature — live test. Same NFHL schema (FLD_ZONE, ZONE_SUBTY, SFHA_TF, STATIC_BFE, V_DATUM, DEPTH).
- Other mirrors exist, e.g., NASA-hosted HIFLD copy `https://maps.nccs.nasa.gov/mapping/rest/services/hifld_open/national_flood_hazard/FeatureServer` — [NASA HIFLD layer list](https://maps.nccs.nasa.gov/mapping/rest/services/hifld_open/national_flood_hazard/FeatureServer/layers?f=pjson) (not query-tested)
- Caveat: "reduced set" appears to contain only mapped hazard zones (SFHA / 0.2%); an empty result should be read as "not in a mapped SFHA (likely Zone X or unmapped)", not as zero risk — inference from Houston empty result; NFHL does not cover all counties (unmapped areas).

**NOAA hurricane tracks — HURDAT2 & IBTrACS**
- HURDAT2 text files at `https://www.nhc.noaa.gov/data/hurdat/`; latest Atlantic file `hurdat2-1851-2025-092326.txt` (7.07 MB, last-modified 2026-09-30) and NE Pacific `hurdat2-nepac-1949-2025-092926.txt` — [NHC HURDAT directory, live test](https://www.nhc.noaa.gov/data/hurdat/). Format: header line per storm + 6-hourly fixes (lat/lon, max wind kt, pressure, wind radii from 2004).
- IBTrACS v04r01 North Atlantic CSV: `https://www.ncei.noaa.gov/data/international-best-track-archive-for-climate-stewardship-ibtracs/v04r01/access/csv/ibtracs.NA.list.v04r01.csv` — 57.6 MB, last-modified 2026-11-29 (updated weekly-ish, includes provisional current-season data); also ALL/EP/last3years subsets and netCDF/shapefile — [IBTrACS directory, live test](https://www.ncei.noaa.gov/data/international-best-track-archive-for-climate-stewardship-ibtracs/). Columns used: SID, SEASON, NAME, LAT, LON, USA_WIND (kt); row 2 is a units row (skip it).
- **Live computation (IBTrACS NA, 1975–2025, haversine distance from each 3-hourly fix to city center, storm counted once):** Miami — 25 storms within 100 km (6 at hurricane strength ≥64 kt while within radius), 49 within 200 km (12 hurricane-strength); Houston — 21 within 100 km (6 hurricane), 36 within 200 km (12 hurricane) — computed by researcher from [IBTrACS NA CSV](https://www.ncei.noaa.gov/data/international-best-track-archive-for-climate-stewardship-ibtracs/v04r01/access/csv/ibtracs.NA.list.v04r01.csv).

**NOAA NCEI Storm Events Database**
- Bulk CSV directory: `https://www.ncei.noaa.gov/pub/data/swdi/stormevents/csvfiles/`, files `StormEvents_details-ftp_v1.0_dYYYY_cYYYYMMDD.csv.gz` plus `_locations` and `_fatalities`; multiple creation-date versions coexist (pick the latest `c` date per year) — [NCEI directory, live test](https://www.ncei.noaa.gov/pub/data/swdi/stormevents/csvfiles/)
- Sizes (gzip): d2024 ≈ 16.0 MB, d2025 ≈ 15.6 MB, d2026 (partial) ≈ 11.6 MB — live test (Content-Length).
- **Data lag:** the d2026 file created 2026-11-19 contains events Jan–Aug 2026 only (63,151 rows) → roughly a 3-month lag — live test.
- 51 columns incl. EVENT_TYPE, STATE_FIPS, CZ_TYPE (C=county, Z=NWS forecast zone), CZ_FIPS, CZ_NAME, BEGIN/END_DATE_TIME, DAMAGE_PROPERTY/DAMAGE_CROPS (strings like "10.00K"), MAGNITUDE (hail in., wind kt), TOR_F_SCALE, BEGIN_LAT/LON, END_LAT/LON, narratives. In 2026: 37,532 county-typed vs 25,617 zone-typed rows — live test. Example: Harris County (STATE_FIPS 48, CZ_TYPE C, CZ_FIPS 201) Jan–Aug 2026: 10 Thunderstorm Wind, 8 Hail, 8 Flash Flood — live test.
- Web UI moved from `ncei.noaa.gov/stormevents/` to `ncei.noaa.gov/access/storm-events-database` (notice Jul 24, 2026; old service retirement planned Aug 25, 2026; same data/update frequency; adds map search & PDF reports) — [NESDIS notice](https://www.nesdis.noaa.gov/news/location-change-storm-events-database). Bulk CSV directory still live as of 2026-11-30 — live test.
- Related retirement: NCEI stopped updating the Billion-Dollar Weather and Climate Disasters product in May 2025 (1980–2024 remains); Climate Central took it over — [NESDIS notice](https://www.nesdis.noaa.gov/about/documents-reports/notice-of-changes/2025-notice-of-changes/billion-dollar-weather-and-climate-disasters); [Fox Weather](https://www.foxweather.com/weather-news/noaa-billion-dollar-disaster-database-returns-climate-central)

**NOAA SPC SVRGIS (tornado/hail/wind)**
- Downloads at `https://www.spc.noaa.gov/gis/svrgis/`: `zipped/1950-2025-torn-aspath.zip`, `1950-2025-torn-initpoint.zip`, `1955-2025-hail-aspath.zip`, `1955-2025-hail-initpoint.zip`, `1955-2025-wind-aspath.zip`, `1955-2025-wind-initpoint.zip` (shapefiles; data through 2025); `1955-2025-hail-initpoint.zip` is 17.7 MB — [SPC SVRGIS page, live test](https://www.spc.noaa.gov/gis/svrgis/)
- Caveat: point/path geometries are ideal for "count of reports within N km of hub"; report counts are biased toward populated areas.

**USGS Water Data / NWS NWPS (river flooding)**
- New OGC API: `https://api.waterdata.usgs.gov/ogcapi/v0/collections` lists collections incl. `monitoring-locations`, `continuous`, `daily`, `latest-continuous`, `peaks`, `field-measurements`, `time-series-metadata` — live test. Example: `.../collections/peaks/items?monitoring_location_id=USGS-08074000&f=json` (Buffalo Bayou at Houston) returned annual peak gage heights as GeoJSON — live test.
- Legacy `waterservices.usgs.gov` still answered on 2026-11-30 (HTTP 200) but is superseded; USGS says migrate before Nov 16, 2026, redirect/outage windows Jan 27, Feb 15 and Feb 22, 2027; DOI bulletin gives Feb 22, 2027 decommission with degradation from Nov 2026 — [USGS blog: WaterServices decommission](https://waterdata.usgs.gov/blog/api-waterservices-decom); [DOI/USGS bulletin](https://content.govdelivery.com/accounts/USDOIGS/bulletins/42b03d7)
- Python: USGS `dataretrieval` package targets the new APIs — [USGS Water Data APIs](https://www.usgs.gov/tools/usgs-water-data-apis) (package details not verified this session).
- NWPS gauges API: `https://api.water.noaa.gov/nwps/v1/gauges?bbox.xmin=-95.6&bbox.ymin=29.6&bbox.xmax=-95.2&bbox.ymax=29.9&srid=EPSG_4326` returned gauges (e.g., BBST2 Buffalo Bayou at Shepherd Dr) with lat/lon and live status `floodCategory` ("no_flooding", etc.) and observed stage — [NWPS API, live test](https://api.water.noaa.gov/nwps/v1/gauges?bbox.xmin=-95.6&bbox.ymin=29.6&bbox.xmax=-95.2&bbox.ymax=29.9&srid=EPSG_4326). No key.

### Inferences
- Lat/lon → source mapping recipes:
  - County FIPS: point-query the NRI county FeatureServer (returns STCOFIPS) or use Census geocoder/TIGER shapes; then filter OpenFEMA (`fipsStateCode`+`fipsCountyCode`), NfipClaims (`countyCode` 5-digit), Storm Events (`STATE_FIPS` + `CZ_FIPS` where `CZ_TYPE=='C'`; zone-type events need an NWS zone→county crosswalk or BEGIN_LAT/LON distance).
  - Tracks/reports: haversine distance from hub to every IBTrACS/HURDAT2 fix or SVRGIS point; count unique storm IDs within N km (pure pandas/numpy, ~60 MB file, seconds).
  - Polygons: ArcGIS REST `esriSpatialRelIntersects` point query (NRI tracts, NFHL) — no GIS library needed; or geopandas `sjoin` on downloaded shapefiles.
- Storm Events: ~16 MB/yr × 10–20 years is a manageable download; zone-based winter/heat events (CZ_TYPE=Z) will be missed by a naive county-FIPS filter.
- USGS/NWPS are better for real-time monitoring than for a static exposure score; for exposure, NRI IFLD plus NFHL zone plus NFIP claims is sufficient in a 1-day prototype.
- tropycal (Python) can read HURDAT2/IBTrACS and do storms-near-point queries, but a 20-line haversine script on the IBTrACS CSV (as done above) avoids the dependency (tropycal not verified this session).

### Gaps
- NFHL official server reliability could not be measured (unreachable from researcher's network); layer id 28 not confirmed this session.
- OpenFEMA max `$top` per request and `$format` options (csv/parquet) not confirmed from the docs page fetched (OpenFEMA v2 historically allows up to 10,000 rows per call — unverified).
- No numeric rate limits published for NWPS, USGS OGC API (USGS supports optional API keys for higher limits — unverified), or ArcGIS Online feature services.

## Q3. Best way to answer "Compare Miami and Houston in terms of hurricane and flood exposure" with real data

### Takeaway
Combine four keyless calls: NRI county/tract (modeled frequency + $ EAL for HRCN, CFLD, IFLD), IBTrACS (historical storm passages within 100/200 km), OpenFEMA declarations + NfipClaims (realized disasters and insured flood losses), and NFHL (flood zone at the actual hub coordinates). Live data shows similar hurricane exposure (Miami more frequent per NRI; Houston higher $ loss due to larger exposure) and markedly higher inland-flood loss in Houston, while Miami dominates coastal flood.

### Cited Findings
- NRI (Dec 2025): hurricane annualized frequency 0.305/yr Miami-Dade vs 0.184/yr Harris; hurricane EAL $330.6M vs $457.9M; coastal-flood EAL $22.8M vs $2.5M (risk 99.6 vs 83.2); inland-flood EAL $355.8M vs $1,122.1M — [NRI Counties FeatureServer, live test](https://services.arcgis.com/XG15cJAlne2vxtgt/arcgis/rest/services/National_Risk_Index_Counties/FeatureServer/0)
- IBTrACS 1975–2025: storms within 200 km — Miami 49 (12 hurricane-strength), Houston 36 (12 hurricane-strength); within 100 km — 25 vs 21 (6 vs 6 hurricane-strength) — researcher computation from [IBTrACS NA CSV](https://www.ncei.noaa.gov/data/international-best-track-archive-for-climate-stewardship-ibtracs/v04r01/access/csv/ibtracs.NA.list.v04r01.csv)
- NFIP claims (all years): Miami-Dade 62,063 vs Harris 170,862 — [OpenFEMA NfipClaims v3, live test](https://www.fema.gov/api/open/v3/NfipClaims)
- Disaster declarations: Miami-Dade has 43 declaration-area records (latest DR-4834 Hurricane Milton) — [OpenFEMA DisasterDeclarationsSummaries, live test](https://www.fema.gov/api/open/v2/DisasterDeclarationsSummaries)
- NFHL: downtown Miami point is in Zone AE (SFHA, BFE 12 ft NGVD29); downtown Houston point not in a mapped SFHA in the Living Atlas reduced set — [Living Atlas USA Flood Hazard Areas, live test](https://services.arcgis.com/P3ePLMYs2RVChkJx/arcgis/rest/services/USA_Flood_Hazard_Reduced_Set_gdb/FeatureServer/0)

### Inferences
- Suggested hub score: per hazard, use NRI tract `_RISKS` (or `_ALRB` loss rate) as the base, plus site-level modifiers (NFHL SFHA flag; IBTrACS hurricane passages within 100 km per decade; NFIP $ paid per county normalized by NRI BUILDVALUE). Present raw numbers alongside scores since NRI scores saturate near 100 for both cities.
- For the Houston Harvey-type risk (rainfall/inland flooding), NRI IFLD and NFIP claims capture it far better than track-distance counts or NFHL zones.
- Counts of Miami-Dade declarations for hurricanes specifically can be obtained by adding `and incidentType eq 'Hurricane'` (not run separately).

### Gaps
- Harris County declaration count and NFIP $ totals (sum of paid amounts) were not computed (requires paging through 62k/171k claims at 100 req/5 min, or using the bulk file).
- Hub coordinates for the actual 15 distribution hubs were not provided; city-center points were used as illustrations only.
