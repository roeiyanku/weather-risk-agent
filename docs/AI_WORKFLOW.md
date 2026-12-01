# How I worked with the AI

A one-page guide to the AI-assisted session behind this project. The full session is in
[`transcript/`](../transcript/); this page summarizes the plan, the decisions I made, and what the
checks caught.

## The agents and what each was used for

| Agent | Role |
|---|---|
| **Claude Code** (Claude Opus 5.5) | The main pair-programmer: explained the brief, planned, researched (parallel research subagents), wrote the code and tests, ran the live checks in a browser, deployed |
| **ChatGPT** | A second opinion on one contested modelling choice: the scoring window and recency weighting ([appendix](../transcript/)) |
| **Codex** (gpt-5.6) | An independent, read-only review of the whole design: a verdict on each of 8 decisions ([appendix](../transcript/)) |
| **Claude code and security reviews** | Fresh-context reviews of the diff, then of the whole codebase |

## The plan, and how it evolved

The working rule from the start: **simplest working version first, in small steps, each explained;
extra ideas go to a backlog.** `CLAUDE.md` holds the plan and status the agent kept up to date.

0. Understand the brief, then do deep research on hazards, risk indices and free data sources
1. Data layer: NOAA daily weather + FEMA National Risk Index into SQLite, from real API calls
2. Deterministic scoring
3. Agent tools (JSON schemas), audited against Anthropic's tool-writing guidance
4. The Claude agent loop with schema-forced answers
5. FastAPI + chat page, then deploy (Render)
6. Eval set and runner
7. Docs; then the bonus alert, reviews, and the fixes they found

## Decisions I made along the way

- **Rejected the first KPI** (a weighted 0–100 average): the weights were arbitrary and it hid hurricanes.
  Replaced with *estimated disruption days per year* plus a "worst single event".
- **Asked whether snow severity was captured**, which split snow into heavy (≥ 6 in) and light days.
- **Asked what really stops trucks and hubs**, which led to the days-lost table, checked against FedEx's
  10-K and XPO/ArcBest earnings calls.
- **Required real API calls** (NOAA, FEMA) rather than hand-entered numbers.
- **Questioned the fixed 10-year window** and recency weights. I had ChatGPT challenge it, and we agreed on
  a rolling 20-year window with equal weights, then verified it with a sensitivity check.
- **Chose a live NWS alerts tool** after asking how many tools a proper weather agent needs.
- **Asked for independent reviews** (code, security, Codex) and a final "are we doing the best job?" pass
  against the brief, which shortened the design doc and added the robustness checks.

## What the AI got wrong, and what caught it

| Mistake | Caught by |
|---|---|
| events × days didn't add up after rounding | unit tests |
| Two eval-grader bugs (method numbers from the prompt, a too-narrow phrase) | the first live eval run, plus checking every judge verdict by hand |
| Claude told ChatGPT the station records were complete back to 1996; snowfall wasn't (Denver 1%) | a coverage check before building on the claim; led to "count only days with a reading" |
| Warm cities returned an error for snow questions; old years were never pruned (CI would break in January) | AI code review of the change |
| Dallas ranked 9th instead of 8th (a tie broken by file order), plus 4 other bugs | AI review of the whole codebase |
| A stale eval case, the alert sent before the data was tested, two eval phrase checks that compared letter by letter | Codex's design review, and fixing it |
| The agent summarized "24 to 26 days" while listing 23, and once computed its own what-if numbers | Live eval runs and reading every failure; fixed with two general prompt rules (60/60 afterwards) |
| The hub ranking took ~6 s on the live site (one query repeated 30 times) | I noticed it in the live demo; fixed with one indexed query per hub plus a cache (now ~0.1 s) |

## How results were verified

- Unit tests (no API calls) and CI on every push.
- Live eval runs with repeated trials, with judge verdicts spot-checked by hand.
- Sensitivity checks on the two biggest assumptions (window length, days-lost values).
- Cross-model reviews, plus browser checks of the live site after each deploy.
