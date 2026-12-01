# Backlog: ideas for later

The rule while building: simplest working version first; extra ideas go here.

## Done along the way
- **Number-grounding check** in the evals (key numbers must match tool output; numbers in the answer text are flagged for review).
- **Live current conditions:** the `get_active_alerts` tool (National Weather Service).
- **Score-change alerts** (the brief's bonus), with a threshold so only decision-relevant changes alert.
- **Robustness checks** for the window length and the days-lost estimates (`evals/sensitivity.py`).
- **Prompt caching** for the tools and system prompt.

## Next, in order of value
1. **Calibrate days lost per event** with the company's own closure and delay records (the formula stays the same).
2. **Cold thresholds relative to each hub's climate:** southern hubs aren't winterized (Winter Storm Uri, 2021).
3. **Separate hazard from vulnerability:** add site data (backup power, flood barriers) next to the location's exposure.
4. **Climate projections** for long-lived investments (e.g. downscaled CMIP scenarios), next to the historical score.
5. **A what-if tool:** re-rank with the analyst's own days-lost values, computed in code, not by the model.
6. **More hubs and regions** (the Northeast): one line each in `data/hubs.json` plus a data refresh.
7. **Evaluation:** an independent judge model, human-labelled answers, held-out paraphrases, and injected tool failures.
8. **Operations:** versioned data snapshots in object storage instead of git; sessions in Redis for more than one instance; streaming answers with tool progress.
9. **Clarifying questions** when a request is ambiguous; uncertainty ranges (e.g. year-to-year spread) on each score.

## Considered and not planned
Multiple agents, packaging the tools as an MCP server, an agent framework: more machinery than value at this size.
