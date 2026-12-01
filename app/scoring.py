"""Step 2: turn the stored data into a weather disruption score for each hub.

Score = expected disruption days per year.
For each event type:  disruption days = (events per year) x (days lost per event)
A hub's total is the sum over all event types.

Everything here is fixed math: the same data always gives the same scores.
The rules and their reasons are listed in docs/ASSUMPTIONS.md.

Run:  python scoring.py
"""
import json
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent  # project folder
DB_PATH = ROOT / "data" / "weather.db"
HUBS_PATH = ROOT / "data" / "hubs.json"

# Event types. "days" = disruption days per event (our estimate, see ASSUMPTIONS.md).
# NOAA events are counted from daily station data; FEMA events come from the county risk index.
EVENTS = [
    {"key": "heavy_snow",    "label": "Heavy snow (6+ in in a day)",  "source": "NOAA", "days": 1.0},
    {"key": "snow",          "label": "Snow (1-6 in in a day)",       "source": "NOAA", "days": 0.25},
    {"key": "ice_storm",     "label": "Ice storm",                    "source": "FEMA", "days": 1.5},
    {"key": "extreme_cold",  "label": "Extreme cold (low 0F or less)","source": "NOAA", "days": 0.25},
    {"key": "extreme_heat",  "label": "Extreme heat (high 110F+)",    "source": "NOAA", "days": 0.1},
    {"key": "high_wind",     "label": "High wind (40+ mph)",          "source": "NOAA", "days": 0.25},
    {"key": "tornado",       "label": "Tornado",                      "source": "FEMA", "days": 0.5},
    {"key": "hail",          "label": "Hail",                         "source": "FEMA", "days": 0.1},
    {"key": "inland_flood",  "label": "Inland flood",                 "source": "FEMA", "days": 0.25},
    {"key": "coastal_flood", "label": "Coastal flood",                "source": "FEMA", "days": 0.25},
    {"key": "hurricane",     "label": "Hurricane",                    "source": "FEMA", "days": 7.0},
]

# An event counts as the hub's "worst single event" only if it happens at least once in ~10 years.
WORST_EVENT_MIN_PER_YEAR = 0.1

# How to count each NOAA event in the daily_weather table (one SQL condition per day).
NOAA_RULES = {
    "heavy_snow":   "COALESCE(snow_in, 0) >= 6",
    "snow":         "COALESCE(snow_in, 0) >= 1 AND COALESCE(snow_in, 0) < 6",
    "extreme_cold": "tmin_f <= 0",
    "extreme_heat": "tmax_f >= 110",
    "high_wind":    "wind_mph >= 40",
}

# Which FEMA column holds each FEMA event's frequency (events per year).
FEMA_COLUMNS = {
    "ice_storm":     "ISTM_AFREQ",
    "tornado":       "TRND_AFREQ",
    "hail":          "HAIL_AFREQ",
    "inland_flood":  "IFLD_AFREQ",
    "coastal_flood": "CFLD_AFREQ",
    "hurricane":     "HRCN_AFREQ",
}


def load_hubs():
    return {h["id"]: h for h in json.load(open(HUBS_PATH, encoding="utf-8"))}


def events_per_year(db, hub_id):
    """Return {event key: average events per year} for one hub."""
    counts = {}

    # NOAA: count matching days, divide by the number of years of data.
    years = db.execute(
        "SELECT COUNT(DISTINCT substr(date, 1, 4)) FROM daily_weather WHERE hub_id = ?", (hub_id,)
    ).fetchone()[0]
    for key, condition in NOAA_RULES.items():
        days = db.execute(
            f"SELECT SUM({condition}) FROM daily_weather WHERE hub_id = ?", (hub_id,)
        ).fetchone()[0]
        counts[key] = (days or 0) / years

    # FEMA: read the frequency straight from the county row. Blank means no modeled risk -> 0.
    columns = ", ".join(FEMA_COLUMNS.values())
    row = db.execute(f"SELECT {columns} FROM fema_risk WHERE hub_id = ?", (hub_id,)).fetchone()
    for key, value in zip(FEMA_COLUMNS, row):
        counts[key] = value or 0

    return counts


def score_hub(hub_id, db=None):
    """Full score for one hub, with every step of the working shown."""
    db = db or sqlite3.connect(DB_PATH)
    hub = load_hubs()[hub_id]
    counts = events_per_year(db, hub_id)

    breakdown = []
    for event in EVENTS:
        per_year = counts[event["key"]]
        breakdown.append({
            "event": event["key"],
            "label": event["label"],
            "source": event["source"],
            "events_per_year": round(per_year, 3),  # 3 decimals so x days_per_event still adds up
            "days_per_event": event["days"],
            "disruption_days": round(per_year * event["days"], 2),
        })

    total = sum(b["disruption_days"] for b in breakdown)
    main_driver = max(breakdown, key=lambda b: b["disruption_days"])
    likely = [b for b in breakdown if b["events_per_year"] >= WORST_EVENT_MIN_PER_YEAR]
    worst = max(likely, key=lambda b: b["days_per_event"]) if likely else None

    return {
        "hub_id": hub_id,
        "name": hub["name"],
        "region": hub["region"],
        "total_disruption_days": round(total, 1),
        "main_driver": main_driver["event"],
        "worst_single_event": worst["event"] if worst else None,
        "worst_single_event_days": worst["days_per_event"] if worst else 0,
        "breakdown": breakdown,
    }


def score_all():
    """Scores for every hub, highest risk first."""
    db = sqlite3.connect(DB_PATH)
    scores = [score_hub(hub_id, db) for hub_id in load_hubs()]
    return sorted(scores, key=lambda s: s["total_disruption_days"], reverse=True)


if __name__ == "__main__":
    print(f"{'Hub':<13} {'Region':<8} {'Days/yr':>7}  {'Main driver':<14} Worst single event")
    for s in score_all():
        print(f"{s['name']:<13} {s['region']:<8} {s['total_disruption_days']:>7}  "
              f"{s['main_driver']:<14} {s['worst_single_event']} ({s['worst_single_event_days']} days)")
