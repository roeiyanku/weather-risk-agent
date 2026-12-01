<div align="center">

# 🌩 Weather Risk Agent

**An AI analyst that tells a logistics company which distribution hubs are most exposed to weather disruption, and why.**

[![Live demo](https://img.shields.io/badge/demo-live-22d3ee?style=flat-square)](https://weather-risk-agent-t3fs.onrender.com/)
![Python](https://img.shields.io/badge/python-3.11-3b82f6?style=flat-square)
![Claude](https://img.shields.io/badge/LLM-Claude%20Opus%205.5-d97757?style=flat-square)
[![Tests](https://github.com/roeiyanku/weather-risk-agent/actions/workflows/tests.yml/badge.svg)](https://github.com/roeiyanku/weather-risk-agent/actions/workflows/tests.yml)
![Evals](https://img.shields.io/badge/evals-20%2F20%20cases%20·%2060%2F60%20trials-22c55e?style=flat-square)
![Data](https://img.shields.io/badge/data-NOAA%20%2B%20FEMA-64748b?style=flat-square)

**[Live demo](https://weather-risk-agent-t3fs.onrender.com/)** · [1-page overview](docs/OVERVIEW.md) · [Design doc](docs/DESIGN.md) · [Methodology](docs/METHODOLOGY.md) · [How I worked with AI](docs/AI_WORKFLOW.md) · [Full AI session](transcript/)

<img src="docs/screenshot-answer.jpg" alt="Weather Risk Agent: a real answer comparing Miami and Houston, next to the live hub ranking" width="900">

</div>

---

## Why

A US logistics company runs 15 regional distribution hubs. Severe weather closes hubs, delays
shipments and costs money, and each year the company picks a few hubs for resilience upgrades.
This agent lets an analyst ask plain questions and get answers built on **public weather and hazard
data** and **fixed, explainable scoring rules**. The AI never invents a number.

```text
> Why is the Dallas hub's weather disruption risk high?

Dallas isn't actually a high-risk hub. It ranks 8th of our 15 hubs, with an estimated 6.0
disruption days per year, just under the average across all hubs (6.2).
What does disrupt Dallas is a mix of smaller hazards: ice storms (1.84 days a year, the
largest single item), high wind (1.30), inland flooding (1.15) and hail (0.89)...

  6.0 days/yr total · rank 8 of 15 · 1.84 days/yr from ice storms (FEMA)
  Confidence: medium · Tools used: explain_hub
```

## ✨ Features

| | |
|---|---|
| 🧮 **Deterministic scoring** | Every hub gets one easy-to-read KPI, *estimated disruption days per year*, computed in Python from 11 event types. The same input always gives the same result, and the top 3 holds up when the assumptions change ([methodology](docs/METHODOLOGY.md#3-is-the-ranking-robust-python-evalssensitivitypy)). |
| 🛠 **Tool-using agent** | Claude picks one of 5 strict, JSON-schema tools (`rank_hubs`, `compare_hubs`, `explain_hub`, `daily_weather_stat`, `get_active_alerts`) and explains what the tool returns. |
| 📐 **Structured output** | Tool inputs are validated against JSON schemas, and the final answer is forced into a JSON schema (`answer`, `key_numbers`, `confidence`, `caveats`, `data_sources`). Each answer card can show its raw JSON. |
| 🔎 **Grounded and honest** | Numbers come only from tools. The agent corrects false premises ("Dallas isn't high risk"), declines what it can't cover (Boston, 1990, the Northeast) and lists caveats. |
| 💬 **Follow-ups** | Conversation memory per browser session: *"Compare Miami and Houston"* → *"What about Charlotte?"* |
| 📊 **Live ranking sidebar** | The deterministic ranking, filterable by region, with the data version and refresh date; click a hub to ask why it scores that way. |
| 🎤 **Voice in and out** | Speak a question (browser speech recognition, Chrome/Edge) and have answers read aloud. |
| 🌩 **Live weather alerts** | Active National Weather Service warnings and advisories for any hub, shown as current conditions next to (not inside) the long-term score. |
| 🔔 **Score-change alerts** | A weekly job refreshes and tests the data, re-scores every hub and posts a webhook alert (for example to Slack) when a change matters for the investment decision. |
| ✅ **Tests and evals** | 217 unit tests and CI, plus 20 eval cases graded by code checks and an LLM judge over repeated trials. |

## 🚀 Quick start

**Try it now:** **https://weather-risk-agent-t3fs.onrender.com/**. It runs on a free plan, so the first request after a quiet period takes about a minute.

**Run locally** (Python 3.11+):

```bash
git clone https://github.com/roeiyanku/weather-risk-agent.git
cd weather-risk-agent
pip install -r requirements.txt

# Add your Anthropic API key (.env is git-ignored)
cp .env.example .env      # then set ANTHROPIC_API_KEY

# Web app: open http://localhost:8000
python -m uvicorn app.api:app --port 8000

# ...or chat in the terminal
python -m app.agent
```

`data/weather.db` (12 MB) is included, so no data download is needed. To rebuild it from the public APIs (no keys required):

```bash
python -m app.fetch_data
```

**Docker:**

```bash
docker build -t weather-risk-agent .
docker run -p 8000:8000 -e ANTHROPIC_API_KEY=sk-ant-... weather-risk-agent
```

| Environment variable | Required | Purpose |
|---|---|---|
| `ANTHROPIC_API_KEY` | yes | Claude API access (from `.env` or the environment) |
| `ACCESS_CODE` | no | If set, `/chat` requires it in the `X-Access-Code` header (the page prompts for it) |

## 🧠 How it works

```mermaid
flowchart LR
    UI["Chat page<br/>static/index.html"] -- "POST /chat" --> API["FastAPI<br/>api.py"]
    UI -- "GET /hubs" --> API
    API --> AG["Agent loop<br/>agent.py · Claude Opus 5.5"]
    AG -- "tool call (strict JSON schema)" --> T["Tools<br/>tools.py"]
    T --> S["Scoring<br/>scoring.py"]
    API -- "ranking, no AI" --> S
    S --> DB[("SQLite<br/>weather.db")]
    F["fetch_data.py"] -- "one-time load" --> DB
    N["NOAA NCEI API<br/>daily weather"] --> F
    E["FEMA National Risk Index<br/>ArcGIS API"] --> F
    T -- "live alerts" --> NWS["National Weather Service<br/>active alerts API"]
    AG -- "JSON answer schema" --> API
```

1. **Data:** `fetch_data.py` downloads the last 30 complete years of daily weather for each hub's airport station from **NOAA**, and county hazard frequencies (hurricane, flood, ice storm, tornado, hail) from the **FEMA National Risk Index**. Both are stored in SQLite.
2. **Scoring:** for each of 11 event types, *events per year × days lost per event*, with NOAA events counted over a **rolling window of the last 20 complete years**, each year weighted equally, summed into estimated disruption days per year. It also reports each hub's **main driver** and **worst single event**, so a rare but severe hurricane isn't hidden by the yearly average.
3. **Agent:** Claude reads the question, calls tools, receives exact numbers, and writes a short answer for a business reader. The answer must match a JSON schema. The tool definitions and system prompt (~7.7k tokens) are prompt-cached, so repeat requests read them at about 5% of the price.
4. **UI:** the page calls `/chat` and shows the answer with stat tiles, a confidence chip, the tools used, sources and caveats, and the raw JSON.

**Current ranking** (estimated disruption days per year, NOAA window 2006–2025): Minneapolis 12.1 · Denver 10.2 · Chicago 8.9 · Kansas City 6.9 · Indianapolis 6.7 · Houston 6.3 · Phoenix 6.2 · Dallas 6.0 · Columbus 6.0 · Charlotte 5.7 · Miami 4.4 (worst single event: a hurricane, ~7 days) · Memphis 4.3 · Atlanta 3.9 · Seattle 2.9 · Los Angeles 2.0

Architecture: [docs/DESIGN.md](docs/DESIGN.md). Scoring, robustness checks, evals and alerts: [docs/METHODOLOGY.md](docs/METHODOLOGY.md). Every assumption and the days-lost table: [docs/ASSUMPTIONS.md](docs/ASSUMPTIONS.md).

## 💬 What you can ask

<details><summary>Start screen</summary><img src="docs/screenshot-home.png" alt="Start screen with example questions and the hub ranking" width="900"></details>


| Question | Tool | Key facts in the answer |
|---|---|---|
| Which hubs in the Midwest are most exposed to winter disruption? | `rank_hubs` | Minneapolis, 10.5 winter days a year, well ahead of Chicago (6.0) |
| Compare Miami and Houston on hurricane and flood exposure. | `compare_hubs` | Miami: more hurricanes (2.13 vs 1.29 days). Houston: more flooding (2.23 vs 1.56) |
| What percentage of days in Denver last year had snowfall? | `daily_weather_stat` | 7.1% (26 of 364 recorded days in 2025) |
| Why is the Dallas hub's weather disruption risk high? | `explain_hub` | Corrects the premise: 8th of 15. Explains ice storms, wind, hail |
| How many days did Phoenix reach 100°F in 2024? | `daily_weather_stat` | 143 days |
| Are there any weather alerts at our hubs right now? | `get_active_alerts` | Live National Weather Service warnings and advisories per hub, kept separate from the long-term score |
| How does the score work? | *(none)* | Explains the method from the documented assumptions |

## 🔔 Score-change alerts (bonus)

A scheduled job re-scores every hub and alerts when a change matters for the investment decision.

```text
Weather risk scores changed for 6 hub(s):
- Chicago: 8.1 -> 8.9 days/yr (+0.8)
- Columbus: 5.2 -> 6.0 days/yr (+0.8), rank 10 -> 9
- Phoenix: 6.9 -> 6.2 days/yr (-0.7), rank 4 -> 7
- Indianapolis: 6.1 -> 6.7 days/yr (+0.6), rank 7 -> 5, main driver High wind (40+ mph) -> Snow (1-6 in in a day)
...
```
<sub>Replaying the real change when the scoring window moved from 10 to 20 years: 9 hubs moved, 6 enough to alert. Scores change when a new year enters the rolling window (each January), NOAA corrects data, or FEMA releases a new National Risk Index.</sub>

- **What it does:** [`app/alerts.py`](app/alerts.py) compares today's scores (total, rank, main driver) with the last saved ones in [`data/score_snapshot.json`](data/score_snapshot.json). A move of ≥ 0.5 days a year, a new main driver, or a change in the top 3 posts JSON to a webhook (`text` works with Slack incoming webhooks; `changes` lists the structured changes for any other receiver). Smaller changes are published without an alert.
- **When it runs:** [`.github/workflows/score-alert.yml`](.github/workflows/score-alert.yml) runs every Monday, or on demand with **Actions → score-alert → Run workflow**. It refreshes the NOAA and FEMA data, **tests it before alerting**, runs the check, writes the result to the run summary, and on a change commits the new data, which redeploys the live site.
- **Setup:** add a repository secret `ALERT_WEBHOOK_URL`. Without it, alerts still appear in the run summary.

```bash
python -m app.alerts --dry-run    # check and print only
python -m app.alerts              # check, send the webhook if ALERT_WEBHOOK_URL is set, save
```

## ✅ Evaluation

```bash
python -m pytest tests -q                 # 217 unit tests, no API calls
python evals/sensitivity.py               # ranking vs window length and days-lost guesses
python evals/check_cases.py               # checks the expected answers against real tool output
python evals/run_evals.py --trials 3      # runs the agent on 20 cases (~$3)
python evals/run_evals.py --case dallas_why_high --no-judge   # one case, code checks only
```

Each eval case is graded by:

| Check | Type | What it verifies |
|---|---|---|
| **facts** | code | The expected numbers and facts are in the answer |
| **phrases** | code | The key wording is there (e.g. "8th" for Dallas) |
| **grounded** | code | Every key number appears in a tool result or the documented method: no invented numbers |
| **judge** | LLM | A second Claude call checks the case's expected behaviour (pass/fail with a reason, JSON schema) |
| **tools** | code, diagnostic | The expected tool and arguments were used (a correct answer reached another way still passes) |
| **prose** | code, diagnostic | Numbers written in the answer text that appear in no tool output, listed for human review |

The 20 cases cover the 4 assignment questions and the same 4 reworded, investment priorities, rankings, weather facts, two multi-turn follow-ups, live alerts, edge cases (unknown hub, year out of range, missing region) and methodology.

**Latest live run, on the shipped version:** 20/20 cases and 60/60 trials passed (3 trials each), for $2.89 with prompt caching. How it got there: the first run of this version passed 52/60. Error analysis found 6 of the 8 failures were faults in the eval itself (stale expectations, a judge that couldn't see the answer's sources, a case contradicting the agent's instructions, a too-narrow number whitelist). The other 2 were real agent slips: a summary that contradicted its own list, and a what-if the model computed itself. Both were fixed with general prompt rules, and `compare_hubs` now returns combined totals so the model never adds numbers up. The `prose` diagnostic still lists a few derived phrasings for review (for example "21 of 22", quoted from the method notes). All runs are in [`evals/results/`](evals/results/).

## 📁 Project structure

```text
weather-risk-agent/
├── app/                     # the application (a Python package)
│   ├── fetch_data.py        # NOAA + FEMA APIs → data/weather.db (standard library only)
│   ├── scoring.py           # deterministic KPI: estimated disruption days per year
│   ├── tools.py             # 5 agent tools: JSON schemas, functions, validation
│   ├── agent.py             # Claude tool loop, system prompt, answer schema, terminal chat
│   ├── api.py               # FastAPI: / · /hubs · /about · /health · POST /chat
│   ├── alerts.py            # bonus: score-change alert + webhook
│   └── static/index.html    # chat page (plain HTML/CSS/JS, no build step)
├── data/
│   ├── hubs.json            # the 15 hubs: city, region, coordinates, NOAA station
│   ├── weather.db           # SQLite: daily_weather (164,309 rows, 30 years) + fema_risk (15 rows)
│   └── score_snapshot.json  # last saved scores, compared by the alert job
├── evals/
│   ├── cases.json           # 20 eval cases
│   ├── check_cases.py       # validates expected answers against the data
│   ├── run_evals.py         # runs and grades the agent
│   ├── sensitivity.py       # does the ranking survive other windows and days-lost values?
│   └── results/             # saved eval runs
├── tests/                   # pytest: data, scoring, tools, agent, API, eval graders
├── docs/
│   ├── OVERVIEW.md          # one-page summary of the assignment and solution
│   ├── DESIGN.md            # architecture, repo structure, data storage choice
│   ├── METHODOLOGY.md       # scoring, robustness checks, evals, alerts
│   ├── AI_WORKFLOW.md       # how the AI agents were used: plan, decisions, what was caught
│   ├── ASSUMPTIONS.md       # every choice, limit and caveat (also given to the agent)
│   ├── BACKLOG.md           # ideas deliberately left out
│   ├── ASSIGNMENT.pdf       # the original brief
│   └── research/            # background research on hazards and data sources
├── transcript/              # the full AI working session (readable + appendices)
├── .github/workflows/       # CI tests on every push; weekly score-change alert
├── CLAUDE.md                # working notes for the AI coding agent (plan and status)
├── Dockerfile · render.yaml · .env.example
└── requirements.txt
```

## ⚠️ Assumptions and limits

- **The hubs are made up** (15 real US cities). Regions follow the US Census Bureau, and there are no Northeast hubs.
- **The "days lost per event" values are estimates** based on public industry reporting, not company closure records. The score is best used to **compare** hubs, not as a forecast.
- **FEMA data is county level**, so it describes the region, not a specific warehouse site.
- **The score measures exposure, not protection:** it can't see backup power or flood barriers.
- **Based on history:** a rolling 20-year window (2006–2025 today). The climate is changing, so each hub also shows its recent change (last 5 years vs the 5 before).

- **One cold threshold everywhere (0°F):** southern hubs aren't winterized, so their winter risk is likely under-rated (e.g. Winter Storm Uri, 2021).

This is a working demonstration of the method on public data, not a finished national product. Full list: [docs/ASSUMPTIONS.md](docs/ASSUMPTIONS.md) and [docs/METHODOLOGY.md](docs/METHODOLOGY.md#4-known-limitations). Next ideas: [docs/BACKLOG.md](docs/BACKLOG.md).

## 🙏 Data sources

- **NOAA NCEI**, [Access Data Service](https://www.ncei.noaa.gov/access/services/data/v1) (GHCN-Daily, `daily-summaries`)
- **FEMA**, [National Risk Index](https://hazards.fema.gov/nri/) (December 2025, county level, via ArcGIS)
- **Anthropic**, [Claude API](https://docs.anthropic.com/) (tool use, structured outputs)

## 🤖 How this was built

Built as a take-home assignment ([brief](docs/ASSIGNMENT.pdf)) together with Claude Code, in small reviewed steps:
research → data → scoring → tools → agent → API and UI → evals → docs → reviews. Key decisions were
challenged by two other AI models (ChatGPT on the scoring window, Codex on the whole design) and by AI code
and security reviews. [`docs/AI_WORKFLOW.md`](docs/AI_WORKFLOW.md) summarizes the plan, the decisions and what
was caught; [`transcript/`](transcript/) holds the full session; [`CLAUDE.md`](CLAUDE.md) is the running plan
and status the coding agent kept.
