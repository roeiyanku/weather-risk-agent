"""Checks on the agent loop (agent.py) with a fake Claude client, so no API key or cost is needed."""
import json
from types import SimpleNamespace as NS

import jsonschema

from app import agent


def tool_use(id, name, input):
    return NS(type="tool_use", id=id, name=name, input=input)


def text(data):
    return NS(type="text", text=json.dumps(data))


FINAL = {"answer": "Denver had snow on 7.1% of days in 2025.", "hubs_mentioned": ["denver"],
         "key_numbers": [{"label": "Snow days share", "value": 7.1, "unit": "%"}],
         "data_sources": ["NOAA GHCN-Daily"], "confidence": "high", "caveats": []}


class FakeClient:
    """Plays back a scripted list of responses and records every request."""

    def __init__(self, responses):
        self.responses = list(responses)
        self.requests = []
        self.beta = NS(messages=NS(create=self.create))

    def create(self, **kwargs):
        self.requests.append({**kwargs, "messages": list(kwargs["messages"])})  # snapshot of history now
        return self.responses.pop(0)


def test_tool_call_then_final_answer():
    client = FakeClient([
        NS(stop_reason="tool_use", content=[
            tool_use("t1", "daily_weather_stat", {"hub_id": "denver", "stat": "snowfall_any", "year": 2025})]),
        NS(stop_reason="end_turn", content=[text(FINAL)]),
    ])
    a = agent.Agent(client).ask("What % of days in Denver last year had snow?")

    assert a["answer"] == FINAL["answer"]
    assert [c["tool"] for c in a["tool_calls"]] == ["daily_weather_stat"]
    assert a["tool_calls"][0]["result"]["percent_of_days"] == 7.1  # the real tool ran

    # The second request carried the tool result back to Claude.
    sent = client.requests[1]["messages"][-1]["content"][0]
    assert sent["type"] == "tool_result" and sent["tool_use_id"] == "t1" and sent["is_error"] is False


def test_bad_tool_input_is_sent_back_as_error():
    client = FakeClient([
        NS(stop_reason="tool_use", content=[tool_use("t1", "explain_hub", {"hub_id": "boston"})]),
        NS(stop_reason="end_turn", content=[text(FINAL)]),
    ])
    a = agent.Agent(client).ask("Tell me about Boston")
    sent = client.requests[1]["messages"][-1]["content"][0]
    assert sent["is_error"] is True and "boston" in sent["content"]
    assert a["tool_calls"][0]["is_error"] is True


def test_parallel_tool_calls_go_back_in_one_message():
    client = FakeClient([
        NS(stop_reason="tool_use", content=[
            tool_use("a", "explain_hub", {"hub_id": "miami"}),
            tool_use("b", "explain_hub", {"hub_id": "houston"})]),
        NS(stop_reason="end_turn", content=[text(FINAL)]),
    ])
    agent.Agent(client).ask("Miami and Houston?")
    results = client.requests[1]["messages"][-1]["content"]
    assert [r["tool_use_id"] for r in results] == ["a", "b"]


def test_history_is_kept_for_follow_ups():
    client = FakeClient([NS(stop_reason="end_turn", content=[text(FINAL)])] * 2)
    bot = agent.Agent(client)
    bot.ask("First question")
    bot.ask("What about Charlotte?")
    roles = [m["role"] for m in client.requests[1]["messages"]]
    assert roles == ["user", "assistant", "user"]


def test_refusal_and_runaway_loops_end_cleanly():
    refusal = agent.Agent(FakeClient([NS(stop_reason="refusal", content=[])])).ask("x")
    assert refusal["confidence"] == "low" and refusal["caveats"]

    looping = FakeClient([NS(stop_reason="tool_use", content=[tool_use("t", "rank_hubs", {})])] * agent.MAX_STEPS)
    stuck = agent.Agent(looping).ask("x")
    assert "Stopped after" in stuck["answer"] and len(looping.requests) == agent.MAX_STEPS


def test_request_settings():
    client = FakeClient([NS(stop_reason="end_turn", content=[text(FINAL)])])
    agent.Agent(client).ask("x")
    req = client.requests[0]
    assert req["model"] == agent.MODEL
    assert "tool_choice" not in req  # forced tool use is rejected on this model; default auto
    assert all(t["strict"] for t in req["tools"])
    assert req["output_config"]["format"]["schema"] is agent.ANSWER_SCHEMA


def test_answer_schema_is_valid_and_accepts_a_good_answer():
    jsonschema.Draft202012Validator.check_schema(agent.ANSWER_SCHEMA)
    jsonschema.validate(FINAL, agent.ANSWER_SCHEMA)


def test_system_prompt_includes_hubs_and_assumptions():
    assert "Minneapolis (Midwest)" in agent.SYSTEM_PROMPT
    assert "disruption days" in agent.SYSTEM_PROMPT.lower()


def test_failed_turn_is_rolled_back():
    """An API error must not leave the failed question (or a dangling tool call) in the history."""
    class Boom(Exception):
        pass

    def fail(**kwargs):
        raise Boom()

    ok = FakeClient([NS(stop_reason="end_turn", content=[text(FINAL)])])
    a = agent.Agent(ok)
    a.ask("First question")
    history = list(a.messages)
    a.client = NS(beta=NS(messages=NS(create=fail)))
    try:
        a.ask("This one fails")
    except Boom:
        pass
    assert a.messages == history


def test_unknown_stop_reason_and_missing_text_fail_cleanly():
    for response in [NS(stop_reason="model_context_window_exceeded", content=[]),
                     NS(stop_reason="end_turn", content=[])]:
        a = agent.Agent(FakeClient([response]))
        result = a.ask("Long chat")
        assert result["confidence"] == "low" and "couldn't answer" in result["answer"]
        assert "failed" not in result and a.messages == []  # rolled back
