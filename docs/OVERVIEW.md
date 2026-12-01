# Weather Risk Intelligence Agent: overview

**By Roei Yanku**

**Live demo:** https://weather-risk-agent-t3fs.onrender.com/ · **Code:** https://github.com/roeiyanku/weather-risk-agent

## The task
A US logistics company runs regional distribution hubs. Severe weather shuts hubs down and costs money, and each
year the company picks a few hubs for resilience upgrades. The assignment: an AI agent that helps analysts
decide which hubs are most exposed to weather disruption, through a chat interface backed by an API, with
deterministic scoring, structured output, an evaluation set, and clearly stated assumptions.

## What I built
A chat agent for 15 hubs (made up, in real US cities) that answers questions such as *"Which Midwest hubs are
most exposed to winter disruption?"*, *"Compare Miami and Houston on hurricanes and floods"*, *"What % of days in
Denver last year had snow?"* and *"Why is Dallas high risk?"*, including follow-up questions.

- **Data from public APIs:** 30 years of daily weather per hub from NOAA and county hazard frequencies from FEMA's
  National Risk Index, stored in SQLite; live warnings from the National Weather Service.
- **Deterministic KPI: estimated disruption days per year** = Σ over 11 event types of (events per year × days
  lost per event), with each hub's main driver and worst single event, so a rare 7-day hurricane isn't hidden.
  Weather events use a rolling 20-year window.
- **Agent:** Claude calls 5 strict JSON-schema tools (rank, compare, explain, daily weather fact, live alerts)
  and explains the results; it never calculates numbers itself. Its answer is forced into a JSON schema
  (answer, key numbers, sources, confidence, caveats). Prompt caching keeps each question to a few cents.
- **Interface:** FastAPI plus a web page with a live hub ranking, answer cards, the raw JSON, and voice input.
- **Bonus:** a weekly job refreshes and tests the data, re-scores the hubs, and posts a webhook alert when a
  change matters for the decision.

## Key decisions
- **Code calculates, the LLM explains:** every number traces to a tool result, and the evals check this.
- **"Days per year", not a weighted 0–100 index:** a unit operations teams use, and every line can be checked.
- **SQLite snapshot, not live API calls per question:** reproducible, fast and demo-safe.
- **Rolling 20-year window, equal weights**, settled in a review with a second AI model (ChatGPT).

## Quality
- **Robust conclusions:** the top 3 (Minneapolis, Denver, Chicago) is the same with 10, 20 or 30 years of data,
  and in 21 of 22 tests that halve or double one days-lost estimate.
- **217 unit tests** and CI on every push.
- **20 eval cases** (the brief's questions and rewordings of them, follow-ups, edge cases, live alerts), each run
  3 times and graded by code checks (facts, wording, no invented numbers) and an LLM judge: **60/60 trials pass**
  on the final version, after error analysis of earlier runs fixed both the agent and the eval cases.
- **Independent reviews:** AI code and security reviews of the whole codebase, plus a design review by Codex.
  All the bugs they found are fixed.

## Assumptions and limits
The hubs are made up. Days lost per event are documented estimates, not company records. FEMA data is county
level. The score measures exposure, not building protection, and is historical, not a forecast. A known blind
spot: one cold threshold (0°F) everywhere under-rates southern hubs. Details: `docs/ASSUMPTIONS.md`.

## How it was built
With Claude Code, in small reviewed steps: research → data → scoring → tools → agent → API and UI → evals →
docs → reviews. `docs/AI_WORKFLOW.md` summarizes the plan and decisions; `transcript/` holds the full session.
