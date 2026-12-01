"""Step 3: the tools the AI agent is allowed to call.

Each tool is:
  1. a JSON schema that tells the LLM what arguments it may send, and
  2. a plain Python function that does the work (using scoring.py and weather.db).

run_tool() checks the LLM's arguments against the schema before running anything.
The LLM never calculates numbers itself; it only picks a tool and explains the result.
"""
import json
import sqlite3
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import jsonschema

from app import scoring

HUBS = scoring.load_hubs()
HUB_IDS = list(HUBS)
REGIONS = sorted({h["region"] for h in HUBS.values()})

# Years in the data (the last 30 complete years) and the 20-year scoring window inside them.
# Read once at import: after a data refresh, restart the server (Render redeploys on each data commit).
_db = sqlite3.connect(scoring.DB_PATH)
FIRST_YEAR, LAST_YEAR = (int(y) for y in _db.execute(
    "SELECT MIN(substr(date, 1, 4)), MAX(substr(date, 1, 4)) FROM daily_weather").fetchone())
WINDOW_FIRST, _ = scoring.data_window(_db)
_db.close()

# Event types grouped into the hazards people ask about ("winter", "flood", ...).
HAZARDS = {
    "winter":    ["heavy_snow", "snow", "ice_storm", "extreme_cold"],
    "heat":      ["extreme_heat"],
    "storms":    ["high_wind", "tornado", "hail"],
    "flood":     ["inland_flood", "coastal_flood"],
    "hurricane": ["hurricane"],
}

# Warm-climate stations that leave snowfall blank because it essentially never snows there
# (see ASSUMPTIONS.md). For them, "no snowfall readings" means zero snow, not unknown.
NO_SNOW_STATIONS = {"los_angeles", "miami", "phoenix"}

# Daily weather questions: (description, column, SQL rule on that column).
DAILY_STATS = {
    "snowfall_any":   ("any snowfall (more than 0 in)",      "snow_in",   "> 0"),
    "snowfall_1in":   ("snowfall of 1 in or more",           "snow_in",   ">= 1"),
    "rain_any":       ("any precipitation (more than 0 in)", "precip_in", "> 0"),
    "heavy_rain_1in": ("precipitation of 1 in or more",      "precip_in", ">= 1"),
    "freezing":       ("low of 32F or colder",               "tmin_f",    "<= 32"),
    "hot_90":         ("high of 90F or hotter",              "tmax_f",    ">= 90"),
    "hot_100":        ("high of 100F or hotter",             "tmax_f",    ">= 100"),
    "windy_40":       ("wind of 40 mph or more",             "wind_mph",  ">= 40"),
}


# ---------- The tool functions ----------

def hazard_days(score, hazard):
    """Disruption days per year from one hazard group (or the total if hazard is None)."""
    if hazard is None:
        return score["total_disruption_days"]
    return round(sum(b["disruption_days"] for b in score["breakdown"] if b["event"] in HAZARDS[hazard]), 2)


def main_driver(score, hazard):
    """The event contributing most days, looking only at the hazard's events (or all events).
    None when the hub has no exposure to that hazard at all."""
    events = [b for b in score["breakdown"] if hazard is None or b["event"] in HAZARDS[hazard]]
    top = max(events, key=lambda b: b["disruption_days"])
    return top["event"] if top["disruption_days"] > 0 else None


def rank_hubs(region=None, hazard=None):
    """Rank hubs by disruption days, optionally only one region and/or one hazard."""
    scores = scoring.score_all()
    if region:
        scores = [s for s in scores if s["region"] == region]
    # Sort on unrounded sums, so hubs that display the same rounded value keep their true order.
    ranked = sorted(scores, key=lambda s: sum(b["disruption_days"] for b in s["breakdown"]
                                              if hazard is None or b["event"] in HAZARDS[hazard]),
                    reverse=True)
    return {
        "ranked_by": f"{hazard} disruption days per year" if hazard else "total disruption days per year",
        "region": region or "all",
        "hubs": [
            {"rank": i + 1, "hub_id": s["hub_id"], "name": s["name"], "region": s["region"],
             "disruption_days_per_year": hazard_days(s, hazard), "main_driver": main_driver(s, hazard)}
            for i, s in enumerate(ranked)
        ],
    }


def compare_hubs(hub_ids, hazards=None):
    """Side-by-side numbers for a few hubs, optionally limited to some hazards."""
    if len(set(hub_ids)) != len(hub_ids) or not 2 <= len(hub_ids) <= 5:
        return {"error": "Give 2 to 5 different hub ids. To look at a single hub, use explain_hub."}
    hazards = hazards or list(HAZARDS)
    result = []
    for hub_id in hub_ids:
        s = scoring.score_hub(hub_id)
        events = [e for h in hazards for e in HAZARDS[h]]
        result.append({
            "hub_id": hub_id,
            "name": s["name"],
            "disruption_days_by_hazard": {h: hazard_days(s, h) for h in hazards},
            "total_for_these_hazards": round(sum(hazard_days(s, h) for h in hazards), 2),
            "events": [b for b in s["breakdown"] if b["event"] in events],
            "worst_single_event": s["worst_single_event"],
            "worst_single_event_days": s["worst_single_event_days"],
            "fema_county": fema_county(hub_id),
        })
    return {"hazards": hazards, "hubs": result}


def explain_hub(hub_id):
    """Everything behind one hub's score, plus where it ranks among all hubs."""
    s = scoring.score_hub(hub_id)
    all_scores = scoring.score_all()
    rank = [x["hub_id"] for x in all_scores].index(hub_id) + 1
    top_events = sorted(s["breakdown"], key=lambda b: b["disruption_days"], reverse=True)[:3]
    return {
        **s,
        "overall_rank": rank,
        "out_of": len(all_scores),
        "average_total_all_hubs": round(sum(x["total_disruption_days"] for x in all_scores) / len(all_scores), 1),
        "disruption_days_by_hazard": {h: hazard_days(s, h) for h in HAZARDS},
        "top_3_events": [b["event"] for b in top_events],
        "fema_county": fema_county(hub_id),
        "recent_change": scoring.recent_change(sqlite3.connect(scoring.DB_PATH), hub_id),
    }


def daily_weather_stat(hub_id, stat, year):
    """How many days (and what %) in one year met a simple weather rule, from NOAA daily data."""
    description, column, rule = DAILY_STATS[stat]
    # Only days with a reading count; blank days are reported as missing, not as calm weather.
    db = sqlite3.connect(scoring.DB_PATH)
    matching, days_counted, total = db.execute(
        f"SELECT SUM({column} {rule}), COUNT({column}), COUNT(*) "
        f"FROM daily_weather WHERE hub_id = ? AND substr(date, 1, 4) = ?",
        (hub_id, str(year)),
    ).fetchone()
    if not total:
        return {"error": f"No data for {year}. Available years: {FIRST_YEAR}-{LAST_YEAR}."}
    if not days_counted and column == "snow_in" and hub_id in NO_SNOW_STATIONS:
        return {"hub_id": hub_id, "name": HUBS[hub_id]["name"], "station_id": HUBS[hub_id]["station_id"],
                "year": year, "rule": description, "matching_days": 0, "days_with_data": 0,
                "missing_days": total, "percent_of_days": 0.0,
                "note": "This warm-climate station does not record snowfall because it essentially "
                        "never snows there, so the count is taken as zero."}
    if not days_counted:
        return {"error": f"The {HUBS[hub_id]['name']} station has no {column} readings in {year}."}
    return {
        "hub_id": hub_id,
        "name": HUBS[hub_id]["name"],
        "station_id": HUBS[hub_id]["station_id"],
        "year": year,
        "rule": description,
        "matching_days": matching or 0,
        "days_with_data": days_counted,
        "missing_days": total - days_counted,
        "percent_of_days": round(100 * (matching or 0) / days_counted, 1),
    }


# Live alerts from the US National Weather Service (free, no key). Not part of the risk score.
NWS_ALERTS_URL = "https://api.weather.gov/alerts/active?point={lat},{lon}"
NWS_HEADERS = {"User-Agent": "weather-risk-agent (demo)", "Accept": "application/geo+json"}

# Which of our hazard groups an NWS alert type belongs to, matched on words in the event name.
ALERT_HAZARDS = [
    ("hurricane", ["hurricane", "tropical", "storm surge"]),
    ("winter", ["winter", "snow", "blizzard", "ice", "freez", "frost", "cold", "chill", "sleet"]),
    ("heat", ["heat"]),
    ("flood", ["flood"]),
    ("storms", ["tornado", "thunderstorm", "wind", "hail", "gale", "squall", "dust"]),
]


def _get_json(url):
    """GET a JSON document from the NWS API (separated so tests can replace it)."""
    request = urllib.request.Request(url, headers=NWS_HEADERS)
    with urllib.request.urlopen(request, timeout=15) as response:
        return json.load(response)


def alert_hazard(event):
    name = event.lower()
    return next((group for group, words in ALERT_HAZARDS if any(w in name for w in words)), "other")


def get_active_alerts(hub_id=None):
    """Weather alerts in effect right now at one hub (or every hub), from the National Weather Service."""
    hub_ids = [hub_id] if hub_id else HUB_IDS
    checked_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    with ThreadPoolExecutor(max_workers=len(hub_ids)) as pool:  # one request per hub, in parallel
        result = list(pool.map(_hub_alerts, hub_ids))
    if all("error" in r for r in result):
        return {"error": "The National Weather Service alerts service could not be reached. Try again shortly."}
    return {"source": "US National Weather Service, active alerts (api.weather.gov)", "checked_at": checked_at,
            "hubs": result,
            "note": "Live conditions only. These alerts are not part of the long-term disruption score."}


def _hub_alerts(hid):
    """Active NWS alerts for one hub's location."""
    hub = HUBS[hid]
    try:
        data = _get_json(NWS_ALERTS_URL.format(lat=hub["lat"], lon=hub["lon"]))
    except Exception as e:  # network, timeout or API error: report it, don't crash the agent
        return {"hub_id": hid, "name": hub["name"], "error": f"NWS request failed: {e.__class__.__name__}"}
    alerts = [{
        "event": p.get("event"),
        "hazard_group": alert_hazard(p.get("event") or ""),
        "severity": p.get("severity"),
        "urgency": p.get("urgency"),
        "certainty": p.get("certainty"),
        "headline": p.get("headline"),
        "effective": p.get("effective"),
        "ends": p.get("ends") or p.get("expires"),
        "issued_by": p.get("senderName"),
    } for p in (f["properties"] for f in data.get("features", []))]
    return {"hub_id": hid, "name": hub["name"], "active_alerts": alerts}


def fema_county(hub_id):
    db = sqlite3.connect(scoring.DB_PATH)
    county, state, version = db.execute(
        "SELECT COUNTY, STATEABBRV, NRI_VER FROM fema_risk WHERE hub_id = ?", (hub_id,)
    ).fetchone()
    return f"{county} County, {state} (FEMA National Risk Index, {version})"


# ---------- The JSON schemas the LLM sees ----------

HUB_ID = {"type": "string", "enum": HUB_IDS, "description": "Hub id, e.g. 'denver'."}
HAZARD = {"type": "string", "enum": list(HAZARDS),
          "description": "winter = snow, ice storm, extreme cold; storms = high wind, tornado, hail; "
                         "flood = inland + coastal flood."}

# Shared caveats every tool description repeats, so Claude always has them in view.
SCORE_NOTE = ("Scores are estimated disruption days per year: events per year x estimated days lost per event, "
              "summed over 11 event types. Snow, cold, heat and wind are counted from NOAA airport-station data "
              f"(the last 20 complete years, {WINDOW_FIRST}-{LAST_YEAR}, each year weighted equally); ice storm, tornado, hail, flood and hurricane frequencies come from FEMA's National "
              "Risk Index for the hub's county. The days-lost values are estimates, not company records.")

# Schemas are written to work with strict tool use (strict: true), which does not allow
# number limits (minimum/maximum) or array length limits. Those checks happen in code instead.
TOOLS = [
    {
        "name": "rank_hubs",
        "description": "Rank the company's 15 hubs from most to least exposed to weather disruption. "
                       "Use this for 'which hubs are most at risk' or 'which hubs should we prioritize' questions, "
                       "and to list the hubs in a region. Leave out region for all hubs; leave out hazard to rank "
                       "by total disruption across all hazards, or set it to rank by one hazard only "
                       "(e.g. winter). Each hub comes with its disruption days per year and the event type "
                       "that contributes most. Do not use it for one hub's details (use explain_hub) or for "
                       "daily weather counts (use daily_weather_stat). " + SCORE_NOTE,
        "input_schema": {
            "type": "object",
            "properties": {
                "region": {"type": "string", "enum": REGIONS,
                           "description": "US Census region. Midwest = Chicago, Minneapolis, Indianapolis, "
                                          "Columbus, Kansas City."},
                "hazard": HAZARD,
            },
            "additionalProperties": False,
        },
        "function": rank_hubs,
    },
    {
        "name": "compare_hubs",
        "description": "Compare 2 to 5 hubs side by side. Use this when the user names several hubs and asks "
                       "which is worse, or how they differ, for some or all hazards (e.g. 'compare Miami and "
                       "Houston on hurricanes and floods'). For each hub it returns disruption days per hazard, "
                       "the underlying events per year and days lost per event, the hub's worst single event "
                       "(the most days lost by one event that happens at least once in about 10 years), and "
                       "the FEMA county used. Rare disasters like hurricanes can rank low on the yearly average "
                       "yet be the worst single event, so mention both. " + SCORE_NOTE,
        "input_schema": {
            "type": "object",
            "properties": {
                "hub_ids": {"type": "array", "items": HUB_ID,
                            "description": "2 to 5 different hub ids."},
                "hazards": {"type": "array", "items": HAZARD,
                            "description": "Hazards to compare. Leave out to compare all hazards."},
            },
            "required": ["hub_ids"],
            "additionalProperties": False,
        },
        "function": compare_hubs,
    },
    {
        "name": "explain_hub",
        "description": "Explain one hub's weather disruption score in full. Use this for 'why is X high/low risk' "
                       "or 'tell me about hub X' questions. It returns every event type with its events per year, "
                       "days lost per event and resulting disruption days, the totals per hazard, the main "
                       "driver, the worst single event, the hub's overall rank out of 15 and the average across "
                       "all hubs. It also returns recent_change: each NOAA event's rate in the last 5 years vs "
                       "the 5 before. Use it to say whether a hazard has recently grown or eased, call it a "
                       "recent change rather than a trend, and note that 5 years is short. "
                       "If the user's question assumes something the numbers do not show (for example "
                       "that a hub is high risk when it ranks mid-table), say so plainly. " + SCORE_NOTE,
        "input_schema": {
            "type": "object",
            "properties": {"hub_id": HUB_ID},
            "required": ["hub_id"],
            "additionalProperties": False,
        },
        "function": explain_hub,
    },
    {
        "name": "daily_weather_stat",
        "description": "Count how many days in one calendar year met a simple weather rule at a hub's airport "
                       "weather station, and what percentage of days that is. Use this for factual weather "
                       "questions such as 'what percentage of days in Denver last year had snowfall' or 'how "
                       "many 100F days did Phoenix have in 2024'. Data is NOAA daily station data for "
                       f"{FIRST_YEAR}-{LAST_YEAR} only; 'last year' means {LAST_YEAR}. Some stations have "
                       "gaps (for example snowfall before 2006), so check days_with_data and missing_days. "
                       "Call it once per year when the user asks about "
                       "several years. It returns matching days, days with data, missing days and the "
                       "percentage. It does not give risk scores (use explain_hub or rank_hubs for those).",
        "input_schema": {
            "type": "object",
            "properties": {
                "hub_id": HUB_ID,
                "stat": {"type": "string", "enum": list(DAILY_STATS),
                         "description": "; ".join(f"{k} = {v[0]}" for k, v in DAILY_STATS.items())},
                "year": {"type": "integer", "enum": list(range(FIRST_YEAR, LAST_YEAR + 1)),
                         "description": f"Calendar year, {FIRST_YEAR}-{LAST_YEAR}."},
            },
            "required": ["hub_id", "stat", "year"],
            "additionalProperties": False,
        },
        "function": daily_weather_stat,
    },
    {
        "name": "get_active_alerts",
        "description": "Get the weather alerts in effect right now (warnings, watches and advisories) at one hub, "
                       "or at every hub if hub_id is left out, live from the US National Weather Service. Use "
                       "this for questions about current or upcoming conditions, such as 'is there a storm "
                       "warning at Chicago now?' or 'which hubs have active weather alerts?'. Do not use it for "
                       "long-term risk or investment questions: it shows today's conditions only and is not "
                       "part of the disruption score (use rank_hubs, compare_hubs or explain_hub for that). "
                       "Each alert has its event type, our hazard group, NWS severity, urgency and certainty, "
                       "a headline and its end time. An empty list means no alerts are in effect; an error "
                       "means the NWS service could not be reached, which you should say plainly.",
        "input_schema": {
            "type": "object",
            "properties": {"hub_id": {**HUB_ID, "description": "Hub id, e.g. 'denver'. Leave out to check every hub."}},
            "additionalProperties": False,
        },
        "function": get_active_alerts,
    },
]

TOOLS_BY_NAME = {t["name"]: t for t in TOOLS}


def tool_definitions():
    """The tool list in the format the Claude API expects (without our Python functions).
    strict: true makes the API guarantee Claude's arguments match the schema."""
    return [{"name": t["name"], "description": t["description"], "input_schema": t["input_schema"],
             "strict": True} for t in TOOLS]


def run_tool(name, arguments):
    """Validate the LLM's arguments against the schema, then run the tool. Always returns a dict."""
    tool = TOOLS_BY_NAME.get(name)
    if tool is None:
        return {"error": f"Unknown tool '{name}'."}
    try:
        jsonschema.validate(arguments, tool["input_schema"])
    except jsonschema.ValidationError as e:
        return {"error": f"Invalid arguments: {e.message}"}
    return tool["function"](**arguments)


if __name__ == "__main__":
    # Quick demo: one call per assignment question.
    demo = [
        ("rank_hubs", {"region": "Midwest", "hazard": "winter"}),
        ("compare_hubs", {"hub_ids": ["miami", "houston"], "hazards": ["hurricane", "flood"]}),
        ("daily_weather_stat", {"hub_id": "denver", "stat": "snowfall_any", "year": 2025}),
        ("explain_hub", {"hub_id": "dallas"}),
    ]
    for name, args in demo:
        print(f"\n=== {name}({args}) ===")
        print(json.dumps(run_tool(name, args), indent=1)[:1500])
