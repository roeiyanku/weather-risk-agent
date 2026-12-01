"""Checks on the web API (api.py) with a fake agent, so no API key or cost is needed."""
import pytest
from fastapi.testclient import TestClient

from app import api

ANSWER = {"answer": "ok", "hubs_mentioned": [], "key_numbers": [], "data_sources": [],
          "confidence": "high", "caveats": [],
          "tool_calls": [{"tool": "rank_hubs", "input": {}, "result": {"big": "data"}, "is_error": False}]}


class FakeAgent:
    def __init__(self, client=None):
        self.questions = []

    def ask(self, question):
        self.questions.append(question)
        return {**ANSWER, "tool_calls": [dict(c) for c in ANSWER["tool_calls"]]}


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(api, "Agent", FakeAgent)
    monkeypatch.setattr(api, "get_client", lambda: None)
    monkeypatch.delenv("ACCESS_CODE", raising=False)
    api.sessions.clear()
    api._recent_questions.clear()
    return TestClient(api.app)


def test_health_and_page(client):
    assert client.get("/health").json() == {"ok": True}
    page = client.get("/")
    assert page.status_code == 200 and "Weather Risk" in page.text


def test_chat_returns_answer_without_full_tool_results(client):
    r = client.post("/chat", json={"session_id": "s1", "message": "hi"})
    assert r.status_code == 200
    assert r.json()["answer"] == "ok"
    assert r.json()["tool_calls"] == [{"tool": "rank_hubs", "input": {}, "is_error": False}]


def test_same_session_keeps_one_conversation(client):
    client.post("/chat", json={"session_id": "s1", "message": "first"})
    client.post("/chat", json={"session_id": "s1", "message": "follow-up"})
    client.post("/chat", json={"session_id": "s2", "message": "other tab"})
    assert api.sessions["s1"].questions == ["first", "follow-up"]
    assert api.sessions["s2"].questions == ["other tab"]


@pytest.mark.parametrize("body", [{}, {"session_id": "s1"}, {"session_id": "s1", "message": ""},
                                  {"session_id": "s1", "message": "x" * 2001}])
def test_bad_requests_are_rejected(client, body):
    assert client.post("/chat", json=body).status_code == 422


def test_access_code(client, monkeypatch):
    monkeypatch.setenv("ACCESS_CODE", "secret")
    body = {"session_id": "s1", "message": "hi"}
    assert client.post("/chat", json=body).status_code == 401
    assert client.post("/chat", json=body, headers={"X-Access-Code": "wrong"}).status_code == 401
    assert client.post("/chat", json=body, headers={"X-Access-Code": "secret"}).status_code == 200


def test_old_sessions_are_dropped(client, monkeypatch):
    monkeypatch.setattr(api, "MAX_SESSIONS", 3)
    for i in range(5):
        client.post("/chat", json={"session_id": f"s{i}", "message": "hi"})
    assert list(api.sessions) == ["s2", "s3", "s4"]


def test_hubs_ranking(client):
    hubs = client.get("/hubs").json()
    assert len(hubs) == 15
    assert hubs[0]["name"] == "Minneapolis" and hubs[0]["main_driver"].startswith("Extreme cold")
    totals = [h["total_disruption_days"] for h in hubs]
    assert totals == sorted(totals, reverse=True)


def test_rate_limit_per_address(client, monkeypatch):
    monkeypatch.setattr(api, "RATE_LIMIT", 2)
    body = {"session_id": "s1", "message": "hi"}
    assert client.post("/chat", json=body).status_code == 200
    assert client.post("/chat", json=body).status_code == 200
    r = client.post("/chat", json=body)
    assert r.status_code == 429 and "Too many questions" in r.json()["detail"]
    # A different client address (behind Render's proxy) has its own allowance.
    assert client.post("/chat", json=body, headers={"X-Forwarded-For": "203.0.113.7"}).status_code == 200


def test_each_session_gets_its_own_lock(client):
    client.post("/chat", json={"session_id": "s1", "message": "hi"})
    client.post("/chat", json={"session_id": "s2", "message": "hi"})
    assert api.sessions["s1"].lock is not api.sessions["s2"].lock


def test_about_reports_data_version(client):
    info = client.get("/about").json()
    assert info["noaa_scoring_window"].endswith(info["noaa_years_stored"][-4:])
    assert info["fema_nri_version"] and info["data_refreshed_at"]
