# Risk Indices and Composite Scoring Methods for Weather Exposure of US Sites

Research date: 2026-11-30. Note: hazards.fema.gov, naccho.org, help.firststreet.org, hstoday.us and the JRC pocket guide all refused automated fetches (ECONNRESET / 403). Some NRI details below therefore come from search-result excerpts of FEMA pages rather than full-page reads; these are flagged.

## FEMA National Risk Index (NRI): hazards, EAL, SoVI/resilience, scoring, version, limitations

### Takeaway
The NRI is the best free, nationally consistent baseline for US hazard exposure. Risk = Expected Annual Loss (EAL) x Community Risk Factor. The latest data version is 1.20.0 (December 2025), and as of May 2026 FEMA had no plan to update it. Use the hazard-level EAL and annualized-frequency columns for a facility score, not the composite Risk score, which is tuned to community and social loss.

### Cited Findings
- **Risk equation.** Risk Index = Expected Annual Loss (average dollar loss per year from natural hazards) x Community Risk Factor. The factor rises with Social Vulnerability and falls with Community Resilience. — [FEMA NRI: Determining Risk](https://hazards.fema.gov/nri/determining-risk) (via search excerpt); [FEMA NRI Technical Documentation](https://www.fema.gov/sites/default/files/documents/fema_national-risk-index_technical-documentation.pdf)
- **EAL components.** EAL is built per hazard from Exposure x Annualized Frequency x Historic Loss Ratio, and FEMA has a dedicated page for each component. — [FEMA NRI: Expected Annual Loss](https://hazards.fema.gov/nri/expected-annual-loss); [Annualized Frequency](https://hazards.fema.gov/nri/annualized-frequency); [Historic Loss Ratio](https://hazards.fema.gov/nri/historic-loss-ratio). Page titles and existence come from search results; full text was not fetched.
- **Ratings use a cube-root transform and k-means.** A cube-root transformation is applied to Risk and EAL values before k-means clustering (natural breaks), which assigns the qualitative ratings (Very Low to Very High). FEMA says the transform gives ratings more differentiation for heavily skewed dollar values. — [FEMA NRI: Understanding Scores and Ratings](https://hazards.fema.gov/nri/understanding-scores-ratings) (via search excerpt)
- **Original vulnerability and resilience sources.** Social Vulnerability originally came from the CDC/ATSDR Social Vulnerability Index, and Community Resilience from the University of South Carolina's Baseline Resilience Indicators for Communities (BRIC). — [FEMA NRI: Social Vulnerability](https://hazards.fema.gov/nri/social-vulnerability); [Community Resilience](https://hazards.fema.gov/nri/community-resilience) (via search excerpt)
- **2025 change to the vulnerability source.** In 2025 FEMA replaced the CDC index with the Census Bureau's Community Resilience Estimates as the social vulnerability source. GAO notes that FEMA gave both November and December 2025 as the date. Resilience is measured with 49 indicators across six resilience types. — [GAO-26-107894](https://files.gao.gov/reports/GAO-26-107894/index.html)
- **2025 hazard data updates.** FEMA updated hazard data for tsunami, inland flooding, landslide, volcano, winter weather, wildfire and heat, and updated historic loss ratios for all hazards. Earthquake used 2023 USGS data. — [GAO-26-107894](https://files.gao.gov/reports/GAO-26-107894/index.html)
- **Latest version.** The latest data version is December 2025 (1.20.0), with a metadata modification date of 2025-12-16. — [data.gov / FEMA NRI dataset listing](https://catalog.data.gov/dataset/hazus-risk-scores-and-components-3c3fc); [FEMA NRI Data Version and Update Documentation](https://FEMA.Gov/sites/default/files/documents/fema_national-risk-index-data-version-and-update-documentation.pdf)
- **Move into RAPT.** In December 2025 FEMA integrated NRI data into the Resilience Analysis and Planning Tool (RAPT). — [GAO-26-107894](https://files.gao.gov/reports/GAO-26-107894/index.html)
- **No planned update.** As of May 2026 FEMA had no plan to update the NRI, although the Community Disaster Resilience Zones Act requires a review at least every five years. DHS did not concur with GAO's recommendation to run sensitivity analyses because "no future updates are planned." — [GAO-26-107894](https://files.gao.gov/reports/GAO-26-107894/index.html)
- **Limitations GAO reported:**
  - Flood loss estimates assume a slab-on-grade single-family home valued at $250,000, so they may over- or underestimate damage.
  - Users said equal weighting of social vulnerability may misidentify at-risk communities.
  - State officials said national data misrepresent sparsely populated areas.
  - FEMA did not consistently run sensitivity analyses when it changed data or methods, and gives users no use-case guidance.

  — [GAO-26-107894](https://files.gao.gov/reports/GAO-26-107894/index.html)
- **Relative index.** The NRI is a relative risk index covering 18 natural hazards, combining EAL, social vulnerability and community resilience. — [GAO-26-107894](https://files.gao.gov/reports/GAO-26-107894/index.html)
- **Methodology process.** Hazards were chosen from state hazard mitigation plans, with about 80 experts in working groups choosing datasets and methods. — [GAO-26-107894](https://files.gao.gov/reports/GAO-26-107894/index.html)
- **Earlier documentation.** A March 2023 technical documentation version and archived v1.17 and v1.18 documentation PDFs exist. The current technical documentation PDF is more than 10 MB and could not be machine-read. — [v1.18 tech doc archive](https://hazards.fema.gov/nri/Content/StaticDocuments/DataDownload/Archive/v118_0/fema_national-risk-index_technical-documentation.pdf); [v1.19 change summary](https://hazards.fema.gov/nri/change-summary-v119)
- **Hosting change.** NACCHO reported that as of 2025-12-15, NRI data and functions were moved into a single central FEMA planning tool, so old hazards.fema.gov links may change. — [NACCHO](https://www.naccho.org/blog/articles/fema-updates-national-risk-index-other-agency-tools) (title and snippet only; page returned 403)

### Inferences
- **The 18 hazards** (from background knowledge of the NRI, consistent with GAO's hazard names; GAO refers to "inland flooding," so v1.20 may have renamed Riverine Flooding):
  - Avalanche, Coastal Flooding, Cold Wave, Drought, Earthquake, Hail
  - Heat Wave, Hurricane, Ice Storm, Landslide, Lightning, Riverine (Inland) Flooding
  - Strong Wind, Tornado, Tsunami, Volcanic Activity, Wildfire, Winter Weather
- **Relevant hazards for a weather-disruption score:** Cold Wave, Hail, Heat Wave, Hurricane, Ice Storm, Inland/Riverine Flooding, Coastal Flooding, Lightning, Strong Wind, Tornado, Winter Weather, and optionally Wildfire and Drought. Earthquake, Tsunami, Volcanic Activity, Avalanche and Landslide are not weather disruption.
- **Scoring and geography (background knowledge, not fetched this session):** NRI scores are national percentile ranks from 0 to 100 among all counties or all tracts. Data exist at county and census-tract level, and the full CSV and shapefile downloads include per-hazard columns: annualized frequency (`{HAZ}_AFREQ`), EAL value (`{HAZ}_EALT`), EAL score and rating, and exposure. Verify the column names against the v1.20 data dictionary.
- **Prototype approach:**
  1. Map each hub to its census tract or county FIPS code.
  2. Pull the per-hazard **annualized frequency** (events or event-days per year), which is closest to "disruption likelihood" and independent of property value.
  3. Optionally pull the per-hazard EAL.
- **Why not the composite Risk score:**
  - The composite multiplies by social vulnerability and resilience, which measure community impact, not warehouse or trucking downtime.
  - EAL scales with building and population exposure, so dense urban counties score high largely because of asset value.
  - Annualized frequency is the more operations-relevant column.
- **Percentile caveat:** NRI percentiles are relative to all US counties or tracts, so 15 hubs may cluster in a narrow band. Re-normalize within the hub set as well.

### Gaps
- Could not fetch FEMA's v1.20 change summary or the exact current list of hazard names (for example, whether "Riverine Flooding" became "Inland Flooding").
- Could not confirm the population-equivalence or Value of Statistical Life figure used in v1.20.
- Could not confirm whether the hazards.fema.gov/nri map site still operates or has moved fully to RAPT; GAO says data were "integrated" into RAPT.

## NOAA NCEI Billion-Dollar Weather and Climate Disasters: content and status

### Takeaway
NOAA retired the database in May 2025, with no updates past calendar year 2024. Climate Central took over the dataset and website, led by the same lead scientist (Adam Smith) using the same methodology, and published a 2025 report (23 events, $115B). Use it for state-level context, not hub-level scoring.

### Cited Findings
- **Retirement.** In May 2025 NOAA/NCEI announced it would retire the database and stop updating beyond 2024, citing "evolving priorities, statutory mandates, and staffing changes." The 1980–2024 data were archived. — [CBS News](https://www.cbsnews.com/news/noaa-ending-billion-dollar-disasters-database); [Utility Dive](https://www.utilitydive.com/news/noaa-stops-tracking-climate-disasters-billion-dollar-database/748107/); [Columbia Sabin Center](https://climate.law.columbia.edu/content/noaa-will-stop-tracking-cost-climate-related-disasters)
- **Climate Central continuation.** The dataset and website are now hosted and maintained by Climate Central. Adam Smith, NOAA's former lead for the dataset, leads it there with the methodology unchanged. — [Climate Central: Billion-Dollar Disasters](https://www.climatecentral.org/billion-dollar-disasters); [PreventionWeb](https://www.preventionweb.net/news/now-climate-central-us-billion-dollar-weather-and-climate-disasters)
- **2025 results.** There were 23 billion-dollar US disasters, the third-highest count since 1980 after 2023 (28) and 2024 (27), with 276 deaths and $115B in damages. The 1980–2025 total is 426 events exceeding $3.1T (CPI-adjusted). — [Climate Central 2025 report](https://www.climatecentral.org/report/us-billion-dollar-weather-and-climate-disasters-2025)
- **Not easily replicable.** The database relied on non-public data from private industry, such as insurance claims, so it is hard to replicate. — [CBS News](https://www.cbsnews.com/news/noaa-ending-billion-dollar-disasters-database)
- **Event types (background knowledge).** The dataset classifies events into drought, flooding, freeze, severe storm, tropical cyclone, wildfire and winter storm. It provides state-level summaries of event counts and costs by type, and events are attributed to all affected states, not to counties. Verify on the Climate Central site.

### Inferences
- The data are state-level and limited to events over $1B, so the resolution is too coarse to separate hubs within a state. Use the data as a sanity check or narrative context, for example "Texas had N severe-storm billion-dollar events since 1980," not as a primary scoring input.
- A prototype should cite the Climate Central-hosted version and note the 2025 custodial change and the gap in federal stewardship.

### Gaps
- Did not verify whether Climate Central offers a CSV or API download with the same state-by-type tables as the old NCEI site.
- Did not find any 2026 NOAA reversal. The searches found none, but the NCEI site was not checked directly.

## NOAA U.S. Climate Normals (1991–2020) as baselines

### Takeaway
The 1991–2020 Normals give station-level, threshold-count statistics that act as ready-made, explainable "days per year" KPIs, such as days with snowfall at or above 1 inch, days with Tmax at or above 90°F and days with Tmin at or below 32°F. There are more than 500 statistics from about 15,000 stations, available as bulk CSV.

### Cited Findings
- **Release.** The 1991–2020 Normals were released in May 2021 (v1.0.0), with 23 stations reissued in 2023 (v1.0.1). They come as annual/seasonal, monthly, daily and hourly products from about 15,000 US stations. A 2006–2020 15-year companion set also exists. — [NCEI U.S. Climate Normals](https://www.ncei.noaa.gov/products/land-based-station/us-climate-normals)
- **Station coverage:** more than 15,000 stations with precipitation, more than 7,300 with temperature, more than 5,700 with snowfall and snow depth, and about 467 with hourly normals. — [NCEI](https://www.ncei.noaa.gov/products/land-based-station/us-climate-normals)
- **Statistics:** more than 500, including heating and cooling degree days, growing season length, days with precipitation, days below freezing, percentiles and probabilities. — [NCEI](https://www.ncei.noaa.gov/products/land-based-station/us-climate-normals)
- **Gridded normals.** Monthly and daily gridded normals cover the contiguous US as netCDF (Tmax, Tmin, Tavg, precipitation). — [NCEI](https://www.ncei.noaa.gov/products/land-based-station/us-climate-normals)
- **Access.** Data are available through Quick Access, the full Data Access Tool, bulk CSV in Web Accessible Folders by station or variable, and the RCC Custom Climatology Tool. No API is mentioned on the product page. — [NCEI](https://www.ncei.noaa.gov/products/land-based-station/us-climate-normals)
- **Access caveat.** NCEI is moving to the cloud, and "many access portals, interactive maps, and data folders are currently unavailable." Check the NCEI Alerts page. — [NCEI](https://www.ncei.noaa.gov/products/land-based-station/us-climate-normals)

### Inferences
- **Threshold-count fields (background knowledge; verify against the Normals documentation and readme):** the annual/seasonal product includes fields such as:
  - `ANN-TMAX-AVGNDS-GRTH090`: days with Tmax ≥ 90°F
  - `ANN-TMIN-AVGNDS-LSTH032`: days with Tmin ≤ 32°F
  - `ANN-TMAX-AVGNDS-LSTH032`: icing days (Tmax ≤ 32°F)
  - `ANN-SNOW-AVGNDS-GE010TI`: days with snowfall ≥ 1.0 inch
  - `ANN-PRCP-AVGNDS-GE100HI`: days with precipitation ≥ 1.00 inch
  - Snow-depth ≥ 1 inch day counts
- **Prototype use:** pick the nearest station with full completeness flags to each hub, then use the "average number of days" fields directly as disruption-frequency KPIs. These are deterministic and easy to explain: "Hub X averages 14 days/yr with ≥1 in. snowfall."
- **Fallback where no station is nearby:** gridded normals cover only temperature and precipitation means, not threshold day counts. Compute threshold counts from GHCN-Daily or gridded daily data (nClimGrid-Daily, PRISM) instead.

### Gaps
- Could not fetch the Normals variable documentation to confirm exact field names. The fields listed above are from background knowledge.

## ETCCDI climate extreme indices: definitions for KPIs

### Takeaway
The 27 ETCCDI core indices give standardized, citable definitions for threshold and extreme KPIs. They are metric-based (0°C, 25°C, 10 mm, 20 mm), and US operations may prefer Fahrenheit-and-inch analogues. Tools such as xclim (Python) implement them.

### Cited Findings
All definitions are from the [ETCCDI list of 27 core indices](https://etccdi.pacificclimate.org/list_27_indices.shtml).

**Temperature threshold counts:**
- **FD (frost days):** annual count of days with daily Tmin < 0°C.
- **ID (icing days):** annual count of days with Tmax < 0°C.
- **SU (summer days):** annual count of days with Tmax > 25°C.
- **TR (tropical nights):** annual count of days with Tmin > 20°C.

**Temperature extremes:**
- **TXx / TNx / TXn / TNn:** monthly maximum and minimum of daily Tmax and Tmin.
- **TX90p / TN90p / TX10p / TN10p:** percentage of days beyond the calendar-day 90th or 10th percentile (1961–1990 base, 5-day window).
- **WSDI (warm spell duration index):** days in runs of at least 6 consecutive days with Tmax > 90th percentile.
- **CSDI (cold spell duration index):** days in runs of at least 6 consecutive days with Tmin < 10th percentile.

**Precipitation:**
- **Rx1day / Rx5day:** monthly maximum 1-day and consecutive 5-day precipitation.
- **SDII (simple daily intensity index):** mean precipitation on wet days (≥ 1 mm).
- **R10mm / R20mm / Rnnmm:** annual count of days with precipitation ≥ 10 mm, ≥ 20 mm, or a user-chosen threshold.
- **CDD / CWD:** longest dry spell (< 1 mm) and longest wet spell (≥ 1 mm).
- **R95pTOT / R99pTOT:** annual precipitation on days above the 95th or 99th wet-day percentile.
- **PRCPTOT:** annual total wet-day precipitation.

**Other:**
- **GSL (growing season length):** see the ETCCDI definition.

### Inferences
- **Mapping to the US Normals thresholds:**
  - FD ≈ "days Tmin ≤ 32°F"
  - ID ≈ "days Tmax ≤ 32°F" (useful for ice persistence)
  - Rnnmm with nn = 25.4 ≈ "days ≥ 1 inch rain"
  - Rx1day serves as a flash-flood proxy
  - WSDI and CSDI serve as heat-wave and cold-wave persistence measures
- **Thresholds for logistics:** SU (25°C/77°F) is too low to signal disruption. Use a custom count of days at or above 95°F or 100°F instead, for heat stress on labor, reefer load and pavement. Citing ETCCDI's "Rnnmm / user-defined threshold" convention keeps such custom KPIs defensible.
- **Snow and wind gap:** ETCCDI has no snow or wind indices. Supplement with Normals snowfall-day counts and with NOAA Storm Events (wind, hail, tornado) or NRI annualized frequencies.
- **Percentile-based indices** need long daily records and a base period, so they are more complex for a 1-day build. Fixed-threshold counts are simpler and more explainable.

### Gaps
- Did not verify the current xclim or icclim versions. Both are widely used Python implementations of ETCCDI indices (background knowledge).

## Composite-index construction best practice (OECD/JRC)

### Takeaway
Follow the OECD/JRC Handbook pipeline (Nardo, Saisana, Saltelli, Tarantola et al., 2008): framework, indicator selection, imputation, multivariate analysis, normalisation, weighting and aggregation, uncertainty and sensitivity analysis, then link back to the indicators and visualise. Choices of normalisation and aggregation change rankings, so they should be tested.

### Cited Findings
- **Handbook structure.** The 2008 OECD/JRC *Handbook on Constructing Composite Indicators: Methodology and User Guide* has dedicated sections on normalisation (1.5) and on weighting and aggregation (1.6). A JRC edition includes subsections on geometric aggregation (6.2.4) and on the performance of different weighting methods (6.1.10). — [OECD publication page](https://www.oecd.org/en/publications/handbook-on-constructing-composite-indicators-methodology-and-user-guide_9789264043466-en.html); [JRC47008 handbook PDF](https://knowledge4policy.ec.europa.eu/sites/default/files/jrc47008_handbook_final.pdf)
- **Pocket-guide options.** The JRC 10-step pocket guide lists min-max as a common normalisation method. It lists equal weighting, factor analysis and data envelopment as weighting options, and arithmetic and geometric averages as aggregation options. It recommends checking correlations between the composite and its indicators. — [JRC 10-step pocket guide](https://knowledge-for-policy.ec.europa.eu/sites/default/files/10-step-pocket-guide-to-composite-indicators-and-scoreboards.pdf) (via search snippet; PDF returned 403)
- **Uncertainty and sensitivity analysis.** JRC practice tests composite robustness by varying construction choices. — [JRC31473](https://publications.jrc.ec.europa.eu/repository/handle/JRC31473)
- **Example of the risk of skipping it.** GAO criticised FEMA's NRI for not running sensitivity analyses on how data-source changes affect composite scores. Comparing component values before and after a change "did not meet the same purpose." — [GAO-26-107894](https://files.gao.gov/reports/GAO-26-107894/index.html)
- **NRI as a worked example.** FEMA applies a cube-root transform to heavily skewed dollar EAL values before clustering into ratings, and reports percentiles for scores. — [FEMA NRI scores and ratings](https://hazards.fema.gov/nri/understanding-scores-ratings) (via search excerpt)

### Inferences
These are standard Handbook content, stated from background knowledge and consistent with the sources above.

**Normalisation:**
- **Min-max** `(x − min)/(max − min)` is easy to explain but sensitive to outliers. With 15 hubs, one extreme Gulf-coast hub compresses the others.
- **Percentile rank** is robust and explainable ("worse than 80% of hubs") but discards magnitude.
- **z-score** keeps distance but is unbounded and less intuitive.
- **Distance to reference or target**, for example "days per year relative to a tolerable threshold," or ratio to the national median.
- **Recommendation for a 1-day prototype:**
  - Use national-reference percentiles, such as NRI national percentiles or percentiles against all US stations, so scores do not shift when a hub is added.
  - Or use min-max against fixed, documented bounds, such as 0 to the national 99th percentile, rather than against the 15 hubs themselves.

**Skew and outliers:**
- Transform heavy-tailed variables such as dollar losses or tornado counts with log or cube root (as FEMA does), or winsorize.
- A rule of thumb widely attributed to JRC practice: treat a variable when skewness > 2 and kurtosis > 3.5. Not verified in this session.

**Weighting:**
- Equal weights are the transparent default.
- Expert or business weights can be set by disruption cost per hazard, for example "a winter storm closes a hub ~2 days; a heat day reduces throughput 10%."
- Cost-based weights turn the score into an expected-disruption-days or expected-cost metric (EAL-like), which is the most defensible for operations.
- Nominal weights are not the same as effective importance: correlated indicators double-count, so check the correlation matrix and group correlated indicators into a single pillar.

**Aggregation:**
- A weighted arithmetic sum is fully compensatory: low snow offsets high hurricane.
- A geometric mean is partially compensatory and penalizes imbalance, but needs strictly positive inputs.
- For risk, a "max-of-hazards" or top-k view is often more meaningful than an average, because one dominant hazard drives disruption. Report the composite plus the dominant hazard.
- Most deterministic and explainable: Score = Σ_h w_h · norm(freq_h). Report per-hazard contributions in a waterfall or stacked bar.

**Sensitivity analysis:**
- Recompute rankings under alternative normalisations (min-max, percentile, z), weight sets (equal, expert, ±20% perturbation) and aggregations (arithmetic, geometric).
- Report each hub's rank range or median rank shift, for example via Monte Carlo over 1,000 random weight vectors drawn from a Dirichlet distribution.
- This is cheap in Python (numpy) and directly answers GAO's critique of the NRI.

### Gaps
- Could not machine-read the Handbook or pocket-guide text in this session (403 and large PDFs). Specific numeric rules of thumb, such as the skewness and kurtosis thresholds, are unverified.

## Commercial and industry facility-risk approaches (FM, Moody's RMS, Jupiter, First Street)

### Takeaway
Commercial tools provide site-level, often forward-looking (climate-scenario) hazard scores, but they are licensed. FM's flood and hail maps and First Street's consumer Risk Factor scores can be viewed for free, but no free bulk API was confirmed. For a 1-day prototype, use these as reference points or a manual cross-check, not as data feeds.

### Cited Findings
**FM (FM Global):**
- The Worldwide Flood Map shows 100-year (high) and 500-year (moderate) flood zones on a 90 m x 90 m grid, built from historical data plus physically based hydrology and hydraulics. — [FM press via BusinessGreen](https://www.businessgreen.com/news/3008072/global-flood-map-aims-to-help-businesses-tackle-natural-hazard-exposure); [FM NatHaz flood toolkit](https://www.fmglobal.com/research-and-resources/nathaz-toolkit/flood)
- The Worldwide Hail Hazard Map was announced in 2026. It uses more than 500,000 hail observations plus physics modeling and gives hailstone size and kinetic impact energy, not just the number of damaging-hail days. — [FM Newsroom 2026](https://www.fm.com/Newsroom/news/2026/fm-hail-map-now-available-worldwide)
- FM's natural-hazards location search covers flood, earthquake, hail and freeze exposure. The FM Climate Resilience Tracker downscales global climate models to facility level using more than 700 variables. — [FM NatHaz](https://www.fm.com/uk/nathaz); [FM Climate Resilience Tracker](https://www.fm.com/insights/Turning-climate-uncertainty-into-business-advantage-with-the-FM-Climate-Resilience-Tracker)

**Moody's RMS:**
- Global Flood Data and Maps give undefended inundation extent and depth at 30 m resolution for 10- to 1,000-year return periods. — [Moody's](https://www.moodys.com/web/en/us/insights/insurance/moodys-rms-global-flood-data-and-maps-enhancements-that-enable-new-ways-to-manage-a-global-problem.html)
- Climate on Demand combines climate-model-driven simulations in a hazard x exposure x vulnerability framework to estimate financial impacts for corporates and investors. — [Moody's Climate on Demand](https://climate.moodys.com/climate-on-demand)

**Jupiter Intelligence:**
- ClimateScore Global maps physical climate risk to financial impact and downtime by peril, asset and sector, using multiple climate models. The source is a 2022-era overview. — [Jupiter ClimateScore Global 2.7 overview](https://global-uploads.webflow.com/637363e30109aed43f692b05/63b8869f6b8619cf0c25ec3a_Jupiter-ClimateScoreGlobal-2.7-Financial-Services-Overview.pdf)

**First Street:**
- Flood Factor scores about 142M CONUS properties on a 1 (minimal) to 10 (extreme) scale. — [Mapbox blog](https://www.mapbox.com/blog/flood-factor-mapping-the-flood-risk-of-142-million-properties-in-america-with-mapbox)
- First Street's help center says property-level data for commercial users, non-profits, academics and the public sector is available "for purchase." Free access is offered to major media. — [First Street: Licensing](https://help.firststreet.org/hc/en-us/articles/9785701225623-Licensing-First-Street-Data) (via search snippet; page 403)
- The API GitHub repository directs access requests to api@firststreet.org. Earlier free academic access through the "Flood Lab" was reported in 2019–2020 and may not reflect current terms. — [GitHub FirstStreet/api](https://github.com/FirstStreet/api); [Insurance Journal 2020](https://www.insurancejournal.com/news/national/2020/01/14/554800.htm)
- Risk Factor is listed on the US Climate Resilience Toolkit. — [toolkit.climate.gov](https://toolkit.climate.gov/tool/risk-factor)

### Inferences
- **Shared vendor pattern:** hazard (return-period intensity) x exposure (asset value or operations) x vulnerability (damage or downtime function), with outputs as annualized loss or downtime days. A deterministic prototype can emulate this as annual frequency of disruptive events x expected downtime days per event, which yields expected disruption days per year per hub.
- **First Street factors:** Flood, Fire, Heat, Wind and Air Factors exist (background knowledge). Treat 1–10 scores as viewable per address but not bulk-licensable for free.

### Gaps
- No confirmed current First Street API pricing or free tier.
- Did not verify the FM Hail Map's exact release date beyond "2026 newsroom."
- No public methodology detail for Jupiter site scores.

## Expressing uncertainty in the score

### Takeaway
Report uncertainty explicitly with ranges, rank intervals and data-quality flags. Sources of uncertainty include short or incomplete records, station-to-site distance, grid versus station resolution, NRI's relative and modelled nature, and non-stationarity: 1991–2020 normals understate current heat and heavy-rain frequencies.

### Cited Findings
- **NRI data quality.** The NRI has known data-quality limits, including flood losses based on a single assumed building type, misrepresentation of sparsely populated areas, and no consistent sensitivity analysis. — [GAO-26-107894](https://files.gao.gov/reports/GAO-26-107894/index.html)
- **Normals completeness.** Normals were reissued for 23 stations in 2023, and NCEI is migrating to the cloud with some portals unavailable. Data provenance and versioning should be logged. — [NCEI Normals](https://www.ncei.noaa.gov/products/land-based-station/us-climate-normals)
- **More recent baseline.** NCEI publishes a 2006–2020 15-year normals set alongside 1991–2020. Comparing the two gives a simple trend signal. — [NCEI Normals](https://www.ncei.noaa.gov/products/land-based-station/us-climate-normals)
- **Trend.** Billion-dollar event frequency rose: 2023, 2024 and 2025 were the top three years for counts (28, 27, 23). — [Climate Central 2025](https://www.climatecentral.org/report/us-billion-dollar-weather-and-climate-disasters-2025)
- **Robustness testing.** The JRC/OECD approach tests robustness with uncertainty and sensitivity analysis over construction choices. — [JRC31473](https://publications.jrc.ec.europa.eu/repository/handle/JRC31473)

### Inferences
- **Practical uncertainty outputs for a Python prototype:**
  1. **Per-KPI confidence label.** Base it on record length (for example, ≥ 25 complete years = high, 10–24 = medium, < 10 = low), station distance or elevation difference from the hub (for example, > 25 km or > 150 m flagged), and source type (station, grid, or modelled such as NRI).
  2. **Bootstrap intervals.** Bootstrap years for count-based KPIs, which gives a 90% CI on "snow days/yr."
  3. **Rank stability.** Compute this from the weight and normalisation Monte Carlo and report each hub's 5th–95th percentile rank.
  4. **Trend flag.** Compare the 2006–2020 to 1991–2020 normals, or the last 10 years of GHCN-Daily to the 1991–2020 normals, and flag hazards that are increasing.
  5. **Rare-event caution.** Tornado and hurricane rates at a point are rare-event estimates with wide Poisson uncertainty. Use county or regional rates, such as NRI annualized frequency, rather than point counts.
- **Separate hazard from vulnerability.** State that the score measures hazard exposure, not facility vulnerability (building hardening, backup power, carrier redundancy). An explainable score can include an optional vulnerability multiplier that is clearly labeled.

### Gaps
- Found no authoritative standard for confidence-labeling thresholds; the record-length and distance cutoffs above are suggested heuristics, not sourced.
- Did not research NOAA Atlas 14/15 precipitation-frequency status or nClimGrid-Daily availability in 2026 (likely covered by adjacent researchers).
