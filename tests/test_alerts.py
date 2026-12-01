"""Tests for the score-change alert (no network: the webhook is faked)."""
import json

import pytest

from app import alerts


def hub(name, total, rank, driver="Ice storm"):
    return {"name": name, "total": total, "rank": rank, "main_driver": driver}


def test_no_changes():
    scores = {"dallas": hub("Dallas", 5.9, 8)}
    assert alerts.find_changes(scores, scores) == []


def test_score_rank_and_driver_changes_are_found():
    old = {"dallas": hub("Dallas", 5.9, 8), "miami": hub("Miami", 4.4, 11), "seattle": hub("Seattle", 2.9, 14)}
    new = {"dallas": hub("Dallas", 6.4, 6), "miami": hub("Miami", 4.4, 11, "Hurricane"), "seattle": hub("Seattle", 2.9, 14)}
    changes = alerts.find_changes(old, new)
    assert [c["hub_id"] for c in changes] == ["dallas", "miami"]  # biggest move first; Seattle unchanged
    assert changes[0]["delta"] == 0.5


def test_new_hub_is_reported():
    changes = alerts.find_changes({}, {"boston": hub("Boston", 7.0, 3)})
    assert changes[0]["new_hub"] is True


def test_alert_message_is_readable():
    old, new = {"dallas": hub("Dallas", 5.9, 8)}, {"dallas": hub("Dallas", 6.4, 6, "High wind (40+ mph)")}
    message = alerts.format_alert(alerts.find_changes(old, new))
    assert "Dallas: 5.9 -> 6.4 days/yr (+0.5), rank 8 -> 6, main driver Ice storm -> High wind" in message


@pytest.fixture
def fake_scores(monkeypatch):
    scores = {"dallas": hub("Dallas", 5.9, 8)}
    monkeypatch.setattr(alerts, "current_scores", lambda: dict(scores))
    return scores


@pytest.fixture
def sent(monkeypatch):
    calls = []
    monkeypatch.setattr(alerts, "post_webhook", lambda url, message, changes: calls.append((url, message, changes)))
    return calls


def test_first_run_saves_a_baseline(tmp_path, fake_scores, sent):
    path = tmp_path / "snapshot.json"
    status, changes, _ = alerts.check(path, webhook_url="https://hook")
    assert status == "baseline" and changes == [] and sent == []
    assert json.loads(path.read_text())["scores"]["dallas"]["total"] == 5.9


def test_unchanged_run_sends_nothing(tmp_path, fake_scores, sent):
    path = tmp_path / "snapshot.json"
    alerts.check(path)
    status, _, message = alerts.check(path, webhook_url="https://hook")
    assert status == "unchanged" and sent == [] and "No score changes" in message


def test_change_sends_webhook_and_saves(tmp_path, fake_scores, sent):
    path = tmp_path / "snapshot.json"
    alerts.check(path)
    fake_scores["dallas"] = hub("Dallas", 6.4, 6)
    status, changes, message = alerts.check(path, webhook_url="https://hook")
    assert status == "changed" and len(changes) == 1
    assert sent[0][0] == "https://hook" and "Dallas: 5.9 -> 6.4" in sent[0][1]
    assert json.loads(path.read_text())["scores"]["dallas"]["total"] == 6.4
    assert alerts.check(path)[0] == "unchanged"  # the new scores are the new baseline


def test_dry_run_neither_sends_nor_saves(tmp_path, fake_scores, sent):
    path = tmp_path / "snapshot.json"
    alerts.check(path)
    fake_scores["dallas"] = hub("Dallas", 6.4, 6)
    assert alerts.check(path, webhook_url="https://hook", dry_run=True)[0] == "changed"
    assert sent == [] and json.loads(path.read_text())["scores"]["dallas"]["total"] == 5.9


def test_real_scores_have_every_hub():
    scores = alerts.current_scores()
    assert len(scores) == 15 and scores["minneapolis"]["rank"] == 1


def test_rank_only_change_says_score_unchanged():
    message = alerts.format_alert(alerts.find_changes({"charlotte": hub("Charlotte", 5.6, 8)},
                                                      {"charlotte": hub("Charlotte", 5.6, 9)}))
    assert "Charlotte: score unchanged at 5.6 days/yr, rank 8 -> 9" in message


def test_removed_hub_is_reported():
    changes = alerts.find_changes({"memphis": hub("Memphis", 4.3, 12)}, {})
    assert changes[0]["removed"] is True
    assert "Memphis: removed from the hub list" in alerts.format_alert(changes)


def test_small_change_is_saved_without_an_alert(tmp_path, fake_scores, sent):
    path = tmp_path / "snapshot.json"
    alerts.check(path)
    fake_scores["dallas"] = hub("Dallas", 6.0, 9)  # +0.1 days, rank 8 -> 9, same driver, not in the top 3
    status, changes, message = alerts.check(path, webhook_url="https://hook")
    assert status == "minor" and sent == [] and "below the alert threshold" in message
    assert json.loads(path.read_text())["scores"]["dallas"]["total"] == 6.0  # still published


@pytest.mark.parametrize("before, after", [
    (hub("Chicago", 8.1, 4), hub("Chicago", 8.3, 3)),                      # enters the top 3
    (hub("Chicago", 8.1, 3), hub("Chicago", 8.0, 4)),                      # leaves the top 3
    (hub("Chicago", 8.1, 5), hub("Chicago", 8.2, 5, "Snow (1-6 in)")),     # new main driver
    (hub("Chicago", 8.1, 5), hub("Chicago", 7.6, 5)),                      # -0.5 days
])
def test_decision_relevant_changes_are_significant(before, after):
    assert alerts.find_changes({"chicago": before}, {"chicago": after})[0]["significant"] is True


def test_rank_shuffle_outside_top_3_is_not_significant():
    change = alerts.find_changes({"dallas": hub("Dallas", 6.0, 9)}, {"dallas": hub("Dallas", 6.0, 8)})[0]
    assert change["significant"] is False
