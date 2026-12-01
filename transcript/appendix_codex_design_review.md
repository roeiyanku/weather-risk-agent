# Appendix: independent design review by Codex

**When:** 2026-12-01. **Why:** I asked for the design choices to be explained and checked "alongside
Codex". Claude Code ran the OpenAI Codex CLI (model gpt-5.6-sol), read-only, on a clean copy of the
committed repository without the `.env` file, with the prompt below.

**Outcome:** Codex agreed with 6 of 8 choices (with caveats) and disagreed with 2: the evals and the alert
pipeline. Its findings that were acted on: a stale eval case, the alert being sent before the refreshed
data was tested, number-grounding of the answer text, a per-session lock, an alert threshold, the data
version in the UI, paraphrased eval cases, and wording ("estimated" disruption days). Some suggestions
were kept as next steps instead (object storage for snapshots, an independent judge model).

## Prompt

```text
You are a senior AI/ML systems engineer reviewing a take-home assignment. Read docs/ASSIGNMENT.pdf (or the summary in CLAUDE.md), README.md, docs/DESIGN.md, docs/ASSUMPTIONS.md and the code in app/, evals/ and tests/. Do not modify any files.

The task: an AI agent that helps a US logistics company's analysts decide which distribution hubs are most exposed to weather disruption (for resilience investment). Requirements: public weather/hazard APIs, deterministic scoring, clear reasoning, follow-up questions, chat UI over an API, JSON-schema structured output between LLM and code, an eval set and runner, stated assumptions/uncertainty; bonus: alert when a hub's score changes. Brief: about one day of work, "narrow scope done well beats broad and shallow", Python preferred.

These are the main design choices. For EACH one, give a verdict (agree / agree with caveat / disagree), the strongest argument against it, and what you would have done instead if you disagree. Be concrete and critical; do not just praise.
1. KPI = expected disruption days per year = sum over 11 event types of (events/yr x estimated days lost per event), plus main driver and worst single event; instead of a weighted 0-100 index.
2. Data: NOAA GHCN-Daily airport stations + FEMA National Risk Index county frequencies, pre-fetched into SQLite (not live API calls per question); live NWS alerts are the only live tool.
3. Rolling 20-year window, equal weights, rates over days with a reading; recent change (last 5 vs previous 5 yrs) shown beside the score.
4. Agent: a manual Claude tool-use loop (no framework), 5 strict JSON-schema tools with enums, final answer forced into a JSON schema (answer, key_numbers, sources, confidence, caveats); "code calculates, LLM explains".
5. FastAPI + plain HTML/JS page, sessions in memory, Docker on Render free tier, optional access code.
6. Evals: 15 cases graded by code checks (facts, phrases, number grounding), an LLM judge, tool-path as diagnostic, repeated trials.
7. Score-change alert via a weekly GitHub Actions job that refreshes data and commits the new snapshot.
8. Scope: 15 made-up hubs, 7 hazard families, no Northeast, no forecasts or climate projections.

Then list the top 3 weaknesses an interviewer is most likely to probe, and the top 3 things done well. Keep the whole answer under 900 words.
```

## Codex's answer

1. **KPI: expected disruption days/year — Agree with caveat.**  
It is substantially more interpretable than an arbitrary 0–100 index, and the breakdown, main driver, and worst-event fields prevent the total from hiding severity. The strongest objection is that “expected disruption days” overstates validity: the days-lost multipliers are judgment calls, NOAA threshold-days are treated as events, overlapping hazards can be double-counted, and FEMA county frequencies use different definitions and periods. I would call it an **estimated exposure-equivalent disruption-days score** until calibrated against actual hub closures.

2. **NOAA/FEMA snapshots in SQLite; only NWS live — Agree with caveat.**  
This is the right reliability/reproducibility tradeoff for a one-day demo. It still satisfies “use public APIs” because the database is built from them. The strongest objection is spatial and temporal mismatch: an airport station may not represent the warehouse, FEMA is county-level, and the committed snapshot can become stale. The UI should prominently show data-version and last-refresh timestamps, not merely mention them in documentation.

3. **Rolling 20 years, equal weights, observed-day rates, 5-vs-5 change — Agree with caveat.**  
Twenty years is a defensible compromise, supported by the included 10/20/30-year sensitivity analysis. The strongest objection is that pooling observed days is not literally equal weighting of annual rates and assumes missing readings are random. The 5-vs-5 comparison is also noisy and can be mistaken for a climate trend despite its disclaimer. I would add coverage percentages and uncertainty intervals before analysts rely on the change indicator.

4. **Manual Claude loop, five strict tools, structured final output — Agree.**  
For this scope, a framework would add more machinery than value. “Code calculates, LLM explains” is exactly the right boundary. The strongest objection is that schema compliance prevents malformed output, not unsupported prose: the grounding evaluator checks `key_numbers`, but not every numerical or factual claim in `answer`. The large assumptions document in every prompt also increases cost and creates another synchronization surface.

5. **FastAPI, plain UI, in-memory sessions, Render, access code — Agree with caveat.**  
This is appropriately small and produces a real API-backed chat experience. The strongest objection is operational fragility: sessions disappear on restart, do not work across instances, and concurrent requests using the same session could mutate one `Agent.messages` list unsafely. An optional access code also leaves an open deployment exposed to API-cost abuse. Fine for a controlled interview; not production-ready.

6. **Fifteen eval cases with code checks, judge, path diagnostics, repetition — Disagree.**  
The breadth and repeated trials are good, but the suite is too coupled to known answers and wording to establish generalization. The same model family acts as agent and judge; phrase checks are brittle; tool-number grounding does not validate prose; and at least one case is stale—`year_out_of_range` expects coverage beginning in 2016 although the current database covers 1996–2025. Most importantly, the reported 42/42 live result used the old 10-year scoring data and was not rerun after the material scoring change. I would use held-out paraphrases and adversarial cases, invariant-based grading, injected API/tool failures, and an independent or human-reviewed judge, then rerun the full suite on the shipped snapshot.

7. **Weekly GitHub Actions refresh and committed snapshot — Disagree.**  
It demonstrates the bonus end to end, but weekly downloading 30 years of data and committing a changing 12 MB SQLite binary is an awkward data pipeline. More seriously, the workflow sends the webhook and updates its local baseline before refreshed-data tests run; a failing test could therefore produce an alert for data that is never published. Alerts also fire on any rounded-score, rank, or driver change rather than a decision-relevant threshold. I would validate first, then atomically publish a versioned snapshot to object storage and alert only after publication, with absolute/percentage or rank-band thresholds. Monthly plus annual rollover would likely suffice.

8. **Fifteen synthetic hubs, seven hazard families, no Northeast or projections — Agree with caveat.**  
This follows the brief’s “narrow scope done well” guidance. The strongest objection is that synthetic points and omission of an entire region weaken the credibility of a supposedly US-wide investment decision. Historical exposure without forecasts or climate projections is also backward-looking for long-lived resilience investments. The UI should frame this explicitly as a methodology demonstrator, not a national prioritization product.

### Top three likely interviewer probes

1. **Metric validity:** Why should subjective, overlapping “days lost” values be summed and called an expectation without closure-data calibration?
2. **Evaluation credibility:** Why claim 42/42 when it predates the 20-year change, and why is a current eval case inconsistent with the data range?
3. **Incomplete mandatory deliverable:** The assignment requires the full AI-working session, but the repository inventory contains no transcript and `CLAUDE.md` still lists its export as unfinished.

### Top three things done well

1. Strong separation of responsibilities: deterministic scoring and validated tools produce numbers; the LLM handles routing and explanation.
2. Excellent transparency: assumptions, formulas, data limitations, recent-change caveats, and sensitivity analysis are unusually explicit.
3. A coherent, runnable vertical slice: ingestion, SQLite, API, conversational UI, deployment, tests, eval runner, and live-alert bonus all fit the one-day scope.
