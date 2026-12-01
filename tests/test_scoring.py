"""Checks on the scoring rules (scoring.py)."""
import pytest

from app import scoring

ALL = scoring.score_all()
BY_ID = {s["hub_id"]: s for s in ALL}


def test_scoring_is_deterministic():
    assert scoring.score_all() == ALL


def test_every_hub_is_scored_once():
    assert len(ALL) == 15 and len(BY_ID) == 15


def test_results_are_sorted_highest_first():
    totals = [s["total_disruption_days"] for s in ALL]
    assert totals == sorted(totals, reverse=True)


@pytest.mark.parametrize("hub_id", list(BY_ID))
def test_total_is_the_sum_of_the_breakdown(hub_id):
    s = BY_ID[hub_id]
    assert s["total_disruption_days"] == pytest.approx(sum(b["disruption_days"] for b in s["breakdown"]), abs=0.1)


@pytest.mark.parametrize("hub_id", list(BY_ID))
def test_each_line_is_events_times_days(hub_id):
    for b in BY_ID[hub_id]["breakdown"]:
        assert b["events_per_year"] >= 0
        assert b["disruption_days"] == pytest.approx(b["events_per_year"] * b["days_per_event"], abs=0.02)


@pytest.mark.parametrize("hub_id", list(BY_ID))
def test_main_driver_is_the_largest_line(hub_id):
    s = BY_ID[hub_id]
    largest = max(s["breakdown"], key=lambda b: b["disruption_days"])
    assert s["main_driver"] == largest["event"]


@pytest.mark.parametrize("hub_id", list(BY_ID))
def test_worst_event_only_counts_events_that_actually_happen(hub_id):
    s = BY_ID[hub_id]
    worst = next(b for b in s["breakdown"] if b["event"] == s["worst_single_event"])
    assert worst["events_per_year"] >= scoring.WORST_EVENT_MIN_PER_YEAR


def test_every_event_has_a_counting_rule():
    keys = {e["key"] for e in scoring.EVENTS}
    assert keys == set(scoring.NOAA_RULES) | set(scoring.FEMA_COLUMNS)


# Sanity checks: the ranking should match well-known US climate facts.

def test_hurricane_is_worst_event_only_on_the_gulf_and_atlantic_coast():
    hurricane_hubs = {s["hub_id"] for s in ALL if s["worst_single_event"] == "hurricane"}
    assert hurricane_hubs == {"miami", "houston"}


def test_no_hurricanes_inland_or_west():
    for hub_id in ["denver", "minneapolis", "seattle", "phoenix"]:
        hurricane = next(b for b in BY_ID[hub_id]["breakdown"] if b["event"] == "hurricane")
        assert hurricane["events_per_year"] < 0.02


def test_snowiest_hubs_are_northern():
    snow = {s["hub_id"]: next(b["events_per_year"] for b in s["breakdown"] if b["event"] == "snow") for s in ALL}
    top3 = sorted(snow, key=snow.get, reverse=True)[:3]
    assert set(top3) <= {"denver", "minneapolis", "chicago", "columbus"}


def test_extreme_heat_is_highest_in_phoenix():
    heat = {s["hub_id"]: next(b["events_per_year"] for b in s["breakdown"] if b["event"] == "extreme_heat") for s in ALL}
    assert max(heat, key=heat.get) == "phoenix"


def test_los_angeles_is_among_the_lowest_risk():
    assert ALL[-1]["hub_id"] in {"los_angeles", "seattle"}


def test_ranking_uses_unrounded_totals():
    """Dallas (6.00) and Columbus (5.96) both display 6.0; the real values decide the order."""
    order = [s["hub_id"] for s in scoring.score_all()]
    assert order.index("dallas") < order.index("columbus")
    totals = [sum(b["disruption_days"] for b in s["breakdown"]) for s in scoring.score_all()]
    assert totals == sorted(totals, reverse=True)
