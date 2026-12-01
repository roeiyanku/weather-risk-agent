"""Tests for the eval grading functions (no API calls)."""
import sys

sys.path.insert(0, "evals")
from run_evals import (args_match, check_grounding, check_groups,  # noqa: E402
                       check_tools, is_grounded)


def make_answer(text, numbers=()):
    return {"answer": text, "key_numbers": [{"label": l, "value": v, "unit": u} for l, v, u in numbers]}


def test_facts_any_alternative_is_enough():
    a = make_answer("Ice storms drive Dallas's risk.")
    assert check_groups([["ice storm", "ice"]], a) == []


def test_facts_missing_group_is_reported():
    a = make_answer("Dallas ranks mid-table.")
    assert check_groups([["ice"], ["mid-table"]], a) == [["ice"]]


def test_facts_search_key_numbers_too():
    a = make_answer("See the numbers.", [("Total", 5.9, "days/yr")])
    assert check_groups([["5.9"]], a) == []


def test_facts_are_case_insensitive():
    assert check_groups([["Minneapolis"]], make_answer("minneapolis leads")) == []


def test_args_match_subset_and_lists():
    assert args_match({"hub_ids": ["miami"]}, {"hub_ids": ["houston", "miami"], "hazards": ["flood"]})
    assert not args_match({"hub_ids": ["miami", "dallas"]}, {"hub_ids": ["miami"]})
    assert args_match({}, {"region": "South"})
    assert not args_match({"region": "South"}, {"region": "West"})


def test_tools_alternatives_accepted():
    expected = [{"name": "explain_hub", "args": {"hub_id": "charlotte"},
                 "alternatives": [{"name": "compare_hubs", "args": {"hub_ids": ["charlotte"]}}]}]
    calls = [{"tool": "compare_hubs", "input": {"hub_ids": ["charlotte", "miami"]}}]
    assert check_tools(expected, calls) == []
    assert check_tools(expected, []) == ["explain_hub"]


def test_grounded_exact_and_rounded():
    assert is_grounded(7.1, [7.1])
    assert is_grounded(2.1, [2.13])      # rounded to 1 decimal
    assert is_grounded(26, [26])
    assert not is_grounded(9.9, [7.1, 26])


def test_grounding_flags_invented_numbers():
    calls = [{"result": {"percent_of_days": 7.1, "nested": [{"matching_days": 26}], "ok": True}}]
    a = make_answer("x", [("Share", 7.1, "%"), ("Snow days", 26, "days"), ("Made up", 42, "days")])
    assert check_grounding(a, calls, method_numbers=[]) == ["Made up = 42"]


def test_grounding_ignores_booleans():
    calls = [{"result": {"flag": True}}]
    assert check_grounding(make_answer("x", [("One", 1, "")]), calls, method_numbers=[]) == ["One = 1"]


def test_grounding_accepts_method_numbers():
    a = make_answer("x", [("Days lost per hurricane", 7, "days")])
    assert check_grounding(a, [], method_numbers=[7.0]) == []


def test_grounding_whitelist_is_only_method_constants():
    import run_evals
    assert 7.0 in run_evals.METHOD_NUMBERS and 20 in run_evals.METHOD_NUMBERS
    assert 12 not in run_evals.METHOD_NUMBERS and 3 not in run_evals.METHOD_NUMBERS


def test_case_file_is_well_formed():
    """facts and phrases must be lists of alternatives; a bare string would be checked letter by letter."""
    import json
    cases = json.load(open("evals/cases.json", encoding="utf-8"))
    assert len({c["id"] for c in cases}) == len(cases)
    for c in cases:
        assert c["turns"] and c["judge"], c["id"]
        for group in c["facts"] + c["phrases"]:
            assert isinstance(group, list) and group and all(isinstance(a, str) for a in group), c["id"]
        for call in c["expected_tools"]:
            assert set(call) <= {"name", "args", "alternatives"}, c["id"]


def test_prose_grounding_lists_numbers_not_in_tool_output():
    from run_evals import check_prose_grounding
    calls = [{"result": {"total_disruption_days": 6.0, "overall_rank": 8, "noaa_window": "2006-2025"}}]
    answer = {"answer": "1. Dallas ranks 8th, with 6.0 days a year over 2006-2025.\n2. Hail adds 12.5 days."}
    assert check_prose_grounding(answer, calls, method_numbers=[]) == ["12.5"]  # the invented number


def test_prose_grounding_accepts_numbers_from_the_question():
    from run_evals import check_prose_grounding
    answer = {"answer": "I can't give a figure for 1990."}
    assert check_prose_grounding(answer, [], "Snow in Chicago in 1990?", method_numbers=[]) == []
