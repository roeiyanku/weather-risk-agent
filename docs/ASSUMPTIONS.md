# Assumptions and scope

This list grows as we build. Each item is a choice we made, and why.

## Hubs
- **The hub list is made up.** The company did not give one, so we picked 15 real US cities that cover every region and the main hazard types (see `hubs.json`).
- **Each hub is one point** (the city's center coordinates), not a real warehouse address.
- **Regions follow the US Census Bureau's four regions.** So "Midwest" means Chicago, Minneapolis, Indianapolis, Columbus and Kansas City. None of our hubs is in the Northeast.

## Weather data
- **Source: NOAA daily station data (GHCN-Daily)**, from the free NCEI Access Data Service API. No key needed.
- **Each hub uses its city's main airport weather station** (e.g. Denver International). Airports have the most complete records.
- **Period: 10 full years, 2016–2025.** "Last year" means 2025.
- **Stored locally in SQLite (`weather.db`)**, so we download once and every answer uses the same data.
- **Missing snowfall in warm cities counts as zero snow.** The Los Angeles, Miami and Phoenix stations leave snowfall blank on most days because it almost never snows there. Other gaps are tiny (under 15 days in 10 years per hub).

## Hurricane and flood data
- **Source: FEMA National Risk Index (December 2025 version)**, county level, from FEMA's public ArcGIS service. No key needed.
- **Each hub gets the numbers for the county it sits in** (e.g. Miami → Miami-Dade, Houston → Harris). A county is much bigger than one warehouse site, so this is a regional view.
- **We store three hazards:** hurricane, inland flooding and coastal flooding. For each: events per year, expected yearly loss in dollars, and FEMA's 0–100 score.
- **A blank FEMA value means FEMA models no risk there** (e.g. no hurricane value for Denver), so we count it as zero.
- **Caution, flood scores:** FEMA's 0–100 flood scores are 95–100 for every one of our big-city counties, so they can't tell our hubs apart. Flood losses in dollars mostly reflect county size (Los Angeles County is largest). For scoring we will use **flood events per year** instead.
- **Caution, Phoenix:** FEMA gives Maricopa County the most inland flood events per year (8.5), from desert flash floods. That is real, but it may surprise readers, so we explain it rather than hide it.

## What the score means
- **It measures weather exposure at the location**: how often bad weather happens there.
- **It does not measure how well a specific building is protected** (backup power, flood barriers, etc.). Public data can't tell us that.
- **It is based on past weather.** The past is a guide, not a forecast, and the climate is changing.

## Scoring: expected disruption days per year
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
