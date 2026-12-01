"""Step 2: turn the stored data into a weather disruption score for each hub.

Score = estimated disruption days per year (an expected value: events per year x days lost per event).
For each event type:  disruption days = (events per year) x (days lost per event)
A hub's total is the sum over all event types.

Everything here is fixed math: the same data always gives the same scores.
The rules and their reasons are listed in docs/ASSUMPTIONS.md.

Run:  python scoring.py
"""
import copy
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

# NOAA events are counted over a rolling window: the last WINDOW_YEARS complete years in the data
# (2006-2025 today). Every year counts equally. The window moves forward when new data is loaded.
WINDOW_YEARS = 20
RECENT_YEARS = 5  # "recent change" compares the last 5 years with the 5 before

# How to count each NOAA event: the column it needs and a SQL condition for one day.
# Rates are counted over the days that HAVE a reading in that column, so missing days are not
# treated as calm weather (some stations have gaps, e.g. snowfall before 2006).
NOAA_RULES = {
    "heavy_snow":   ("snow_in", "snow_in >= 6"),
    "snow":         ("snow_in", "snow_in >= 1 AND snow_in < 6"),
    "extreme_cold": ("tmin_f", "tmin_f <= 0"),
    "extreme_heat": ("tmax_f", "tmax_f >= 110"),
    "high_wind":    ("wind_mph", "wind_mph >= 40"),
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


def data_window(db, years=WINDOW_YEARS):
    """(first year, last year) of the scoring window: the last `years` complete years in the data."""
    last = int(db.execute("SELECT MAX(date) FROM daily_weather").fetchone()[0][:4])
    return last - years + 1, last


def noaa_rates(db, hub_id, first, last):
    """{NOAA event key: events per year} between two years, counted over days with a reading.

    One query per hub; the date range uses the (hub_id, date) primary-key index."""
    columns = ", ".join(f"SUM(CASE WHEN {condition} THEN 1 ELSE 0 END), COUNT({column})"
                        for column, condition in NOAA_RULES.values())
    row = db.execute(f"SELECT {columns} FROM daily_weather WHERE hub_id = ? AND date BETWEEN ? AND ?",
                     (hub_id, f"{first}-01-01", f"{last}-12-31")).fetchone()
    rates = {}
    for i, key in enumerate(NOAA_RULES):
        hits, days_with_data = row[2 * i], row[2 * i + 1]
        rates[key] = (hits or 0) * 365.25 / days_with_data if days_with_data else 0.0
    return rates


def recent_change(db, hub_id):
    """NOAA events per year in the last 5 years vs the 5 before. Shown beside the score, not in it."""
    _, last = data_window(db)
    recent = noaa_rates(db, hub_id, last - RECENT_YEARS + 1, last)
    earlier = noaa_rates(db, hub_id, last - 2 * RECENT_YEARS + 1, last - RECENT_YEARS)
    labels = {e["key"]: e["label"] for e in EVENTS}
    return {
        "recent_years": f"{last - RECENT_YEARS + 1}-{last}",
        "earlier_years": f"{last - 2 * RECENT_YEARS + 1}-{last - RECENT_YEARS}",
        "events": [{"event": key, "label": labels[key],
                    "recent_per_year": round(recent[key], 2), "earlier_per_year": round(earlier[key], 2),
                    "change_per_year": round(recent[key] - earlier[key], 2)}
                   for key in NOAA_RULES],
        "note": "Recent change over two 5-year periods, not a statistically established trend.",
    }


def events_per_year(db, hub_id, years=WINDOW_YEARS, window=None):
    """Return {event key: average events per year} for one hub."""
    # NOAA: matching days per year over the rolling window.
    counts = noaa_rates(db, hub_id, *(window or data_window(db, years)))

    # FEMA: read the frequency straight from the county row. Blank means no modeled risk -> 0.
    columns = ", ".join(FEMA_COLUMNS.values())
    row = db.execute(f"SELECT {columns} FROM fema_risk WHERE hub_id = ?", (hub_id,)).fetchone()
    for key, value in zip(FEMA_COLUMNS, row):
        counts[key] = value or 0

    return counts


def score_hub(hub_id, db=None, years=WINDOW_YEARS, window=None):
    """Full score for one hub, with every step of the working shown."""
    db = db or sqlite3.connect(DB_PATH)
    hub = load_hubs()[hub_id]
    first, last = window or data_window(db, years)
    counts = events_per_year(db, hub_id, years, (first, last))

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
        "noaa_window": f"{first}-{last}",
        "breakdown": breakdown,
    }


def data_info(db=None):
    """Which data the scores use, and when it was last downloaded (shown in the page's sidebar)."""
    db = db or sqlite3.connect(DB_PATH)
    first_year, last_year = db.execute(
        "SELECT MIN(substr(date, 1, 4)), MAX(substr(date, 1, 4)) FROM daily_weather").fetchone()
    window_first, window_last = data_window(db)
    fema_version = db.execute("SELECT NRI_VER FROM fema_risk LIMIT 1").fetchone()[0]
    has_meta = db.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'meta'").fetchone()
    refreshed = db.execute("SELECT value FROM meta WHERE key = 'refreshed_at'").fetchone() if has_meta else None
    return {
        "noaa_years_stored": f"{first_year}-{last_year}",
        "noaa_scoring_window": f"{window_first}-{window_last}",
        "fema_nri_version": fema_version,
        "data_refreshed_at": refreshed[0] if refreshed else None,
    }


_ranking_cache = {}


def score_all(years=WINDOW_YEARS):
    """Scores for every hub, highest risk first.

    The ranking only changes when the data or the days-lost values change, so it is cached under a key
    made of both (the database file's modification time and every days-lost value). Callers get a copy."""
    key = (years, DB_PATH.stat().st_mtime_ns, tuple(e["days"] for e in EVENTS))
    if key not in _ranking_cache:
        db = sqlite3.connect(DB_PATH)
        window = data_window(db, years)
        scores = [score_hub(hub_id, db, years, window) for hub_id in load_hubs()]
        if len(_ranking_cache) > 16:  # e.g. after many sensitivity variants
            _ranking_cache.clear()
        # Sort on the unrounded total: two hubs that both show 6.0 must still be ordered by their real values.
        _ranking_cache[key] = sorted(scores, key=lambda s: sum(b["disruption_days"] for b in s["breakdown"]),
                                     reverse=True)
    return copy.deepcopy(_ranking_cache[key])


if __name__ == "__main__":
    print(f"{'Hub':<13} {'Region':<8} {'Days/yr':>7}  {'Main driver':<14} Worst single event")
    for s in score_all():
        print(f"{s['name']:<13} {s['region']:<8} {s['total_disruption_days']:>7}  "
              f"{s['main_driver']:<14} {s['worst_single_event']} ({s['worst_single_event_days']} days)")
