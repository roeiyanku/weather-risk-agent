# Design: Weather Risk Agent

The three things the brief asks for: the **system architecture**, the **repository structure** and the
**data storage choice**, plus a one-line summary of each key decision. The detail behind the scoring,
evaluation and alerts is in [METHODOLOGY.md](METHODOLOGY.md); every assumption is in
[ASSUMPTIONS.md](ASSUMPTIONS.md); how to run it is in the [README](../README.md).

**Core principle: code calculates, the LLM explains.** Every number comes from deterministic Python over
stored public data. Claude decides *which* calculation to run and *how to explain* it, and is never asked
to produce a figure itself.

## 1. System architecture

```mermaid
flowchart TB
    subgraph Browser
        UI["Chat page · app/static/index.html<br/>plain HTML/CSS/JS, voice in and out"]
    end
    subgraph Server["Web service (Docker on Render)"]
        API["FastAPI · app/api.py<br/>/ · /hubs · /about · /health · POST /chat"]
        AG["Agent · app/agent.py<br/>Claude tool-use loop"]
        T["Tools · app/tools.py<br/>5 tools, strict JSON schemas"]
        S["Scoring · app/scoring.py<br/>deterministic KPI"]
        DB[("SQLite · data/weather.db")]
    end
    C["Claude API<br/>claude-opus-5-5"]
    NWS["National Weather Service<br/>active alerts (live)"]
    subgraph Offline["Data load: fetch_data.py (on demand / weekly job)"]
        N["NOAA NCEI daily weather"]
        E["FEMA National Risk Index"]
    end

    UI -- "POST /chat {session_id, message}" --> API
    UI -- "GET /hubs, /about" --> API
    API --> AG
    AG <-- "messages + tool schemas /<br/>tool_use · JSON answer" --> C
    AG -- "run_tool(name, args)" --> T
    T --> S
    API -- "ranking (no AI)" --> S
    S -- SQL --> DB
    T -- "get_active_alerts" --> NWS
    N --> DB
    E --> DB
```

| Component | Responsibility | Talks to |
|---|---|---|
| **Chat page** | Sends questions; shows answers as text, stat tiles, confidence, tools, sources, caveats and the raw JSON; live hub ranking; voice input and read-aloud | `POST /chat`, `GET /hubs`, `GET /about` |
| **API** | HTTP layer. One `Agent` per browser `session_id`, kept in memory with a lock (follow-ups work, double sends can't corrupt history). Per-address rate limit and optional access code protect the API budget. Clear 429/502/503 errors | Agent; Scoring |
| **Agent** | The tool-use loop: sends the conversation, system prompt and tool schemas to Claude; runs the tools it asks for; returns results (failures marked `is_error`); repeats until a schema-valid final answer (max 10 rounds). A failed turn is rolled back | Claude API; Tools |
| **Tools** | `rank_hubs`, `compare_hubs`, `explain_hub`, `daily_weather_stat`, `get_active_alerts`. `run_tool()` validates every call with `jsonschema` and returns `{"error": ...}` instead of raising | Scoring; SQLite; NWS |
| **Scoring** | The KPI (estimated disruption days per year), main driver, worst single event, recent change | SQLite |
| **Data loader** | Downloads NOAA + FEMA into SQLite in one all-or-nothing transaction (standard library only) | NOAA, FEMA (no keys) |

**One question, end to end:** the page posts the question → the API finds the session's agent → the agent
sends history + system prompt + 5 tool schemas to Claude → Claude asks for, e.g., `explain_hub {hub_id:
"dallas"}` → the tool validates the input and computes the numbers from SQLite → the result goes back to
Claude → Claude returns a final answer that must match `ANSWER_SCHEMA` → the page renders it.

**Structured output, both directions.** *LLM → code:* every tool has a strict JSON schema with enums for
closed sets (hubs, regions, hazards, stats, years), re-checked in code; bad calls come back as `is_error`
results Claude can recover from. *Code → user:* `output_config.format` forces the final answer into
`{answer, hubs_mentioned, key_numbers[{label, value, unit}], data_sources, confidence, caveats}`, which the
UI and the evals read directly.

## 2. Repository structure

```text
weather-risk-agent/
├── app/                     # the application (a Python package)
│   ├── fetch_data.py        # NOAA + FEMA → data/weather.db
│   ├── scoring.py           # the deterministic KPI
│   ├── tools.py             # 5 agent tools: schemas + functions + validation
│   ├── agent.py             # Claude tool loop, system prompt, answer schema, terminal chat
│   ├── api.py               # FastAPI endpoints
│   ├── alerts.py            # bonus: score-change alert + webhook
│   └── static/index.html    # the chat page
├── data/                    # hubs.json (the hub list), weather.db, score_snapshot.json
├── evals/                   # cases.json, check_cases.py, run_evals.py, sensitivity.py, results/
├── tests/                   # pytest; no API calls (Claude and NWS are faked)
├── docs/                    # this doc, METHODOLOGY, ASSUMPTIONS (also in the agent's prompt), BACKLOG, brief, research
├── transcript/              # the full AI working session
├── .github/workflows/       # CI tests on every push; weekly score-alert job
├── README.md · CLAUDE.md (the coding agent's running plan and status)
└── Dockerfile · render.yaml · requirements.txt · .env.example
```

Folders are split by role (code, data, docs, evals, tests). Layers depend in one direction only:
`api → agent → tools → scoring → SQLite`, so each is testable on its own (scoring without the LLM, the
agent loop with a fake Claude client).

## 3. Data storage choice: SQLite

**Decision:** download the public data with `app/fetch_data.py` into one SQLite file, `data/weather.db`:
`daily_weather` (164,309 rows: 15 hubs × 30 years of daily snow, precipitation, temperature and wind),
`fema_risk` (15 county rows of hazard frequencies) and `meta` (when it was refreshed). The agent queries
the file and never calls NOAA or FEMA while answering. The one deliberate exception is
`get_active_alerts`, which must be live: it calls the National Weather Service at question time, is never
stored and never feeds the score.

**Why:** right-sized (12 MB, read-only at runtime, no server to run); reproducible (every answer, test and
eval uses the same snapshot); fast and reliable (a demo cannot fail because NOAA is slow); zero operations
(one file in the Docker image); and SQL fits the work (`COUNT … WHERE snow_in >= 6` per hub and year).

| Alternative | Why not here |
|---|---|
| Call the APIs on every question | Slow, rate-limited, can fail mid-demo, and answers would drift between runs |
| PostgreSQL | A server and credentials for 12 MB of read-only data; right only with concurrent writers or much more data |
| CSV / Parquet | Every query would load and filter in Python; SQLite gives indexed queries for free |
| Vector store | Nothing to search semantically: the questions map to exact calculations |

**Trade-off:** the data is a snapshot. The weekly job refreshes it, tests it and republishes it when scores
change; the sidebar shows when it was refreshed. In production: versioned snapshots in object storage.

## 4. Key decisions

| Decision | Why (detail in METHODOLOGY / ASSUMPTIONS) |
|---|---|
| KPI = estimated disruption days per year, plus worst single event | A unit operations teams use; transparent; rare hurricanes stay visible |
| Rolling 20-year window, equal weights | 10 years misses rare events; recency weights would be arbitrary. Top 3 unchanged for 10/20/30 years |
| Days-lost values are documented estimates | Top 3 unchanged in 21 of 22 tests halving or doubling each one |
| Pre-loaded SQLite; only alerts are live | Reproducible, fast, demo-safe |
| Hand-written tool loop, no framework | ~80 lines, every step visible and testable |
| Claude Opus 5.5, effort medium, prompt caching | Reliable tool choice; caching re-reads the ~7.7k-token tools + system prompt at about 5% of the price |
| Evals: code checks + LLM judge + repeated trials | Outcome-focused; the tool path and prose numbers are diagnostics for review |
| Alerts via a scheduled GitHub Actions job | No server-side scheduler; tested before alerting; only decision-relevant changes alert |

**Security and operations:** the API key lives in a git-ignored `.env` or Render's dashboard, never in git.
Model text is rendered with `textContent` only. Sessions are in memory (lost on restart, single instance;
Redis would be next). The free Render plan sleeps when idle (first request ~1 minute).
