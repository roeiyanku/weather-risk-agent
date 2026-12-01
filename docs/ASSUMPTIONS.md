# Assumptions and scope

This list grows as we build. Each item is a choice we made, and why.

## Hubs
- **The hub list is made up.** The company did not give one, so we picked 15 real US cities that cover every region and the main hazard types (see `hubs.json`).
- **Each hub is one point** (the city's center coordinates), not a real warehouse address.
- **Regions follow the US Census Bureau's four regions.** So "Midwest" means Chicago, Minneapolis, Indianapolis, Columbus and Kansas City. None of our hubs is in the Northeast.

## Weather data
- **Source: NOAA daily station data (GHCN-Daily)**, from the free NCEI Access Data Service API. No key needed.
- **Each hub uses its city's main airport weather station** (e.g. Denver International). Airports have the most complete records.
- **Stored: the last 30 complete years (1996–2025 today).** The download range is worked out from today's date, so each January a new year is added. "Last year" means the latest complete year (2025 today).
- **Scored: a rolling window of the last 20 complete years (2006–2025 today), each year weighted equally.** Why 20: ten years is too short for rare events. A hub that truly gets heavy snow once every 5 years has a 13.5% chance of showing none in 10 years, but only 1.8% in 20 years. Twenty years still reflects the recent climate. We do not weight recent years more, because the weights would be arbitrary and would amplify noise. This choice was challenged and agreed in a review with a second AI model (ChatGPT).
- **Checked: the ranking barely depends on the window.** With 10, 20 or 30 years the top 3 stay Minneapolis, Denver and Chicago, and the Spearman rank correlation with the 20-year ranking is 0.97–0.98 (`evals/sensitivity.py`). Phoenix moves most (#4 with 10 years, #10 with 30), because its 110°F days are rising.
- **Recent change is shown beside the score, not inside it:** each NOAA event's rate in the last 5 years vs the 5 before (e.g. Phoenix 110°F days: 41 a year in 2021–2025 vs 32 in 2016–2020). Five years is short, so we call this a recent change, not a trend.
- **Stored locally in SQLite (`data/weather.db`)**, so every answer uses the same data until the next refresh.
- **Missing readings are not counted as calm weather.** Each rate is (matching days ÷ days with a reading) × 365.25. This matters for snowfall before 2006, which is mostly blank at some stations (Denver 1%, Seattle 8%, Atlanta 25% of days). The Los Angeles, Miami and Phoenix stations leave snowfall blank on most days because it almost never snows there; their recorded days show no snow, so their snow score is zero.

## Hurricane and flood data
- **Source: FEMA National Risk Index (December 2025 version)**, county level, from FEMA's public ArcGIS service. No key needed.
- **Each hub gets the numbers for the county it sits in** (e.g. Miami → Miami-Dade, Houston → Harris). A county is much bigger than one warehouse site, so this is a regional view.
- **We store three hazards:** hurricane, inland flooding and coastal flooding. For each: events per year, expected yearly loss in dollars, and FEMA's 0–100 score.
- **A blank FEMA value means FEMA models no risk there** (e.g. no hurricane value for Denver), so we count it as zero.
- **Caution, flood scores:** FEMA's 0–100 flood scores are 95–100 for every one of our big-city counties, so they can't tell our hubs apart. Flood losses in dollars mostly reflect county size (Los Angeles County is largest). For scoring we will use **flood events per year** instead.
- **Caution, Phoenix:** FEMA gives Maricopa County the most inland flood events per year (8.5), from desert flash floods. That is real, but it may surprise readers, so we explain it rather than hide it.

## Live weather alerts
- **Source: US National Weather Service active alerts (api.weather.gov)**, free, no key, looked up for each hub's point at question time.
- **They describe current conditions only and are never part of the score.** An active warning doesn't raise a hub's long-term ranking, and a quiet day doesn't lower it.
- **We map each NWS event to one of our hazard groups** by words in its name (e.g. "Winter Storm Warning" → winter); anything else is "other".
- **US only, and they depend on the NWS service being up.** If it can't be reached, the agent says so.

## What the score means
- **It measures weather exposure at the location**: how often bad weather happens there.
- **It does not measure how well a specific building is protected** (backup power, flood barriers, etc.). Public data can't tell us that.
- **It is an estimated historical exposure measure, not a calibrated prediction of future disruption days.** The past is a guide, and the climate is changing (see the recent-change indicator).
- **Checked: the top 3 survives our days-lost guesses.** Halving or doubling any one of the 11 "days lost per event" values keeps Minneapolis, Denver and Chicago on top in 21 of 22 cases (`evals/sensitivity.py`). The one exception: if a 110°F day cost 0.2 days instead of 0.1, Phoenix would replace Chicago at #3.
- **Known blind spot: the cold threshold is the same everywhere (0°F).** Southern hubs are not winterized, so milder cold disrupts them more. In Winter Storm Uri (Feb 2021) Dallas had lows of 9, 4, −2 and 18°F and the Texas grid failed, but only the −2°F day counts as extreme cold here; Dallas had 18 days at 15°F or below in 2006–2025 that the score ignores. The model therefore likely under-rates winter risk for Dallas, Houston, Memphis and Atlanta. A fix would use thresholds relative to each hub's normal climate; that is future work.
- **Events can overlap.** One multi-day storm can count as heavy snow, extreme cold and high wind on the same days, so totals can double-count some disruption. FEMA and NOAA also use different periods and event definitions.

## Scoring: estimated disruption days per year
Score for each event type = (events per year) × (disruption days per event). A hub's total is the sum over the 11 event types below.
We also show the **worst single event** a hub faces: the event type with the most days per event among those that happen at least once in ~10 years (≥ 0.1 per year). This keeps rare disasters like hurricanes visible, since a yearly average hides them.

| Event | Rule | Source | Days per event |
|---|---|---|---|
| Heavy snow | ≥ 6 in in a day | NOAA | 1.0 |
| Snow | 1–6 in in a day | NOAA | 0.25 |
| Ice storm | FEMA ice-storm events | FEMA | 1.5 |
| Extreme cold | low ≤ 0°F | NOAA | 0.25 |
| Extreme heat | high ≥ 110°F | NOAA | 0.1 |
| High wind | 2-min wind ≥ 40 mph | NOAA | 0.25 |
| Tornado | county tornado events | FEMA | 0.5 |
| Hail | county hail events | FEMA | 0.1 |
| Inland flood | county flood events | FEMA | 0.25 |
| Coastal flood | county coastal flood events | FEMA | 0.25 |
| Hurricane | hurricanes per year | FEMA | 7.0 |

- **The "days per event" values are our estimates, not published figures.** They come from public reporting: heavy snow and ice close terminals, light snow only slows trucks, ice is worse than snow, hurricanes close ports for about a week with 2–3 weeks of recovery, and heat slows work rather than closing hubs. One check: XPO said a single major winter storm (Jan 2026) cost about 3 points of a month's tonnage, roughly one working day. The right values would come from the company's own closure records.
- **Heat counts only at ≥ 110°F**, because hubs in hot cities (Phoenix) are built for 100°F days.
- **Floods count 0.25 days per event**, because FEMA counts every small county flood, and most never reach a warehouse.
- **FEMA ice-storm frequencies look high for some Gulf counties** (e.g. Houston at 0.9 a year). This is a county model value, flagged as uncertain.

## Hazards in scope
Winter (snow, ice, extreme cold), extreme heat, flooding, hurricanes, high wind, tornadoes and hail.
Out of scope for the first version: wildfire, earthquakes, fog.
