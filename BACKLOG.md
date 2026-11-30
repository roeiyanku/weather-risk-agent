# Backlog: ideas for later

Build the simplest working version first. Add these only if time allows.
They came from looking at other weather and climate agents.

1. **Pydantic models for tool inputs and outputs.** Generates the JSON schema automatically and validates the LLM's tool calls. (From the PydanticAI weather agent example.)
2. **Separate hazard from vulnerability.** Our score is about how bad the weather is at a location, not how well a building is protected. (From an airport climate-risk tool, Grassi 2025.)
3. **Clarifying questions.** When a question is ambiguous ("Midwest", "last year"), the agent says how it read it or asks. (From WildfireGPT.)
4. **Number-grounding check.** The eval script checks that every number in the answer appears in the tool output. (From a 2026 grounded climate-risk preprint.)
5. **Fallback data source.** If one weather API fails, try another. (From a hybrid NOAA/Open-Meteo MCP server.)

Not planned: multiple agents, packaging tools as an MCP server.
