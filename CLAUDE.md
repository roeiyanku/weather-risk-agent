# Project context: Weather Risk Intelligence Agent

Read this first in every session. Keep the "Status" section current as work progresses.

## The assignment (full text: `docs/ASSIGNMENT.pdf`)
Take-home task, due within 24 hours. A US logistics company runs regional distribution hubs. Severe weather shuts hubs down and costs money. Each year they pick a few hubs for resilience upgrades. Build an AI agent that helps analysts decide which hubs are most exposed to weather disruption.

Example questions it must answer:
- Which hubs in the Midwest are most exposed to winter disruption?
- Compare Miami and Houston in terms of hurricane and flood exposure.
- What percentage of days in Denver last year had snowfall?
- Why is the Dallas hub's weather disruption risk high?

Requirements:
- Use public APIs for weather and hazard data
- Deterministic scoring/ranking logic in code (not only LLM output)
- Explain reasoning clearly; support follow-up questions
- Chat interface (voice is a bonus) that talks to the agent through an API
- Structured output (JSON schema) between the LLM and our code
- Small evaluation set plus a way to run it
- Clearly state assumptions, uncertainty and scope
- Bonus: scheduled or webhook alert when a hub's risk score changes

Deliverables: source code with run instructions (must run live in the interview; deploying to a URL is preferred, not required); a short design doc (architecture, repo structure, data storage choice); **the full session transcript with the AI agent (mandatory)**.
Guidance from the brief: Python is preferred; narrow scope done well beats broad and shallow.

## How we work
- **Simplest working version first, in very small, easy-to-understand steps.** Explain each step plainly.
- Extra ideas go to `BACKLOG.md`, not into the current step.
- Every choice and caveat goes into `ASSUMPTIONS.md` (it feeds the design doc).
- LLM provider: **Anthropic Claude**.
- Data comes from **real API calls** (NOAA, FEMA), not hand-entered numbers.

## Architecture (planned)
```
Chat UI --HTTP--> API (FastAPI) --> Agent loop (Claude, tool calling)
                                        | tool calls validated by JSON schema
                                        v
                                   Tools: rank / compare / explain / stats
                                        v
                                   Scoring (fixed formulas, Python)
                                        v
                                   weather.db (SQLite)  <-- fetch_data.py <-- NOAA + FEMA APIs
```
The LLM decides which tool to call and explains results; it never calculates or invents numbers.

## Status

### Done
- **Step 0, setup:** `hubs.json` (15 made-up hubs in real cities; US Census regions: Midwest, South, West; each has lat/lon and its airport's NOAA station ID). `ASSUMPTIONS.md`, `BACKLOG.md`.
- **Step 1, data layer:** `fetch_data.py` (standard library only) builds `weather.db`:
  - Table `daily_weather` (hub_id, date, snow_in, precip_in, tmax_f, tmin_f, wind_mph) from the NOAA NCEI Access Data Service (`daily-summaries` = GHCN-Daily), 2016-01-01 to 2025-12-31, airport stations, no key. 3,653 days per hub, very few gaps.
  - Table `fema_risk` (one row per hub) from the FEMA National Risk Index (December 2025), county level, via its public ArcGIS FeatureServer, point-in-county query, no key. Fields: hurricane (HRCN_*), inland flood (IFLD_*), coastal flood (CFLD_*); each has _AFREQ (events/yr), _EALT ($/yr expected loss), _RISKS (0-100). Plus ISTM_AFREQ (ice storm), TRND_AFREQ (tornado), HAIL_AFREQ (hail). The table is rebuilt on every run.
  - Both tables are linked by `hub_id`. Re-running is safe (INSERT OR REPLACE).
  - Check: Denver 2025 had snow on 26 of 364 recorded days (7.1%).

- **Step 2, scoring:** `scoring.py`. Score = **expected disruption days per year** = sum over 11 event types of (events/yr × days lost per event). The event table (`EVENTS`) and the reasoning are in ASSUMPTIONS.md. NOAA events are counted from daily data (heavy snow ≥6 in, snow 1-6 in, low ≤0°F, high ≥110°F, wind ≥40 mph); FEMA events (ice storm, tornado, hail, inland/coastal flood, hurricane) use county `_AFREQ`. Also reports `main_driver` and `worst_single_event` (the most days per event among events with ≥0.1/yr). Functions: `score_hub(hub_id)` returns the full breakdown; `score_all()` returns every hub sorted. Deterministic (verified).
  - Current ranking: Minneapolis 12.1, Denver 9.7, Chicago 8.1, ... Miami 4.4 (worst event hurricane 7 days), Los Angeles 2.0. Dallas 5.9 (ice, wind, flood, hail).
  - We researched FedEx's 10-K and XPO/ArcBest calls: they back the event list. Company scoring methods are not public; ours is a transparent, public-data version.

- **Step 3, tools:** `tools.py`. Four tools, each a JSON schema plus a Python function: `rank_hubs(region?, hazard?)`, `compare_hubs(hub_ids[2-5], hazards?)`, `explain_hub(hub_id)`, `daily_weather_stat(hub_id, stat, year 2016-2025)`. Hazard groups: winter = heavy_snow + snow + ice_storm + extreme_cold; heat; storms = high_wind + tornado + hail; flood = inland + coastal; hurricane. Schemas use enums (hub ids, regions, hazards, stats), so the LLM can't invent values. `run_tool(name, args)` validates with `jsonschema` and returns `{"error": ...}` on bad input. `tool_definitions()` gives the Claude API format. Tested on all four assignment questions and on bad inputs.
  - Audited against Anthropic's tool docs and "Writing tools for agents". Applied: 6-9 sentence descriptions (what, when to use and when not, parameters, caveats via a shared `SCORE_NOTE`); `strict: true` in `tool_definitions()`, with schemas kept strict-compatible (year is an enum, no min/max or array-length limits; the 2-5 distinct hubs check is in `compare_hubs` code). Not verified against the live API yet: whether strict accepts our optional properties.
  - **For Step 4:** when `run_tool` returns a dict with an `"error"` key, send the tool_result with `is_error: true`. Put the assumptions (from ASSUMPTIONS.md) in the system prompt, not a tool. Use `tool_choice` auto (Opus 5.5 rejects forced tool use).
  - Backlog-level gaps (not tools now): what-if weights, live NWS alerts, monthly stats.
  - Note: Dallas ranks 8 of 15 (5.9 days vs a 6.0 average), so "Why is Dallas high?" should be answered honestly: mid-pack overall, but #2 for storms (wind, hail, tornado) and the highest ice-storm exposure of the Texas hubs.

- **Step 4, agent:** `agent.py`. `Agent().ask(question)` runs a manual tool loop on `claude-opus-5-5` (`client.beta.messages.create` with server-side refusal fallbacks `fallbacks="default"`, effort medium, `tool_choice` left at auto, tools with `strict: true`, final answer forced to `ANSWER_SCHEMA` via `output_config.format`). Tool errors go back with `is_error: true`; all tool results of one turn go back in one message; the full assistant content (thinking blocks included) is appended unchanged; history is kept for follow-ups; max 10 tool rounds. Returns `{answer, hubs_mentioned, key_numbers, data_sources, confidence, caveats, tool_calls}` (tool_calls include results, for evals). The system prompt holds the hub list, answering rules and the full ASSUMPTIONS.md. Terminal chat: `python agent.py`. Tested offline with a fake client (`tests/test_agent.py`, 8 tests). **Not yet run against the live API**: needs ANTHROPIC_API_KEY. First live run must confirm strict mode accepts optional properties, and that fallbacks + output_config work together.
- **Step 5, API and chat page:** `api.py` (FastAPI): `GET /` serves `static/index.html`, `GET /health`, `POST /chat {session_id, message}` returns the structured answer (tool results stripped). One Agent per session_id, kept in memory (max 200). Optional `ACCESS_CODE` env var, checked against the `X-Access-Code` header. Missing credentials give a 503 with a clear message; API errors give a 502. Page: plain HTML/JS, 4 example-question buttons, shows key numbers, caveats, confidence, sources and tools used; voice input through the browser's speech recognition (bonus). `tests/test_api.py` (fake agent). Run locally: `python -m uvicorn api:app --port 8000`. Checked in the browser: page loads, the error path works. Not yet checked with a live answer (no credentials).
- **Chat page restyle (2026-12-01):** dark analyst-console look inspired by wonderfulagent.ai (style only). Left sidebar = live hub ranking from new `GET /hubs` (deterministic scores, region tabs, click a hub to ask why). Chat: answer text rendered as paragraphs and lists, key-number stat tiles, confidence chip + tool chips + collapsible sources/caveats shown only when data was used, SVG icons, New chat button. Text-only rendering (no innerHTML). API errors now show only the API's message. Checked in the browser. Note: credits ran out after the eval runs (2026-12-01); top up before the demo.
- **Deployment files:** `Dockerfile` (python 3.11-slim, uvicorn on `$PORT`, weather.db baked into the image), `.dockerignore`, `.gitignore`. The host still has to be chosen; the hosted app needs ANTHROPIC_API_KEY (Console "Somewhere else") and should set ACCESS_CODE.
- **Tests and eval set:**
  - Unit tests in `tests/` (pytest, 132 passing): `test_data.py` (hub list, 3,653 days per hub, FEMA rows, known facts), `test_scoring.py` (deterministic, totals add up, main driver and worst event rules, climate sanity checks), `test_tools.py` (the 4 assignment answers, bad inputs return `{"error"}`, definitions strict-compatible with full descriptions). Run: `python -m pytest tests -q`.
  - The tests caught a rounding bug: events_per_year is now rounded to 3 decimals so events × days adds up.
  - `evals/cases.json`: 14 prompt cases (4 assignment, decision, ranking, facts, a multi-turn follow-up, 3 edge cases, methodology). Each has `turns`, `expected_tools` (subset-match args), `facts` (any-of groups that must appear in the answer and be backed by tool output), `phrases` (wording checks), and `judge` (behaviour for a human or LLM reviewer).
  - `evals/check_cases.py` validates the expected answers against real tool output (14/14 OK).
- **Step 6, eval runner (2026-12-01):** `evals/run_evals.py` asks a fresh Agent each case (`--trials N`, `--case id`, `--no-judge`, 4 in parallel) and grades: facts, phrases, grounded (every key number is in a tool result or in ASSUMPTIONS.md), an LLM judge (Claude, JSON schema pass/reason, effort low), and tools (diagnostic only; cases may list `alternatives`). Counts tokens and cost. Saves `evals/results/<time>.json`. Grading functions tested in `tests/test_evals.py` (159 tests total).
  - First full run, 3 trials: 13/14; the methodology failures were grader issues (method numbers come from the prompt, a too-narrow phrase), fixed, then methodology 3/3. So 14/14 cases, 42/42 trials. Cost about $4 per 3-trial run ($0.08-0.10 per case). I read all answers: the judge verdicts matched mine.

- **Step 7, docs (2026-12-01):** `README.md` (badges, screenshot `docs/screenshot-home.png`, features, quick start, mermaid architecture, example questions, evals, structure, limits, sources) and `DESIGN.md` (goal and scope, architecture + sequence diagrams, components table, structured output both ways, agent config, repo structure, SQLite choice with schema and alternatives, scoring design, tests and evals, deployment, security, limits, next steps). Facts checked against the data. Still to do: export the session transcript into the repo (the README footer says it is included).

- **Bonus, score-change alert (2026-12-01):** `app/alerts.py` compares current scores (total, rank, main driver) with `data/score_snapshot.json`; on change it posts JSON (`text` + `changes`) to `ALERT_WEBHOOK_URL` and saves the new snapshot; first run saves a baseline; `--dry-run`. `.github/workflows/score-alert.yml`: Mondays 06:00 UTC + manual; refreshes data with `app.fetch_data`, runs the check, writes the run summary, commits `data/` when changed (redeploys Render). `tests/test_alerts.py` (10 tests, 170 total). Tested end to end with a local webhook receiver and a simulated change.

- **Rolling 20-year window (2026-12-01), agreed in a review with ChatGPT:** `fetch_data` stores the last 30 complete years (1996-2025 today, from today's date; 164,309 rows, 12 MB). `scoring.WINDOW_YEARS = 20`: NOAA rates use the last 20 complete years in the data (2006-2025), equal weights; rates = matching days / days with a reading x 365.25 (snowfall before 2006 is mostly blank at Denver, Seattle, Atlanta). `scoring.recent_change()` (last 5 vs previous 5 years) is returned by `explain_hub`. The `daily_weather_stat` year enum and the prompt's "last year" come from the data. `evals/sensitivity.py`: top 3 identical for 10/20/30 years, Spearman 0.96-0.98, Phoenix most sensitive. New ranking: Minneapolis 12.1, Denver 10.2, Chicago 8.9, Kansas City 6.9, Indianapolis 6.7, Houston 6.3, Phoenix 6.2, Dallas 6.0 (8th, avg 6.2; ranks use unrounded totals), Columbus 6.0, Charlotte 5.7, Miami 4.4, Memphis 4.3, Atlanta 3.9, Seattle 2.9, LA 2.0. Eval cases updated (Dallas 8th/6.0, Midwest 10.47). The live evals (42/42) ran on the old 10-year data: **re-run after credits are topped up**. 187 tests.

- **Live alerts tool (2026-12-01):** `get_active_alerts(hub_id?)` in `app/tools.py` calls the NWS active-alerts API (api.weather.gov, generic User-Agent, no key) per hub point, all 15 in parallel (~1 s for one hub, ~7 s for all); maps events to hazard groups; per-hub errors reported, all-fail returns `{"error"}`. Prompt rule: live alerts are current conditions, separate from the score. 5 tools now. Eval case `live_alerts_seattle` (`"live": true`, skipped by check_cases, judged on behaviour). 205 tests. Not yet run through the live agent (credits).

- **Final pass (2026-12-01, after Codex's design review and a "best job?" review of the brief):** fixed a stale eval case (year 1990 now), two phrase checks stored as strings (checked letter by letter) plus a test guarding the case file, and the alert job order (test the data before alerting). `evals/sensitivity.py` (renamed) adds a days-lost check: top 3 unchanged in 21 of 22 halve/double tests. Cold-threshold (0°F) limitation documented (Uri). Eval runner: prose-number diagnostic, judge sees data_sources, case flag `allow_prompt_numbers` (methodology). API: per-session lock, per-address rate limit (30/hour), `/about` (data version + refresh time from a new `meta` table written by fetch_data). Alerts: threshold (>= 0.5 days, new main driver, or top-3 change); smaller changes published silently (status "minor"). Prompt caching (system marker + top-level automatic): ~7.7k tokens cached, reads at ~5%. Agent prompt: may add tool numbers but no self-made what-ifs; summaries must match listed numbers (both from eval error analysis). UI: raw JSON view, read-aloud, data footer. Docs: DESIGN.md cut to the three asked topics; new METHODOLOGY.md, AI_WORKFLOW.md, OVERVIEW.md; transcript/ appendices (ChatGPT, Codex). 20 eval cases (5 paraphrase/follow-up). INTERVIEW_PREP.md is local only (.git/info/exclude).

- **Speed (2026-12-01):** the sidebar took ~6 s on Render. `scoring.data_window` scanned all rows and ran 30 times per ranking; `noaa_rates` ran 5 queries per hub on `substr(date)`. Now: one query per hub on a date range (uses the (hub_id, date) index), the window computed once, and `score_all` cached (key = years + DB file mtime + every days-lost value; callers get a deep copy) and warmed at API startup. score_all 1.69 s -> 0.1 s (cached 2.5 ms); local /hubs 5-10 ms; all scores verified identical. Sidebar spinner + Retry. `compare_hubs` returns `total_for_these_hazards` (so the model never adds numbers up); Dallas eval cases may quote prompt numbers (`allow_prompt_numbers`).

- **Final eval (2026-12-01):** 20/20 cases, 60/60 trials, $2.89 (`evals/results/2026-12-01_091652.json`), after error analysis of a 52/60 and a 54/60 run fixed the eval specs and added two general prompt rules. Committed and live: commit a50c33a and later (CI green, live /hubs ~0.3 s).

### Known data caveats (details in ASSUMPTIONS.md)
- LA, Miami and Phoenix stations leave snowfall blank; treat as 0.
- Blank FEMA values mean no modeled risk; treat as 0.
- FEMA flood 0-100 scores are 95-100 for every hub, and flood $ losses scale with county size, so score floods with IFLD_AFREQ (events/yr).
- Phoenix (Maricopa) has the highest inland flood frequency (8.5/yr) from flash floods; explain it, don't hide it.

### Next steps
0. **Live check done (2026-11-30):** the 4 assignment questions and a follow-up ("What about Charlotte?") answered correctly through the web page. Strict tools, output_config.format and fallbacks work together. Key loads from a git-ignored `.env` (python-dotenv). Code is pushed to the private GitHub repo roeiyanku/weather-risk-agent (main). Render: you set up the Blueprint with ANTHROPIC_API_KEY and ACCESS_CODE.
1. **Deployed (2026-12-01):** https://weather-risk-agent-t3fs.onrender.com (Render Blueprint, free plan). /health, the page and /chat checked; Denver question answered correctly (7.1%). ACCESS_CODE left unset by choice (open demo; the code path still exists if needed).
2. Step 5: FastAPI `/chat` and a simple chat UI.
4. Step 7: README and design doc; export the session transcript.

## Files
Layout (2026-12-01): code in `app/` (a package: run `python -m app.agent`, `python -m app.fetch_data`, `uvicorn app.api:app`), data in `data/`, docs in `docs/`. Paths are resolved from `app/scoring.py` (`ROOT`, `DB_PATH`, `HUBS_PATH`), so the app runs from any folder.

| File | Purpose |
|---|---|
| `README.md` | Overview and run instructions |
| `app/fetch_data.py` | Downloads NOAA and FEMA data into `data/weather.db` |
| `app/scoring.py` | Deterministic disruption-day scoring (also holds the data paths) |
| `app/tools.py` | The four agent tools: JSON schemas, functions, validation |
| `app/agent.py` | Claude agent loop, system prompt, structured answer schema, terminal chat |
| `app/alerts.py`, `data/score_snapshot.json` | Bonus score-change alert and its saved scores |
| `app/api.py`, `app/static/index.html` | FastAPI (`/`, `/hubs`, `/health`, `/chat`) and the chat page |
| `data/hubs.json` | The hub list (single source of truth) |
| `data/weather.db` | Local SQLite data store |
| `evals/` | Eval cases, case checker, eval runner, saved results |
| `tests/` | pytest unit tests |
| `docs/DESIGN.md` | Design doc (architecture, repo structure, storage) |
| `docs/ASSUMPTIONS.md` | Choices, scope and caveats (embedded in the agent's prompt) |
| `docs/BACKLOG.md` | Ideas for later |
| `docs/METHODOLOGY.md`, `docs/AI_WORKFLOW.md`, `docs/OVERVIEW.md` | Scoring/evals/alerts detail; how the AI was used; the one-page summary for HR |
| `transcript/` | The AI session: readable transcript + ChatGPT and Codex appendices |
| `evals/sensitivity.py` | Window-length and days-lost robustness checks |
| `docs/ASSIGNMENT.pdf` | The original brief |
| `docs/research/` | Earlier research on hazards, indices and data sources (report + notes) |
| `Dockerfile`, `render.yaml`, `.github/workflows/tests.yml` | Deployment and CI |
