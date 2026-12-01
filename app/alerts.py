"""Bonus: alert when a hub's risk score changes.

Re-scores every hub and compares the result with the last saved scores (data/score_snapshot.json).
Only changes that matter for the investment decision raise an alert (see is_significant): a move of at
least MIN_CHANGE_DAYS, a new main driver, or a hub entering or leaving the top 3. The alert is printed
and, when ALERT_WEBHOOK_URL is set, posted as JSON to that webhook (Slack-compatible "text" field, plus
the structured changes). Smaller changes are saved and published without an alert, to avoid alert
fatigue. The first run only saves a baseline.

Scores change when the data changes: a NOAA correction, a new FEMA National Risk Index release,
or a new year added to the data window. The scheduled GitHub Actions job
(.github/workflows/score-alert.yml) refreshes the data with fetch_data, then runs this check.

Run:  python -m app.alerts              check, alert, save
      python -m app.alerts --dry-run    check and print only (no webhook, no save)
"""
import argparse
import json
import os
import urllib.request
from datetime import datetime, timezone

from app import scoring

SNAPSHOT_PATH = scoring.ROOT / "data" / "score_snapshot.json"
MIN_CHANGE_DAYS = 0.5  # a score move smaller than this (days per year) does not raise an alert
TOP_N = 3              # the investment shortlist: entering or leaving it always raises an alert


def current_scores():
    """{hub_id: {name, total, rank, main_driver}} from the deterministic scoring."""
    labels = {e["key"]: e["label"] for e in scoring.EVENTS}
    return {h["hub_id"]: {"name": h["name"], "total": h["total_disruption_days"], "rank": rank,
                          "main_driver": labels[h["main_driver"]]}
            for rank, h in enumerate(scoring.score_all(), start=1)}


def find_changes(old, new):
    """List the hubs whose total, rank or main driver differs between two score sets."""
    changes = []
    for hub_id, now in new.items():
        before = old.get(hub_id)
        if before is None:
            changes.append({"hub_id": hub_id, "name": now["name"], "new_hub": True, "after": now})
        elif any(before[k] != now[k] for k in ("total", "rank", "main_driver")):
            changes.append({"hub_id": hub_id, "name": now["name"], "before": before, "after": now,
                            "delta": round(now["total"] - before["total"], 2)})
    for hub_id, before in old.items():
        if hub_id not in new:
            changes.append({"hub_id": hub_id, "name": before["name"], "removed": True, "before": before})
    for c in changes:
        c["significant"] = is_significant(c)
    # Biggest score moves first.
    return sorted(changes, key=lambda c: -abs(c.get("delta", 0)))


def is_significant(change):
    """Does this change matter for the investment decision (and so deserve an alert)?"""
    if change.get("new_hub") or change.get("removed"):
        return True
    before, after = change["before"], change["after"]
    return (abs(change["delta"]) >= MIN_CHANGE_DAYS
            or before["main_driver"] != after["main_driver"]
            or (before["rank"] <= TOP_N) != (after["rank"] <= TOP_N))


def format_alert(changes):
    """A short, readable alert message."""
    lines = [f"Weather risk scores changed for {len(changes)} hub(s):"]
    for c in changes:
        if c.get("removed"):
            lines.append(f"- {c['name']}: removed from the hub list (was {c['before']['total']} days/yr)")
            continue
        a = c["after"]
        if c.get("new_hub"):
            lines.append(f"- {c['name']}: new hub, {a['total']} days/yr, rank {a['rank']}")
            continue
        b = c["before"]
        if c["delta"]:
            line = f"- {c['name']}: {b['total']} -> {a['total']} days/yr ({c['delta']:+g})"
        else:
            line = f"- {c['name']}: score unchanged at {a['total']} days/yr"
        if b["rank"] != a["rank"]:
            line += f", rank {b['rank']} -> {a['rank']}"
        if b["main_driver"] != a["main_driver"]:
            line += f", main driver {b['main_driver']} -> {a['main_driver']}"
        lines.append(line)
    lines.append("Scores are estimated disruption days per year (NOAA + FEMA, deterministic scoring).")
    return "\n".join(lines)


def post_webhook(url, message, changes):
    """POST the alert as JSON. "text" works with Slack incoming webhooks; "changes" is for any other receiver."""
    body = json.dumps({"text": message, "changes": changes}).encode()
    request = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.status


def load_snapshot(path=SNAPSHOT_PATH):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def save_snapshot(scores, path=SNAPSHOT_PATH):
    snapshot = {"saved_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "scores": scores}
    path.write_text(json.dumps(snapshot, indent=2) + "\n", encoding="utf-8")


def check(snapshot_path=SNAPSHOT_PATH, webhook_url=None, dry_run=False):
    """Run one check. Returns (status, changes, message).

    status: 'baseline' (first run), 'unchanged', 'minor' (scores moved, but below the alert threshold:
    saved without an alert) or 'changed' (alert sent and scores saved)."""
    new = current_scores()
    snapshot = load_snapshot(snapshot_path)
    if snapshot is None:
        if not dry_run:
            save_snapshot(new, snapshot_path)
        return "baseline", [], f"No earlier scores. Saved a baseline for {len(new)} hubs."

    changes = find_changes(snapshot["scores"], new)
    if not changes:
        return "unchanged", [], f"No score changes since the scores saved at {snapshot['saved_at']} ({len(new)} hubs checked)."

    significant = [c for c in changes if c["significant"]]
    if not significant:
        if not dry_run:
            save_snapshot(new, snapshot_path)
        return "minor", changes, (f"{len(changes)} hub(s) changed slightly, below the alert threshold "
                                  f"(< {MIN_CHANGE_DAYS} days/yr, same main driver, same top {TOP_N}). No alert sent.")

    message = format_alert(significant)
    if not dry_run:
        if webhook_url:
            post_webhook(webhook_url, message, significant)
        save_snapshot(new, snapshot_path)
    return "changed", significant, message


def main():
    parser = argparse.ArgumentParser(description="Alert when a hub's risk score changes.")
    parser.add_argument("--dry-run", action="store_true", help="print only: no webhook, no saved scores")
    args = parser.parse_args()

    webhook_url = os.environ.get("ALERT_WEBHOOK_URL")
    status, changes, message = check(webhook_url=webhook_url, dry_run=args.dry_run)
    print(message)
    if status == "changed":
        print("Webhook: " + ("skipped (dry run)" if args.dry_run else
                             "sent" if webhook_url else "not configured (set ALERT_WEBHOOK_URL)"))

    # In GitHub Actions, also show the result on the run's summary page and expose it to later steps.
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(f"## Hub score check: {status}\n\n```\n{message}\n```\n")
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
            f.write(f"status={status}\n")


if __name__ == "__main__":
    main()
