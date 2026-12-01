# Free US Weather Observation APIs and Datasets (developer profiles, as of Nov 2026)

## Which source best answers "What percentage of days in Denver last year had snowfall?" (reanalysis vs station)

### Takeaway
For a factual "snow days" count, use the GHCN-Daily SNOW element from the official airport station (Denver International Airport). The no-token NCEI Access Data Service (`dataset=daily-summaries`) serves it in one HTTP call per station. Open-Meteo/ERA5 `snowfall_sum` is easier and gap-free, but it is a ~11-25 km modelled grid value, not a measurement. Its snow-day counts are likely to differ from station counts, both in magnitude and because ERA5 is known to drizzle (spurious light precipitation). To limit that, use a threshold such as >= 0.1 in / 0.25 cm rather than > 0.

### Cited Findings
**Station side (GHCN-Daily / Denver):**
- NWS Boulder: Denver's official snow observations moved to Denver International Airport in fall 2007, with four observations a day. Central Park remains a once-daily COOP site — [CPR News, 2023](https://cpr.org/2023/01/23/denvers-official-weather-reports-come-from-dia-heres-why-and-how-you-can-help-complete-it)
- The DIA snow site relies on human observers. An NWS official said it needs a human backup, and 9News reported that NWS trained DIA security guards to measure snow every 6 hours. This means snow reporting depends on staffing (a completeness risk) — [CPR News](https://cpr.org/2023/01/23/denvers-official-weather-reports-come-from-dia-heres-why-and-how-you-can-help-complete-it); [9News](https://9news.com/article/weather/why-denvers-official-snow-measurements-come-from-dia/73-fd0eca33-1f6e-4734-a4ca-2b6001f18a67)
- Official "Denver" snowfall can differ sharply from nearby neighborhoods. One news piece asked why the official figure was only 5.7 in during a storm, which shows point measurements are highly local — [Yahoo News](https://news.yahoo.com/why-official-snow-figure-denver-160709425.html)
- The NWS Boulder seasonal snowfall page and the "how to measure snow" guidance are the reference for official Denver values — [NWS BOU Seasonal Snowfall](https://www.weather.gov/bou/SeasonalSnowfall?lv=true); [NWS BOU measure snow](https://weather.gov/bou/measuresnow)
- GHCN-Daily element definitions: SNOW = snowfall (mm), SNWD = snow depth (mm), PRCP = precipitation (tenths of mm), TMAX/TMIN (tenths of °C), WSF2 = fastest 2-minute wind speed, WSFG = peak gust wind speed (tenths of m/s). The raw files use scaled integers. The Access Data Service converts them when `units=metric` or `units=standard` is set — [GHCN-Daily readme](https://www.ncei.noaa.gov/pub/data/ghcn/daily/readme.txt); [NCEI ADS docs](https://www.ncei.noaa.gov/support/access-data-service-api-user-documentation)

**Reanalysis side (ERA5 via Open-Meteo):**
- Open-Meteo `snowfall_sum` is a daily sum in cm. `precipitation_sum` includes rain, showers and snowfall. `snow_depth` is hourly only (there is no daily snow-depth variable) — [Open-Meteo Historical API docs](https://open-meteo.com/en/docs/historical-weather-api)
- Open-Meteo itself warns that ERA5-Land snow depth "tends to be overestimated" and has limited spatial resolution — [Open-Meteo Historical API docs](https://open-meteo.com/en/docs/historical-weather-api)
- ERA5 snow-depth bias depends on elevation. ERA5 is biased negative below about 600 m in Central Europe, and ERA5-Land tends to overestimate snow — [Stachura & Ustrnul, The Cryosphere 2026](https://tc.copernicus.org/articles/20/2295/2026/tc-20-2295-2026.pdf)
- ERA5 overestimates low-intensity rainfall, which can create fictitious light snowfall events (Alpine study) — [MDPI Climate 11(7):154](https://www.mdpi.com/2225-1154/11/7/154)
- In a CONUS benchmark against more than 18,000 stations, ERA5 overestimates wind in much of the eastern US and underestimates it in the West. Gust and wind values therefore carry systematic regional bias — [WeatherReal, arXiv 2409.09371](https://arxiv.org/pdf/2409.09371)
- ECMWF documented an ERA5T (near-real-time preliminary ERA5) snow-depth issue for July–November 2024, so recent data may be revised — [ECMWF Confluence: ERA5T issue in snow depth Jul–Nov 2024](https://confluence.ecmwf.int/spaces/CKB/pages/462891857/ERA5T+issue+in+snow+depth+-+July-November+2024)

### Inferences
- Denver specifics: DIA sits at about 1,650 m on the plains. ERA5's ~25 km cell (ERA5-Land ~11 km) blends terrain, and Front Range upslope snow is sharply localized. ERA5 day counts could therefore plausibly differ from DIA counts by a meaningful margin. Treat ERA5 as "climatological signal", not "official count".
- Recommended prototype approach: compute `pct_snow_days = (SNOW > 0).sum() / count(non-missing SNOW days)` from GHCN-Daily USW00003017 (Denver Intl AP). Report the missing-day count alongside it, and use Open-Meteo as a cross-check or fallback for gaps. Also report the result at a >= 2.5 mm (0.1 in) threshold to limit "trace" and model-drizzle effects. (Trace snowfall is stored as 0 in GHCN with a "T" measurement flag, so `includeAttributes=true` is needed to detect it.)
- Station ID USW00003017 for Denver Intl AP comes from standard GHCN WBAN-based naming. Verify it in the station list (`ghcnd-stations.txt`) before relying on it.

### Gaps
- I found no peer-reviewed study that directly validates ERA5 daily *snowfall occurrence* against US station observations (GHCN/COOP). The search surfaced only snow-depth/SWE and European studies.
- I found no Open-Meteo GitHub issue specifically discussing `snowfall_sum` bias.
- Denver-specific missing-day rates for SNOW at USW00003017 in 2025 were not verified. Check them empirically in the prototype.
- The trace-flag handling ("T" in the measurement flag) and the readme element definitions come from the readme URL above. I did not re-fetch it in this session.

## Which source is easiest to use without a key for ~15 locations × 5-10 years of daily data? (Source-by-source profiles)

### Takeaway
Open-Meteo Historical API is the easiest. It needs no key, accepts multiple comma-separated locations per call, covers 1940 to present, and returns all target daily variables in one JSON. 15 locations × 10 years fits in roughly 15 calls, far under 10k/day. Its limits are that it is reanalysis, not observation, and that free use is non-commercial only. The NCEI Access Data Service is the no-key station-data equivalent. It takes one GET per station (or a comma list) with a multi-year range, returns CSV/JSON, and has no documented limits. CDO v2 needs a token and has a 1-year-per-request cap, so it is the least convenient. Meteostat is the friendliest licence (CC BY 4.0, commercial OK).

### Cited Findings

#### 1. Open-Meteo Historical Weather API
- Endpoint `https://archive-api.open-meteo.com/v1/archive`. Example: `?latitude=52.52&longitude=13.41&start_date=...&end_date=...&daily=...` — [Open-Meteo docs](https://open-meteo.com/en/docs/historical-weather-api)
- Datasets: ERA5 0.25° (~25 km), 1940–present, 5-day delay; ERA5-Land 0.1° (~11 km), 1950–present, 5-day delay; ECMWF IFS 9 km, 2017–present, no delay; CERRA 5 km (Europe only); ERA5-Ensemble 0.5°; IFS Assimilation Long-Window 9 km, 2024–present, 2-day delay — [Open-Meteo docs](https://open-meteo.com/en/docs/historical-weather-api)
- For multi-decade consistency, Open-Meteo recommends using only ERA5 or ERA5-Land. ERA5-Land lacks direct precipitation and wind, which are filled from ERA5 in the "ERA5-Seamless" option. IFS has no snow depth — [Open-Meteo docs](https://open-meteo.com/en/docs/historical-weather-api)
- Daily variables include `weather_code` (most severe condition of the day), `temperature_2m_max/min`, `precipitation_sum`, `rain_sum`, `snowfall_sum` (cm), `wind_speed_10m_max`, `wind_gusts_10m_max`. Thunderstorm detection in weather codes is limited — [Open-Meteo docs](https://open-meteo.com/en/docs/historical-weather-api)
- Multiple locations: comma-separated `latitude=52.52,48.85&longitude=13.41,2.35`. JSON returns a list. CSV/XLSX add a `location_id` column — [Open-Meteo docs](https://open-meteo.com/en/docs/historical-weather-api)
- Free tier: under 600 calls/min, 5,000/hour, 10,000/day and 300,000/month, applied per IP and per application. Open-Meteo may block abusers without notice — [Open-Meteo Terms](https://open-meteo.com/en/terms)
- Free use is **non-commercial only**: subscription or ad-supported apps, commercial products and "undisclosed research at commercial companies" count as commercial. Data is CC BY 4.0, so attribution is required. Paid plans (Standard 1M/month, Professional 5M, Enterprise 50M+ calls) allow commercial use — [Open-Meteo Terms](https://open-meteo.com/en/terms)
- Python: the docs page shows a "Python" code tab, but the page fetched did not name the client. (The tab generates code using the `openmeteo-requests` package with `requests-cache` and `retry-requests`; plain `requests` also works.) — [Open-Meteo docs](https://open-meteo.com/en/docs/historical-weather-api)
- The Climate API (CMIP6 downscaled projections) and the Forecast API (`api.open-meteo.com/v1/forecast`, up to 16 days, with `past_days`) share the same free terms. They are not observation sources.

#### 2. NOAA NCEI Access Data Service (ADS), no token
- Base `https://www.ncei.noaa.gov/access/services/data/v1`, GET only, HTTPS only. Parameters: `dataset`, `stations` (comma list), `startDate`/`endDate` (ISO 8601), `dataTypes` (comma list, case-sensitive), `format` (csv default, ssv, json, pdf, netcdf), `units` (metric/standard), `includeAttributes` — [NCEI ADS docs](https://www.ncei.noaa.gov/support/access-data-service-api-user-documentation)
- Example: `https://www.ncei.noaa.gov/access/services/data/v1?dataset=daily-summaries&stations=USC00457180,USC00390043&startDate=1941-12-07&endDate=1945-07-12&format=json`. The docs mention no token, rate limit or size limit — [NCEI ADS docs](https://www.ncei.noaa.gov/support/access-data-service-api-user-documentation)
- A NESDIS notice says NCEI is moving online service for GHCNd ("Daily Summaries") from CDO v2 to "Common Access" (i.e., ADS). Bulk download and GIS locations are unchanged — [NESDIS notice](https://www.nesdis.noaa.gov/node/151) (via search summary)
- Prototype call for Denver: `...?dataset=daily-summaries&stations=USW00003017&startDate=2025-01-01&endDate=2025-12-31&dataTypes=SNOW,SNWD,PRCP,TMAX,TMIN,WSF2,WSFG&units=standard&includeAttributes=true&format=json`. This is assembled from the documented parameters and has not been executed.

#### 3. NOAA NCEI Climate Data Online (CDO) Web Services v2, token
- Base `https://www.ncei.noaa.gov/cdo-web/api/v2/{datasets|datacategories|datatypes|locationcategories|locations|stations|data}`. A token is required in a `token` HTTP header (free from `/cdo-web/token`) — [CDO v2 docs](https://www.ncdc.noaa.gov/cdo-web/webservices/v2)
- Limits: 5 requests/second and 10,000/day per token. `limit` defaults to 25 with a max of 1000 (pagination via `offset`). Daily data requests are capped at a **1-year range** (annual/monthly at 10 years) — [CDO v2 docs](https://www.ncdc.noaa.gov/cdo-web/webservices/v2)
- Example: `/data?datasetid=GHCND&locationid=ZIP:28801&startdate=2010-05-01&enddate=2010-05-01` — [CDO v2 docs](https://www.ncdc.noaa.gov/cdo-web/webservices/v2)
- Its main advantage is discovery. The `/stations` endpoint with `extent`/`locationid` (e.g., `CITY:...`) and `datacoverage` helps find airport stations and their completeness.

#### 4. GHCN-Daily bulk
- Per-station files and `ghcnd-stations.txt`/`ghcnd-inventory.txt` are at `https://www.ncei.noaa.gov/pub/data/ghcn/daily/`, and the dataset is also on the NOAA Open Data Dissemination (AWS) program. Element definitions are in the readme — [GHCN-Daily readme](https://www.ncei.noaa.gov/pub/data/ghcn/daily/readme.txt)
- Completeness caveat: many first-order (airport, USW) stations have WSF2/WSFG but not every station has SNOW/SNWD. COOP stations have SNOW but no wind. Station choice per city matters, and `ghcnd-inventory.txt` lists element years per station.

#### 5. NOAA U.S. Climate Normals 1991–2020
- Daily normals are a direct download at `https://www.ncei.noaa.gov/data/normals-daily/1991-2020/` (per-station CSV). They are also available via the NCEI Common Access search (`/access/search/data-search/normals-daily-1991-2020`) and AWS S3 `noaa-normals-pds` (`normals-daily/1991-2020/`). There are monthly, annual/seasonal and hourly variants, plus a 2006–2020 15-year set — [data.gov catalog: Daily Normals](https://catalog.data.gov/dataset/u-s-climate-normals-2020-u-s-daily-climate-normals-1991-2020); [NCEI metadata C01621](https://www.ncei.noaa.gov/metadata/geoportal/rest/metadata/item/gov.noaa.ncdc:C01621/html)
- Annual/seasonal normals include snowfall-day-count style statistics (e.g., probability of snowfall >= thresholds), which are useful for "typical % of snow days" baselines — [data.gov Annual/Seasonal Normals](https://catalog.data.gov/dataset/u-s-climate-normals-2020-u-s-annual-seasonal-climate-normals-1991-2020). The exact field names were not verified in this session.

#### 6. Meteostat
- Licence: data redistributed by Meteostat is **CC BY 4.0, commercial use permitted**. Attribution is required (e.g., "Source: Meteostat, Deutscher Wetterdienst"), and the Python library has an `attribution` feature. Data fetched directly from a provider through the library falls under that provider's licence — [Meteostat License](https://dev.meteostat.net/license)
- Terms: there is no charge for the data itself. Access may be discontinued or blocked without notice. The data is "not intended to be used in any context where human life or property may be at risk" — [Meteostat Terms](https://dev.meteostat.net/terms)
- Python library: a 2.x line exists (latest seen 2.2.3; 2.1.4 also referenced). The 1.x line ended around 1.7.x. Changelog details for 2.0 were not found, so expect API differences from older 1.x tutorials (`Point`, `Daily`) — [ecosyste.ms Meteostat releases](https://ost.ecosyste.ms/projects/859); [GitHub releases](https://www.github.com/meteostat/meteostat-python/releases)
- Meteostat's daily data is largely derived from NOAA ISD/GHCN plus DWD for the US, with gap-filling from models. This is general knowledge and was not verified this session.

#### 7. NWS API (api.weather.gov), live alerts
- No key. A **User-Agent header is required** and should include a contact (website/email). The docs say an API key may replace this in the future. Rate limits exist but are not published, and the advice is to retry after about 5 seconds — [NWS API docs](https://www.weather.gov/documentation/services-web-api)
- Alerts: `/alerts/active?area=KS` (by state). `/alerts/active` is `/alerts?active=true`. `/alerts` covers only the **past 7 days**, and NCEI holds the official archive. Point/zone/event filters are in the OpenAPI "Specification" tab, e.g. `/alerts/active?point=39.74,-104.99` and `event=Winter Storm Warning`. The point/event parameters come from the spec, not this page — [NWS API docs](https://www.weather.gov/documentation/services-web-api)
- Formats: GeoJSON by default. JSON-LD, CAP (`Accept: application/cap+xml`) and ATOM are also available — [NWS API docs](https://www.weather.gov/documentation/services-web-api)
- 2025–26 changes: observation gusts were always null until a MADIS fix on 2 Oct 2025. Observation precipitation is rounded to the nearest cm (15 Dec 2025), so small amounts can show as 0. Forecasts dropped past periods (7 Jan 2026). Radar queue endpoints were limited (17 Mar 2026). Only 7 days of station observations are retained — [NWS API docs](https://www.weather.gov/documentation/services-web-api)
- Alert naming change: "Excessive Heat Warning/Watch" became **"Extreme Heat Warning/Watch"** effective about March 4, 2025 (Hazard Simplification). The VTEC code changed from EH to XH, criteria are unchanged, and Heat Advisory is unchanged — [NWS news 250310](https://www.weather.gov/news/250310-heat-hazard); [NWS SCN 24-88](https://www.weather.gov/media/tbw/heat/scn24-88_heat_haz_simp.pdf)

#### 8. Iowa Environmental Mesonet (IEM): historical NWS warnings (VTEC)
- JSON services: `vtec_events_bypoint.py`, `vtec_events_byugc.py`, `vtec_events_bystate.py`, `vtec_events_bywfo.py`, `sbw_by_point.py` (storm-based polygon warnings), `geojson/sbw.py` and others. They are offered "as-is and without warranty", free "for any lawful purpose", and no rate limits are published. Each has a `?help` page — [IEM JSON services](https://mesonet.agron.iastate.edu/json/)
- `vtec_events_bypoint.py` parameters: `lat`, `lon`, `sdate`, `edate`, `buffer` (0–1°), `at`, and `fmt` (json/csv, plus xlsx in examples). Example: `https://mesonet.agron.iastate.edu/json/vtec_events_bypoint.py?lat=41.99&lon=-93.61`. Results are UGC (county/zone)-based. For storm-based warnings (tornado, severe thunderstorm, flash flood) UGC matches are not the official warning area, so use `sbw_by_point.py` for those — [IEM vtec_events_bypoint help](https://mesonet.agron.iastate.edu/json/vtec_events_bypoint.py?help)
- Counting "warning days" per location: query by point for 5–10 years and filter on phenomena/significance (WS.W Winter Storm Warning, HU.W Hurricane, FL.W/FA.W Flood, XH.W/EH.W heat). Expand each event's issue→expire span into calendar days and take unique dates. Heat events must combine EH (pre-Mar 2025) and XH (post) — [NWS heat rename](https://www.weather.gov/news/250310-heat-hazard)

#### 9. 2025–2026 NOAA service changes and outages
- NCEI removed products in FY25 Q3, including Billion-Dollar Weather and Climate Disasters, Hurricane Satellite data, and the ISCCP H-Series CDR. Existing data remains but will not be updated — [NCEI FY2025 Q3 executive summary](https://www.ncei.noaa.gov/sites/default/files/2025-08/FY2025%20Q3%20SOS%20Executive%20Summary.pdf)
- NCEI snow and ice products were decommissioned or moved to NSIDC effective May 5, 2025. The Coastal Water Temperature Guide was retired on May 5, 2025. A duplicate nClimGrid-Daily access point was retired on June 30, 2025 — [E&E News](https://www.eenews.net/articles/threats-to-noaa-funded-snow-and-ice-data-products-alarm-polar-scientists); [NESDIS nClimGrid-daily notice](https://www.nesdis.noaa.gov/news/nclimgrid-daily)
- NCEI is ending web FTP/HTTPS for Integrated Surface Data (Global Hourly). ISD, ISD-lite and ISD CSV move to the NOAA Open Data Dissemination (NODD/cloud) portal. This affects any tool, including Meteostat's upstream, that pulls ISD from NCEI web paths — [NESDIS ISD service location change](https://www.nesdis.noaa.gov/news/service-location-change-integrated-surface-data-global-hourly)
- I found no notice that CDO v2, ADS daily-summaries or GHCN-Daily are being retired. The direction is CDO to ADS ("Common Access") for daily summaries — [NESDIS notice](https://www.nesdis.noaa.gov/node/151)

### Inferences
- Effort ranking for 15 locations × 10 years, no key:
  1. Open-Meteo: about 15 calls, or fewer with comma lists. You get uniform, gap-free data and identical variables everywhere.
  2. NCEI ADS: about 15 calls (one per airport station). Data is real and official, but expect missing days and stations lacking some elements.
  3. Meteostat Python: easy pandas DataFrames, commercial-friendly licence, but it depends on upstream ISD/GHCN.
  4. CDO v2: needs a token and the 1-year cap means 150+ calls. Use it only for station discovery.
- Hybrid design: use GHCN-Daily (ADS) for headline "observed" stats (snow days, gust days, heat days), Open-Meteo to fill gaps or for locations without good stations, NWS `/alerts/active?point=` for the live "current risk" flag, and IEM VTEC for historical warning-day frequency.
- Commercial-use flag: if the end product is commercial (ads or subscription), Open-Meteo's free tier is not permitted. NOAA data (public domain US Government) and Meteostat (CC BY 4.0) are fine.
- Gusts: GHCN WSFG/WSF2 exist mostly at first-order airport stations. ERA5 `wind_gusts_10m_max` is model-parameterized and regionally biased (WeatherReal), so threshold-based "high wind day" counts will differ between the two sources.

### Gaps
- Open-Meteo's exact current Python client package name and version were not verified from a fetched page.
- No published rate limits for NCEI ADS or IEM. Observed practice is to be polite (sequential requests, caching).
- The exact field names for snowfall-probability statistics in the 1991–2020 Normals were not verified.
- The NWS API alert query parameters (`point`, `event`, `zone`) are from the OpenAPI spec and general knowledge. The fetched docs page only showed `area`.
- I did not verify whether any 2025–26 government shutdown or budget-related outages specifically took down ADS, CDO or api.weather.gov for extended periods.
- I did not confirm whether Meteostat's JSON API (RapidAPI) quotas changed in 2025–26.
