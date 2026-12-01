# Design: Weather Risk Agent

A short design document covering the system architecture, the repository structure and the data
storage choice, plus the key decisions behind them. How to run it: [README.md](../README.md). Every
assumption and caveat: [ASSUMPTIONS.md](ASSUMPTIONS.md).

## 1. Goal and scope

Help analysts decide **which hubs are most exposed to weather disruption** and should get resilience
investment. The brief asked for *narrow scope done well*, so the agent:

- covers **15 hubs** in the Midwest, South and West, and **7 hazard families** (winter, heat, flooding,
  hurricanes, high wind, tornadoes, hail)
- uses a **rolling 20-year window** of daily history (2006–2025 today) and FEMA's long-term hazard frequencies
- answers four kinds of questions: **rank**, **compare**, **explain** and **daily weather facts**

Out of scope: forecasts and live alerts, site-level building protection, wildfire, earthquakes, and
the Northeast. These are listed in [BACKLOG.md](BACKLOG.md).

**The core principle: code calculates, the LLM explains.** Every number comes from deterministic
Python over stored public data. Claude decides *which* calculation to run and *how to explain* it, and
it is never asked to produce a figure itself.

## 2. System architecture

```mermaid
flowchart TB
    subgraph Browser
        UI["Chat page · static/index.html<br/>plain HTML/CSS/JS, voice input"]
    end
    subgraph Server["Web service (Docker on Render)"]
        API["FastAPI · api.py<br/>GET / · GET /hubs · GET /health · POST /chat<br/>sessions in memory"]
        AG["Agent · agent.py<br/>Claude tool-use loop"]
        T["Tools · tools.py<br/>5 tools, strict JSON schemas"]
        S["Scoring · scoring.py<br/>deterministic KPI"]
        DB[("SQLite · weather.db")]
    end
    C["Claude API<br/>claude-opus-5-5"]
    subgraph Offline["One-time data load"]
        F["fetch_data.py"]
        N["NOAA NCEI<br/>Access Data Service"]
        E["FEMA National Risk Index<br/>ArcGIS FeatureServer"]
    end

    UI -- "POST /chat {session_id, message}" --> API
    UI -- "GET /hubs" --> API
    API --> AG
    AG <-- "messages + tool definitions /<br/>tool_use · JSON answer" --> C
    AG -- "run_tool(name, args)" --> T
    T --> S
    API -- "score_all()" --> S
    S -- SQL --> DB
    T -- "get_active_alerts (live)" --> NWS["National Weather Service<br/>active alerts API"]
    N --> F
    E --> F
    F --> DB
```

### Components and how they talk

| Component | Responsibility | Talks to |
|---|---|---|
| **Chat page** (`static/index.html`) | Sends questions; shows answers as text, stat tiles, confidence, tools, sources and caveats; shows the live hub ranking; voice input | `POST /chat`, `GET /hubs` (JSON over HTTP) |
| **API** (`api.py`) | HTTP layer. Keeps one `Agent` per `session_id` in memory (LRU, max 200), so follow-up questions work. Strips raw tool results from responses. Optional access code. Maps errors to clear 502/503 responses | Agent; Scoring (for `/hubs`) |
| **Agent** (`agent.py`) | The tool-use loop: sends the conversation, system prompt and tool definitions to Claude; runs the tools Claude asks for; returns all results of a turn in one message (failed calls marked `is_error`); repeats until Claude gives its final answer (max 10 rounds) | Claude API; Tools |
| **Tools** (`tools.py`) | 5 functions, each with a strict JSON schema: `rank_hubs`, `compare_hubs`, `explain_hub`, `daily_weather_stat`, and `get_active_alerts` (live NWS warnings, fetched in parallel per hub, never part of the score). `run_tool()` validates input with `jsonschema` and returns `{"error": ...}` instead of raising | Scoring; SQLite; NWS API (alerts only) |
| **Scoring** (`scoring.py`) | The KPI: expected disruption days per year, plus main driver and worst single event | SQLite |
| **Data loader** (`fetch_data.py`) | Downloads NOAA and FEMA data into SQLite. Standard library only, safe to re-run | NOAA and FEMA public APIs (no keys) |

### One question, end to end

```mermaid
sequenceDiagram
    participant U as Chat page
    participant A as FastAPI
    participant G as Agent
    participant C as Claude
    participant T as Tools / Scoring
    U->>A: POST /chat "Why is Dallas high risk?"
    A->>G: ask(question) [session history kept]
    G->>C: messages + system prompt + 4 tool schemas
    C-->>G: tool_use explain_hub {hub_id: "dallas"}
    G->>T: run_tool (schema-validated)
    T-->>G: {total: 6.0, overall_rank: 8, breakdown: [...]}
    G->>C: tool_result
    C-->>G: final answer (JSON matching ANSWER_SCHEMA)
    G-->>A: {answer, key_numbers, confidence, caveats, data_sources, tool_calls}
    A-->>U: JSON → rendered card
```

### Structured output in both directions

- **LLM → code (tool calls):** each tool has a JSON schema with `strict: true` and enums for every
  closed set (hub ids, regions, hazards, stats, years), so Claude can't request a hub or year we
  don't have. `jsonschema` checks again in code; any remaining problem (for example duplicate hubs)
  goes back as an `is_error` tool result that Claude can recover from.
- **LLM → code (final answer):** `output_config.format` forces the answer into `ANSWER_SCHEMA`:
  `answer`, `hubs_mentioned` (enum), `key_numbers[{label, value, unit}]`, `data_sources`,
  `confidence` (high/medium/low) and `caveats`. The UI and the evals read these fields directly
  instead of parsing free text.

### Agent configuration

| Setting | Choice | Why |
|---|---|---|
| Model | `claude-opus-5-5`, effort `medium` | Strong tool use and reasoning; medium effort keeps the cost at about $0.10 per question |
| Tool choice | `auto` | Claude can answer method or out-of-scope questions without a tool |
| System prompt | Role, hub list, answer rules, full `ASSUMPTIONS.md` | Lets the agent explain its own method and limits, and keeps one source of truth for both people and the model |
| Refusal fallback | Server-side fallback (beta) | If a request is declined, the API retries on a fallback model instead of failing |

## 3. Repository structure

```text
weather-risk-agent/
├── app/                     # the application package
│   ├── fetch_data.py        # data layer: NOAA + FEMA → data/weather.db
│   ├── scoring.py           # deterministic KPI
│   ├── tools.py             # agent tools: schemas + functions + validation
│   ├── agent.py             # LLM orchestration + terminal chat
│   ├── api.py               # HTTP API
│   ├── alerts.py            # bonus: score-change alert
│   └── static/index.html    # UI
├── data/
│   ├── hubs.json            # single source of truth for hubs (id, city, region, lat/lon, NOAA station)
│   ├── weather.db           # the data store (committed: 12 MB, so the app runs with no download)
│   └── score_snapshot.json  # last saved scores, for the alert
├── evals/                   # cases.json, check_cases.py, run_evals.py, results/
├── tests/                   # 187 pytest tests (no API calls; Claude is faked)
├── docs/                    # DESIGN.md, ASSUMPTIONS.md (also embedded in the agent's prompt),
│                            # BACKLOG.md, the assignment brief, screenshots, research
├── .github/workflows/       # CI: pytest + eval-case checks on every push; weekly score-alert job
├── README.md · CLAUDE.md
└── Dockerfile · render.yaml · requirements.txt · .env.example
```

Folders are split by role (code, data, docs, evals, tests), and the code paths are resolved from the
package location, so the app runs from any working directory. The layers depend in one direction only, with each module using only the one below it:
`api → agent → tools → scoring → weather.db`. That keeps each layer testable on its own. For example,
scoring is tested without the LLM, and the agent loop is tested with a fake Claude client.

## 4. Data storage choice: SQLite

**Decision:** download the public data once with `app/fetch_data.py` and store it in a single SQLite file,
`data/weather.db`. The agent queries that file and never calls NOAA or FEMA while answering. The one
exception is `get_active_alerts`, which by nature must be live: it calls the National Weather Service at
question time, is never stored, and never feeds the score.

| Table | Rows | Key | Columns |
|---|---|---|---|
| `daily_weather` | 164,309 (15 hubs × 30 years) | (`hub_id`, `date`) | `snow_in`, `precip_in`, `tmax_f`, `tmin_f`, `wind_mph` |
| `fema_risk` | 15 | `hub_id` | county, NRI version, and for each hazard: `_AFREQ` (events/yr), `_EALT` ($/yr), `_RISKS` (0–100) for hurricane, inland and coastal flood; `_AFREQ` for ice storm, tornado, hail |

**Why SQLite:**

- **Right size:** about 164k rows, 12 MB, and read-only while the app runs. A database server would add
  setup and cost with no benefit.
- **Reproducible:** every answer, test and eval runs on the same snapshot, so results are deterministic
  and the evals mean something.
- **Fast and reliable:** a question doesn't wait on, or fail because of, NOAA or FEMA (NOAA's service
  can be slow or rate-limited). The live demo doesn't depend on third-party uptime.
- **Zero operations:** it's a single file baked into the Docker image, with no credentials or migrations.
- **SQL fits the work:** counting days that meet a rule ("snow ≥ 6 in", "low ≤ 0°F") per hub and year
  is a simple `COUNT ... WHERE`.

**Alternatives considered:**

| Option | Why not (for now) |
|---|---|
| Call the APIs live on every question | Slow, rate-limited, can fail mid-demo, and answers change between runs |
| PostgreSQL | Needs a server and credentials for read-only data of 12 MB; the right move only with concurrent writers or much more data |
| CSV or Parquet files | Fine for analysis, but every query would need loading and filtering in Python; SQLite gives indexed queries for free |
| Vector store | Nothing to search semantically: the data is numeric and the questions map to exact calculations |

**Trade-off:** the data is a snapshot (the last 30 complete years, and FEMA NRI December 2025). Refreshing it means
re-running `python -m app.fetch_data`, which is safe to re-run. The weekly score-alert job does exactly that
(see §7).

## 5. Scoring design

**KPI: expected disruption days per year** = Σ over 11 event types of *(events per year × days lost per event)*.

- **Event frequencies** come from data. NOAA daily records give heavy snow, snow, extreme cold, extreme
  heat and high wind; FEMA county frequencies give ice storm, tornado, hail, inland flood, coastal flood
  and hurricane.
- **Days lost per event** are documented estimates: for example 7 for a hurricane, 1.5 for an ice storm,
  1 for heavy snow and 0.25 for a flood. See [ASSUMPTIONS.md](ASSUMPTIONS.md) for the reasoning and
  sources.
- It also reports the **main driver** (the largest contribution) and the **worst single event** (the
  most days per event among events that happen at least once in about 10 years). This keeps Miami's
  rare 7-day hurricane visible even though its yearly average is lower.

**Time window: a rolling 20 years, each year weighted equally.** NOAA events are counted over the last
20 complete years (2006–2025 today); the window moves forward when a new year is loaded each January.
We store 30 years so the choice can be checked.

| Option | Verdict |
|---|---|
| Fixed 10 years (the first version) | Goes stale, and is too short for rare events: a hub with heavy snow once every 5 years shows none in 10 years 13.5% of the time (1.8% in 20) |
| **Rolling 20 years, equal weights** | **Chosen:** stable for rare events, still recent, easy to explain |
| Recency weights (e.g. exponential decay) | Rejected: the weights would be arbitrary and amplify noise |
| Rolling daily | Rejected: a part-year window over- or under-counts winter, and adds noise with no value for multi-year investments |

- **Rates use days with a reading:** (matching days ÷ days with data) × 365.25, so gaps (for example snowfall
  before 2006 at some stations) are not read as calm weather.
- **Recent change** (last 5 years vs the 5 before) is reported beside the score by `explain_hub`, labelled
  as a recent change rather than a trend. For example, Phoenix's 110°F days went from 32 a year (2016–2020)
  to 41 (2021–2025).
- **Sensitivity check** (`evals/window_sensitivity.py`): with 10, 20 or 30 years the **top 3 (Minneapolis,
  Denver, Chicago) are unchanged**, the Spearman rank correlation with the 20-year ranking is 0.96–0.98,
  and no hub moves more than 3 places. Phoenix moves most (#4 → #7 → #10), because its heat is rising.
  (Snowfall before 2006 is mostly blank at Denver, Seattle and Atlanta, so their 30-year snow rates
  effectively use about 20 years; temperature and wind cover all 30.)
  That is why a short window over-reacts and a long one hides the change.
- **How we decided:** this design came out of a review with a second AI model (ChatGPT). It challenged
  the original 10-year window with the rare-event argument above and proposed hazard-specific windows. We
  settled on one 20-year window as easier to explain and no less justified.

**Why this KPI instead of a weighted 0–100 index:** "days a year" is a unit an operations team already
thinks in, the formula is transparent (anyone can check one line of the breakdown), and changing an
assumption has an obvious effect. An earlier weighted-average design was rejected because its weights
were arbitrary and it hid hurricanes.

## 6. Quality: tests and evals

- **187 unit tests** (`pytest`, no API calls): the data (30 years stored, the scoring window complete, known facts such as 26 snow days in
  Denver in 2025), scoring (deterministic, totals add up, climate sanity checks), tools (the 4 assignment
  answers, 11 bad inputs, strict-schema compatibility), the agent loop (fake Claude client), the API, and
  the eval graders.
- **15 eval cases** (one of them on live alerts, judged only on behaviour) run against the real agent (`evals/run_evals.py`). Each one is graded by code
  checks (facts, phrases, **grounding**: every key number must appear in a tool result or the
  documented method) and by an **LLM judge** against a written expected behaviour. Each case runs
  several times (`--trials`), because the agent isn't deterministic. The tool-path check is
  diagnostic only, since what matters is the outcome.
- **Latest live result:** 14/14 cases and 42/42 trials, run on the earlier 10-year data. The cases have since
  been updated to the 20-year window and checked against the tools (14/14); the live run is to be repeated. The first run found two grader problems, not agent
  problems: method numbers come from the prompt, and one phrase list was too narrow. Both were fixed.
  I reviewed the judge's verdicts by hand and agreed with all of them.

## 7. Score-change alerts (bonus)

```mermaid
flowchart LR
    CRON["GitHub Actions<br/>weekly / on demand"] --> F["fetch_data<br/>refresh NOAA + FEMA"]
    F --> A["alerts.py<br/>re-score, compare"]
    SNAP[("data/score_snapshot.json")] --> A
    A -- "change" --> W["Webhook<br/>(e.g. Slack)"]
    A -- "change" --> SUM["Run summary"]
    A -- "change: commit data + scores" --> R["Render redeploys"]
```

- **Trigger:** a scheduled GitHub Actions workflow (`score-alert.yml`, Mondays, or run on demand). No
  server-side scheduler is needed, and each run's log and summary are kept by GitHub.
- **Change rule:** a hub alerts when its total (to 0.1 days), rank or main driver differs from the saved
  snapshot. The snapshot is the state, so a change alerts once and then becomes the new baseline.
- **Delivery:** `POST` JSON to `ALERT_WEBHOOK_URL` (a repo secret): `text` for Slack, `changes` for any
  other system. With no secret set, the alert still shows on the run's summary page.
- **Why scores change:** each January a new year enters the rolling window. NOAA corrections and new
  FEMA releases also change scores. When the window moved from 10 to 20 years, the alert reported 9
  hubs changing (for example *Phoenix 6.9 → 6.2, rank 4 → 7*).

## 8. Deployment, security and limits

- **Deployment:** a Docker image on Render (`render.yaml` Blueprint) at
  https://weather-risk-agent-t3fs.onrender.com/. A push to `main` redeploys automatically.
- **Secrets:** `ANTHROPIC_API_KEY` is read from the environment or a git-ignored `.env` and is never
  committed. The optional `ACCESS_CODE` protects `/chat` from strangers spending the API budget.
- **Untrusted output:** the page renders model text with `textContent` only, never `innerHTML`.
- **Limits:** sessions are kept in memory, so they're lost on restart and tied to one instance. The free
  plan sleeps when idle. The data is a snapshot. The days-lost values are estimates that should be
  calibrated against the company's own closure records.

**Next steps:** live NWS alerts for current conditions; what-if weights; prompt caching to cut the cost per question;
and Redis sessions for multiple instances.
