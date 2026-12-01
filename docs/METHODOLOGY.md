# Methodology: scoring, evaluation and alerts

The detail behind the short [design doc](DESIGN.md): how hubs are scored and why, how the choices were
checked, how the agent is evaluated, and how the alerts work. Every assumption and its source is in
[ASSUMPTIONS.md](ASSUMPTIONS.md).

## 1. The KPI: estimated disruption days per year

**Score = Σ over 11 event types of (events per year × days lost per event).**

| Part | Where it comes from |
|---|---|
| Events per year | **Data.** NOAA daily airport-station records give heavy snow (≥ 6 in), snow (1–6 in), extreme cold (low ≤ 0°F), extreme heat (high ≥ 110°F) and high wind (≥ 40 mph). FEMA's National Risk Index gives county frequencies for ice storm, tornado, hail, inland flood, coastal flood and hurricane. |
| Days lost per event | **Documented estimates** (e.g. hurricane 7, ice storm 1.5, heavy snow 1, flood 0.25, hail 0.1), based on public industry reporting. The right values would come from the company's own closure records. |

Each hub also gets a **main driver** (largest contribution) and a **worst single event** (the most days
lost by one event that happens at least once in about 10 years), so a rare 7-day hurricane is not hidden
by a modest yearly average (Miami).

**Why this KPI and not a weighted 0–100 index:** "days a year" is a unit an operations team already uses;
every number can be traced line by line; and changing an assumption has an obvious effect. A first
design with a weighted index was dropped because its weights were arbitrary and it hid hurricanes. It is
an *estimated exposure* measure, not a calibrated forecast of closures.

## 2. Time window: rolling 20 years, equal weights

NOAA events are counted over the **last 20 complete years** (2006–2025 today); the window moves forward
when a new year is loaded each January. 30 years are stored so the choice can be checked.

| Option | Verdict |
|---|---|
| Fixed 10 years (the first version) | Goes stale, and too short for rare events: a hub with heavy snow once every 5 years shows none in 10 years 13.5% of the time (1.8% in 20) |
| **Rolling 20 years, equal weights** | **Chosen:** stable for rare events, still recent, easy to explain |
| Recency weights (e.g. exponential decay) | Rejected: the weights would be arbitrary and amplify noise |
| Rolling daily | Rejected: a part-year window over- or under-counts winter, and adds noise with no value for multi-year investments |

- **Rates use days with a reading:** (matching days ÷ days with data) × 365.25, so station gaps (e.g.
  snowfall before 2006 at Denver, Seattle and Atlanta) are not read as calm weather. The gaps are spread
  evenly across the months, so they do not bias the seasons.
- **Recent change** (last 5 years vs the 5 before) is shown beside the score by `explain_hub`, labelled as
  a recent change, not a trend. Example: Phoenix's 110°F days went from 32 a year (2016–2020) to 41 (2021–2025).
- **How it was decided:** in a review with a second AI model (ChatGPT), which challenged the original
  10-year window with the rare-event argument and proposed hazard-specific windows; one 20-year window
  was chosen as easier to explain and no less justified.

## 3. Is the ranking robust? (`python evals/sensitivity.py`)

| Check | Result |
|---|---|
| Window length: 10, 20 or 30 years | **Top 3 unchanged** (Minneapolis, Denver, Chicago). Spearman rank correlation with the 20-year ranking 0.97–0.98; no hub moves more than 3 places. Phoenix moves most (#4 → #7 → #10) because its heat is rising: a short window over-reacts, a long one hides the change. |
| Days-lost guesses: each of the 11 values halved and doubled, one at a time | **Top 3 unchanged in 21 of 22 cases.** The exception: if a 110°F day cost 0.2 days instead of 0.1, Phoenix would replace Chicago at #3. |

So the investment shortlist does not hinge on the window or on any single days-lost estimate.

## 4. Known limitations

- **One cold threshold everywhere (0°F).** Southern hubs are not winterized. In Winter Storm Uri (Feb 2021)
  Dallas had lows of 9, 4, −2 and 18°F and the Texas grid failed, but only the −2°F day counts here; Dallas
  had 18 days at 15°F or below in 2006–2025 that the score ignores. Winter risk for Dallas, Houston,
  Memphis and Atlanta is likely under-rated. Fix (future work): thresholds relative to each hub's climate.
- **Events can overlap:** a multi-day storm can count as heavy snow, extreme cold and high wind.
- **Spatial mismatch:** one airport station and one FEMA county stand for each hub; hub points are made up.
- **Exposure, not protection:** the score cannot see backup power, flood barriers or building design.
- **Backward-looking:** history, not climate projections; the recent-change indicator is the only
  forward-leaning signal.

## 5. Evaluation (`python evals/run_evals.py --trials 3`)

20 cases in `evals/cases.json`: the 4 assignment questions, the same 4 **paraphrased**, investment
priority, rankings, weather facts, two **multi-turn follow-ups**, edge cases (unknown hub, year out of
range, no Northeast hubs), methodology, a low-risk hub and **live alerts**. Each runs 3 times on a fresh
agent, because the agent is not deterministic.

| Check | Type | Pass/fail? |
|---|---|---|
| facts | code: expected numbers and facts are in the answer | yes |
| phrases | code: key wording (e.g. "8th" for Dallas) | yes |
| grounded | code: every `key_numbers` value appears in a tool result or a scoring constant | yes |
| judge | LLM: a second Claude call checks the case's expected behaviour (JSON schema: pass + reason) | yes |
| tools | code: the expected tool and arguments were used | diagnostic |
| prose | code: numbers in the answer *text* not found in any tool output, listed for human review | diagnostic |

`evals/check_cases.py` (run in CI) verifies each expected answer against the real tool output, so a
wrong expectation is caught before it is blamed on the agent. Live-data cases are judged on behaviour only.

**Results on the shipped version:** 20/20 cases, 60/60 trials, $2.89 per full run (prompt caching).
The first run of this version passed 52/60. Error analysis of every failure found 6 eval faults (stale
expectations after a data refresh, a judge that couldn't see the answer's data sources, a case that
contradicted the agent's own instructions, a number whitelist too narrow for method questions) and 2 real
agent slips (a summary sentence contradicting the numbers it listed; a what-if the model computed itself).
The agent fixes are general rules in its prompt, plus `compare_hubs` returning combined totals so the model
never adds numbers up. All runs are in `evals/results/`.

## 6. Live weather alerts (`get_active_alerts`)

Active National Weather Service warnings, watches and advisories for one hub or all hubs (fetched in
parallel, about 1 s for one hub), each mapped to our hazard groups. **Current conditions only:** they never
feed the score, and the system prompt tells the agent to keep them separate from the long-term ranking.
Per-hub failures are reported; a full outage returns a clear error.

## 7. Score-change alerts (bonus)

```mermaid
flowchart LR
    CRON["GitHub Actions<br/>weekly / on demand"] --> F["fetch_data<br/>refresh NOAA + FEMA"]
    F --> T["pytest<br/>test the new data"]
    T --> A["alerts.py<br/>re-score, compare"]
    SNAP[("data/score_snapshot.json")] --> A
    A -- "significant change" --> W["Webhook (e.g. Slack)<br/>+ run summary"]
    A -- "any change: commit data" --> R["Render redeploys"]
```

- **Order matters:** the refreshed data is tested before any alert goes out, so a bad download stops the
  job instead of sending an alert about data that will never be published.
- **Alert rule:** only decision-relevant changes alert: a move of ≥ 0.5 days a year, a new main driver, or a
  hub entering or leaving the top 3. Smaller changes are published silently, to avoid alert fatigue.
- **Delivery:** `POST` JSON to the `ALERT_WEBHOOK_URL` secret (`text` for Slack, `changes` for any other
  system). Without the secret, the alert still appears on the run's summary page.
- **When it fires:** each January a new year enters the window; NOAA corrections and new FEMA releases
  also move scores. Replaying the 10 → 20-year window change, 6 of the 9 changed hubs would alert (e.g.
  *Phoenix 6.9 → 6.2, rank 4 → 7*); three ±0.1-day moves would be published without an alert.
- **Production path:** publish versioned snapshots to object storage instead of committing a 12 MB
  database to git, and alert after publication.
