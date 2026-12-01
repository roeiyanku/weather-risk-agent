"""Checks on the agent tools (tools.py): correct answers, input validation, schema rules."""
import json

import pytest

from app import tools


# ---------- The four assignment questions ----------

def test_midwest_winter_ranking():
    r = tools.run_tool("rank_hubs", {"region": "Midwest", "hazard": "winter"})
    names = [h["hub_id"] for h in r["hubs"]]
    assert set(names) == {"chicago", "minneapolis", "indianapolis", "columbus", "kansas_city"}
    assert names[0] == "minneapolis"
    days = [h["disruption_days_per_year"] for h in r["hubs"]]
    assert days == sorted(days, reverse=True)


def test_winter_ranking_main_driver_is_a_winter_event():
    r = tools.run_tool("rank_hubs", {"region": "Midwest", "hazard": "winter"})
    for h in r["hubs"]:
        assert h["main_driver"] in tools.HAZARDS["winter"]


def test_miami_vs_houston():
    r = tools.run_tool("compare_hubs", {"hub_ids": ["miami", "houston"], "hazards": ["hurricane", "flood"]})
    miami, houston = r["hubs"]
    assert miami["disruption_days_by_hazard"]["hurricane"] > houston["disruption_days_by_hazard"]["hurricane"]
    assert houston["disruption_days_by_hazard"]["flood"] > miami["disruption_days_by_hazard"]["flood"]
    assert miami["worst_single_event"] == houston["worst_single_event"] == "hurricane"
    assert {e["event"] for e in miami["events"]} == {"hurricane", "inland_flood", "coastal_flood"}


def test_denver_snow_percentage_2025():
    r = tools.run_tool("daily_weather_stat", {"hub_id": "denver", "stat": "snowfall_any", "year": 2025})
    assert r["matching_days"] == 26
    assert r["days_with_data"] == 364 and r["missing_days"] == 1  # one blank day is reported, not counted
    assert r["percent_of_days"] == 7.1


def test_explain_dallas():
    r = tools.run_tool("explain_hub", {"hub_id": "dallas"})
    assert 1 <= r["overall_rank"] <= 15 and r["out_of"] == 15
    assert len(r["breakdown"]) == 11
    assert sum(r["disruption_days_by_hazard"].values()) == pytest.approx(r["total_disruption_days"], abs=0.1)
    assert r["main_driver"] in r["top_3_events"]


# ---------- Other behaviour ----------

def test_rank_all_hubs_without_filters():
    assert len(tools.run_tool("rank_hubs", {})["hubs"]) == 15


def test_daily_stat_percent_matches_counts():
    r = tools.run_tool("daily_weather_stat", {"hub_id": "phoenix", "stat": "hot_100", "year": 2024})
    assert r["percent_of_days"] == pytest.approx(100 * r["matching_days"] / r["days_with_data"], abs=0.1)


def test_warm_station_reports_snow_gaps_instead_of_counting_them():
    r = tools.run_tool("daily_weather_stat", {"hub_id": "miami", "stat": "snowfall_any", "year": 2025})
    assert r["matching_days"] == 0 and r["missing_days"] > 0
    assert r["days_with_data"] + r["missing_days"] == 365


def test_warm_station_with_no_snow_readings_answers_zero():
    r = tools.run_tool("daily_weather_stat", {"hub_id": "los_angeles", "stat": "snowfall_any", "year": 2025})
    assert "error" not in r and r["matching_days"] == 0 and "never snows" in r["note"]


def test_old_years_are_available_with_gaps_reported():
    r = tools.run_tool("daily_weather_stat", {"hub_id": "denver", "stat": "snowfall_any", "year": 1997})
    assert r["missing_days"] > 300  # Denver's snowfall record before 2006 is mostly blank


def test_explain_hub_shows_recent_change():
    r = tools.run_tool("explain_hub", {"hub_id": "phoenix"})
    heat = next(e for e in r["recent_change"]["events"] if e["event"] == "extreme_heat")
    assert heat["recent_per_year"] > heat["earlier_per_year"]  # Phoenix's 110F days rose recently
    assert "not a statistically established trend" in r["recent_change"]["note"]


# ---------- Bad inputs are rejected with a message, never a crash ----------

@pytest.mark.parametrize("name, args", [
    ("rank_hubs", {"region": "Northeast"}),
    ("rank_hubs", {"hazard": "earthquake"}),
    ("rank_hubs", {"surprise": 1}),
    ("explain_hub", {"hub_id": "boston"}),
    ("explain_hub", {}),
    ("compare_hubs", {"hub_ids": ["miami"]}),
    ("compare_hubs", {"hub_ids": ["miami", "miami"]}),
    ("compare_hubs", {"hub_ids": ["miami", "houston", "dallas", "denver", "chicago", "seattle"]}),
    ("daily_weather_stat", {"hub_id": "denver", "stat": "snowfall_any", "year": 2030}),
    ("daily_weather_stat", {"hub_id": "denver", "stat": "fog", "year": 2025}),
    ("delete_everything", {}),
])
def test_bad_input_returns_error(name, args):
    result = tools.run_tool(name, args)
    assert set(result) == {"error"} and result["error"]


# ---------- Tool definitions follow the Claude API rules ----------

DEFS = tools.tool_definitions()
STRICT_UNSUPPORTED = {"minimum", "maximum", "minItems", "maxItems", "minLength", "maxLength", "multipleOf"}


def walk(schema):
    yield schema
    for value in schema.values():
        if isinstance(value, dict):
            yield from walk(value)


@pytest.mark.parametrize("d", DEFS, ids=lambda d: d["name"])
def test_definition_is_strict_compatible(d):
    assert d["strict"] is True
    assert d["input_schema"]["additionalProperties"] is False
    for part in walk(d["input_schema"]):
        assert not STRICT_UNSUPPORTED & set(part), f"{d['name']} uses {STRICT_UNSUPPORTED & set(part)}"


@pytest.mark.parametrize("d", DEFS, ids=lambda d: d["name"])
def test_definition_has_a_full_description(d):
    assert len(d["description"].split(". ")) >= 4  # docs: at least 3-4 sentences
    for prop in d["input_schema"]["properties"].values():
        assert prop.get("description"), "every parameter needs a description"


def test_definitions_are_plain_json():
    json.dumps(DEFS)  # no Python functions leak into what we send to the API


def test_hub_enum_matches_hub_list():
    assert set(tools.HUB_IDS) == {h["id"] for h in json.load(open("data/hubs.json"))}


def test_no_main_driver_for_zero_exposure():
    hubs = tools.run_tool("rank_hubs", {"region": "West", "hazard": "heat"})["hubs"]
    seattle = next(h for h in hubs if h["hub_id"] == "seattle")
    assert seattle["disruption_days_per_year"] == 0 and seattle["main_driver"] is None


# ---------- Live NWS alerts (the NWS API is faked: no network in tests) ----------

def fake_nws(features_by_lat):
    def get(url):
        lat = float(url.split("point=")[1].split(",")[0])
        if features_by_lat.get(lat) == "fail":
            raise OSError("network down")
        return {"features": [{"properties": p} for p in features_by_lat.get(lat, [])]}
    return get


def test_active_alerts_for_one_hub(monkeypatch):
    seattle = tools.HUBS["seattle"]
    monkeypatch.setattr(tools, "_get_json", fake_nws({seattle["lat"]: [
        {"event": "Wind Advisory", "severity": "Moderate", "urgency": "Expected", "certainty": "Likely",
         "headline": "Wind Advisory until 10PM", "effective": "2026-11-30T17:39:00-08:00",
         "ends": "2026-11-30T22:00:00-08:00", "senderName": "NWS Seattle WA"}]}))
    r = tools.run_tool("get_active_alerts", {"hub_id": "seattle"})
    alert = r["hubs"][0]["active_alerts"][0]
    assert alert["event"] == "Wind Advisory" and alert["hazard_group"] == "storms"
    assert "not part of the long-term disruption score" in r["note"]


def test_active_alerts_all_hubs_with_partial_failure(monkeypatch):
    monkeypatch.setattr(tools, "_get_json", fake_nws({tools.HUBS["miami"]["lat"]: "fail"}))
    r = tools.run_tool("get_active_alerts", {})
    assert len(r["hubs"]) == 15
    miami = next(h for h in r["hubs"] if h["hub_id"] == "miami")
    assert "error" in miami and all(h.get("active_alerts") == [] for h in r["hubs"] if h["hub_id"] != "miami")


def test_active_alerts_service_down(monkeypatch):
    monkeypatch.setattr(tools, "_get_json", fake_nws({h["lat"]: "fail" for h in tools.HUBS.values()}))
    assert "could not be reached" in tools.run_tool("get_active_alerts", {})["error"]


@pytest.mark.parametrize("event, group", [
    ("Winter Storm Warning", "winter"), ("Excessive Heat Warning", "heat"), ("Hurricane Watch", "hurricane"),
    ("Flash Flood Warning", "flood"), ("Tornado Warning", "storms"), ("Dense Fog Advisory", "other"),
])
def test_alert_hazard_groups(event, group):
    assert tools.alert_hazard(event) == group
