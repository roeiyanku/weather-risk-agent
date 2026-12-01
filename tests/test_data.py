"""Checks on the stored data (weather.db). Run fetch_data.py first."""
import json
import sqlite3

import pytest

HUBS = json.load(open("data/hubs.json"))
DB = sqlite3.connect("data/weather.db")


def test_hub_list_is_well_formed():
    ids = [h["id"] for h in HUBS]
    assert len(ids) == 15 and len(set(ids)) == 15
    for h in HUBS:
        assert h["region"] in {"Midwest", "South", "West"}
        assert 24 < h["lat"] < 50 and -125 < h["lon"] < -66, f"{h['id']} is outside the mainland US"
        assert h["station_id"].startswith("USW")


@pytest.mark.parametrize("hub", HUBS, ids=lambda h: h["id"])
def test_every_hub_has_30_years_of_daily_weather(hub):
    first, last = DB.execute(
        "SELECT MIN(date), MAX(date) FROM daily_weather WHERE hub_id = ?", (hub["id"],)
    ).fetchone()
    assert last.endswith("-12-31") and int(last[:4]) - int(first[:4]) == 29  # 30 complete years


@pytest.mark.parametrize("hub", HUBS, ids=lambda h: h["id"])
def test_scoring_window_is_almost_complete(hub):
    """The 20-year scoring window has a row for at least 99% of days (Denver has a 2-month gap)."""
    last = int(DB.execute("SELECT MAX(substr(date, 1, 4)) FROM daily_weather").fetchone()[0])
    first = last - 19
    days = DB.execute(
        "SELECT COUNT(*) FROM daily_weather WHERE hub_id = ? AND substr(date, 1, 4) BETWEEN ? AND ?",
        (hub["id"], str(first), str(last)),
    ).fetchone()[0]
    assert days >= 0.99 * 7305  # 20 years incl. 5 leap days


@pytest.mark.parametrize("hub", HUBS, ids=lambda h: h["id"])
def test_every_hub_has_a_fema_row(hub):
    row = DB.execute("SELECT COUNTY, NRI_VER FROM fema_risk WHERE hub_id = ?", (hub["id"],)).fetchone()
    assert row is not None and row[0]


def test_temperatures_are_physically_plausible():
    lo, hi = DB.execute("SELECT MIN(tmin_f), MAX(tmax_f) FROM daily_weather").fetchone()
    assert -50 < lo < 30 and 100 < hi < 130


def test_known_fact_denver_2025_snow_days():
    # Checked by hand against NOAA: 26 days with snowfall at Denver International in 2025.
    n = DB.execute(
        "SELECT SUM(COALESCE(snow_in, 0) > 0) FROM daily_weather WHERE hub_id = 'denver' AND date LIKE '2025%'"
    ).fetchone()[0]
    assert n == 26


def test_known_fact_fema_counties():
    counties = dict(DB.execute("SELECT hub_id, COUNTY FROM fema_risk").fetchall())
    assert counties["miami"] == "Miami-Dade"
    assert counties["houston"] == "Harris"
    assert counties["chicago"] == "Cook"
