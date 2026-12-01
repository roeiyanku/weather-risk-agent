# Appendix: second opinion from ChatGPT on the scoring window

**When:** 2026-12-01. **Why:** I asked whether recent years should weigh more in the score, and asked
Claude Code to "talk to ChatGPT and decide together". Claude Code sent the questions below through ChatGPT
in my browser; this is the conversation as shown on the page (tables flattened to text).

**Outcome:** a rolling 20-year window with equal weights, a separate "recent change" indicator, a
10/20/30-year sensitivity check, and documented limits. One correction afterwards: Claude Code's claim
here that the airport records are reliable back to 1996 turned out to be false for snowfall, which led to
counting rates only over days with a reading (see `docs/METHODOLOGY.md`).

---

### Claude Code (on the user's behalf)

I'm building an AI agent for a US logistics company that ranks 15 distribution hubs by weather-disruption exposure, to pick hubs for multi-year resilience investment. Score = expected disruption days per year = sum over 11 event types of (events per year x estimated days lost per event). Snow, extreme cold, extreme heat (110F+) and high wind are counted from NOAA GHCN-Daily airport station data over a fixed window, 2016-2025, every year weighted equally. Hurricane, flood, ice storm, tornado and hail frequencies come from FEMA's National Risk Index (long-term county averages). Question: what is the best time window and weighting for the NOAA part? Options: (A) keep fixed 2016-2025; (B) rolling last 10 complete calendar years, updated each January, equal weights; (C) rolling window with more weight on recent years (e.g. exponential decay); (D) rolling daily window. My current view: B, plus a separate trend indicator (last 5 years vs previous 5) shown beside the score but not inside it, and no recency weights because they are arbitrary and amplify noise for rare events. I base this on NOAA CPC's Optimal Climate Normals (10-yr temperature, 15-yr precipitation, equal weights) and First Street using a 10-year NOAA series as 'current climate'. Please challenge this: where am I wrong, what would you do differently, and is 10 years too short for rare events like 6+ inch snow days or 110F days? Keep it concise.

### ChatGPT

I agree with B as the default, but I would challenge using a universal 10-year window for all event types. Your objective is long-term investment, not short-term weather forecasting. Statistical stability matters more than reacting quickly to recent weather patterns.

Option

Verdict

Reason

A — Fixed 2016–2025

Avoid long-term

Eventually becomes outdated

B — Rolling 10 years

Best baseline

Stable, transparent, reproducible

C — Recency weighting

Only if validated

Can amplify noise and introduce arbitrary assumptions

D — Daily rolling

Unnecessary

Adds volatility without meaningful investment value

1. Your justification is slightly flawed

NOAA CPC: Its 10-year temperature window is optimized for forecasting seasonal average temperatures, not the frequency of extreme events. These are different statistical problems.
Official Long-Lead Forecasts

First Street: Its methodology incorporates climate projections, rather than relying exclusively on historical frequencies.
First Street

Equal weighting: This is a sensible default, but not inherently superior. Both window length and weighting involve assumptions that should ideally be backtested.

2. Ten years is too short for rare events

Consider a hub experiencing an average of one extreme snow event every five years.

Under a simple Poisson assumption:

Probability of observing zero events despite genuine exposure

10 years

13.5%

20 years

1.8%

30 years

0.25%

A 10-year window could incorrectly make a genuinely exposed hub appear risk-free.

3. What I would implement

Use rolling windows, updated annually, with equal weights.

Event type

Suggested starting window

Extreme cold

15 years

Extreme heat (110°F+)

15–20 years

Heavy snow (6+ inches)

20–30 years

High wind

20 years

These are starting assumptions, not empirically optimized windows. For heat especially, longer windows can underestimate current risk because of climate change.

Additionally:

Trend indicator: Keep your 5-vs-5 comparison, but label it "recent change" rather than a statistically established trend.

Uncertainty: Include confidence intervals, particularly for rare events.

Sensitivity analysis: Compare hub rankings using 10-, 15-, 20- and 30-year windows.

Backtesting: Test which window best predicts the following 3–5 years of event frequencies.

4. A potentially bigger problem

Your NOAA and FEMA frequencies may use different observation periods and event definitions. Also, consecutive extreme-weather days and overlapping hazards could cause double-counting of disruption days.

These issues may affect your ranking more than recency weighting.

Bottom line: Choose a modified B — annually updated, equally weighted rolling windows, with hazard-specific lengths. Keep the trend indicator separate, and use backtesting and ranking stability to justify the final window selection. For multi-year investments, also consider a separate forward-looking climate scenario.

### Claude Code (on the user's behalf)

Good points; the Poisson argument convinces me that 10 years is too short for the rarest NOAA events, and you're right that CPC OCN targets seasonal means, not extreme-event frequency. Let's agree on a final design under real constraints: a 1-day prototype that must be explainable in a 20-minute interview, airport stations have reliable GHCN-Daily records back to at least 1996, and the NOAA part is only 5 of the 11 event types. I'm wary of 4 different hazard-specific windows: it's hard to explain and the lengths would themselves be unvalidated choices. Counter-proposal: (1) ONE rolling window of the last 20 complete years (2006-2025 today), equal weights, updated each January. That cuts the zero-event probability from 13.5% to 1.8% in your example and stays reasonably current. (2) Keep the 5-vs-5 'recent change' indicator separate, labelled as recent change, not a trend. (3) A one-off sensitivity check reporting how the hub ranking changes with 10/20/30-year windows (e.g. Spearman rank correlation), documented in the design doc, instead of a full backtest. (4) Document the double-counting risk (one multi-day storm can count as heavy snow + cold + wind) as a known limitation. Do you agree, or would you change anything? One-paragraph answer please.

### ChatGPT

I agree with your counter-proposal and would adopt it as the final design. A single 20-year rolling window (2006–2025), equally weighted and updated annually, is a defensible compromise between statistical reliability, climate relevance and explainability. Keeping the 5-vs-5 recent-change indicator separate avoids introducing subjective weights. The 10/20/30-year sensitivity analysis is sufficient for a one-day prototype, although alongside Spearman correlation, I would check whether the top three investment-priority hubs remain consistent, since that is the actual business decision. I would add only two safeguards: account for missing station observations rather than treating them as non-events, and explicitly describe the score as an estimated historical exposure proxy, not a calibrated prediction of future disruption days. Document double-counting and climate non-stationarity as known limitations. Twenty years is not necessarily statistically optimal, but it is a reasonable, transparent and interview-defensible engineering decision.
