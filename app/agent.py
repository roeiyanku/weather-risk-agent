"""Step 4: the AI agent. Claude answers questions by calling our tools, then explains the results.

How one question is handled:
  1. Send the conversation, the 4 tool definitions and the system prompt to Claude.
  2. If Claude asks for tools, run them with tools.run_tool() and send the results back
     (marked is_error when a tool refused the input). Repeat.
  3. When Claude is done, its final answer is JSON that matches ANSWER_SCHEMA.

The conversation history is kept, so follow-up questions work.
Set ANTHROPIC_API_KEY in the project .env file or in the environment.

Run:  python -m app.agent      (chat in the terminal)
"""
import json
from pathlib import Path

import anthropic
from dotenv import load_dotenv

from app import tools

ROOT = Path(__file__).resolve().parent.parent  # project folder
load_dotenv(ROOT / ".env")

MODEL = "claude-opus-5-5"
MAX_STEPS = 10  # safety limit on tool rounds for one question

# The final answer format. output_config.format makes the API guarantee Claude's answer matches it.
ANSWER_SCHEMA = {
    "type": "object",
    "properties": {
        "answer": {"type": "string", "description": "The answer for the analyst, in plain language."},
        "hubs_mentioned": {"type": "array", "items": {"type": "string", "enum": tools.HUB_IDS}},
        "key_numbers": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "label": {"type": "string"},
                    "value": {"type": "number"},
                    "unit": {"type": "string"},
                },
                "required": ["label", "value", "unit"],
                "additionalProperties": False,
            },
        },
        "data_sources": {"type": "array", "items": {"type": "string"}},
        "confidence": {"type": "string", "enum": ["high", "medium", "low"]},
        "caveats": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["answer", "hubs_mentioned", "key_numbers", "data_sources", "confidence", "caveats"],
    "additionalProperties": False,
}

HUB_LIST = ", ".join(f"{h['name']} ({h['region']})" for h in tools.HUBS.values())

SYSTEM_PROMPT = f"""You are a weather risk analyst for a US logistics company. Analysts use you to decide \
which distribution hubs are most exposed to weather disruption and should get resilience investment.

The company has 15 hubs: {HUB_LIST}.
Regions follow the US Census Bureau; there are no Northeast hubs.

How to answer:
- Every number you give must come from a tool result in this conversation. Never estimate, recall or \
invent weather figures. If no tool can answer, say what you can't answer and offer what you can.
- You may add up or compare numbers the tools returned (for example a combined total), but never work out \
new estimates or what-if scenarios yourself (such as re-scoring a hub with different days-lost values). \
For how robust the ranking is, quote the sensitivity checks in the assumptions below.
- When a sentence summarizes several numbers (a range, a trend, "about the same"), check that it agrees \
with every number you list.
- If the user asks about a hub, region or year we don't cover, say so plainly and suggest the closest \
thing we do cover. Daily weather data covers {tools.FIRST_YEAR}-{tools.LAST_YEAR}; "last year" means {tools.LAST_YEAR}. Scores use the last 20 complete years ({tools.WINDOW_FIRST}-{tools.LAST_YEAR}).
- If a question assumes something the numbers don't show (for example that a hub is high risk when it \
ranks mid-table), correct it politely, using the numbers.
- When you rank or compare hubs, also look at each hub's worst single event: a rare disaster like a \
hurricane can matter more for investment than its yearly average suggests.
- Live alerts (get_active_alerts) describe current conditions only. Keep them separate from the long-term score: an active warning does not change a hub's risk ranking, and a quiet day does not lower it. Say when you checked, and never invent an alert.
- For follow-up questions, use the earlier conversation to work out what the user means.
- Keep the answer short and clear for a business reader: lead with the conclusion, then the key \
numbers, then why. Say which data each number comes from.
- Put the most important figures in key_numbers, exactly as the tools returned them (never a number you \
added up or derived yourself; compare_hubs already gives combined totals). Set confidence \
lower when the answer relies on county-level FEMA data or on the estimated days-lost values, and list \
those limits in caveats.

The method, assumptions and data limits, which you should explain when asked:
<assumptions>
{(ROOT / "docs" / "ASSUMPTIONS.md").read_text(encoding="utf-8")}
</assumptions>"""


class Agent:
    """One conversation with the weather risk agent."""

    def __init__(self, client=None):
        self.client = client or anthropic.Anthropic()
        self.messages = []  # full history, including tool calls and results

    def ask(self, question):
        """Answer one user question. Returns the answer dict plus the tool calls that were made.

        If the question fails (an API error, a refusal, a cut-off answer), the conversation history is
        rolled back to before it, so a failed turn never leaves a broken or unanswered question behind.
        """
        start = len(self.messages)
        try:
            answer = self._run(question)
        except BaseException:
            del self.messages[start:]
            raise
        if answer.get("failed"):
            del self.messages[start:]
            del answer["failed"]
        return answer

    def _run(self, question):
        self.messages.append({"role": "user", "content": question})
        tool_calls = []

        for _ in range(MAX_STEPS):
            response = self.client.beta.messages.create(
                model=MODEL,
                max_tokens=16000,
                # Prompt caching: the marker on the system prompt caches the tools + system prompt (the same
                # for every question); the top-level setting caches the growing conversation as well.
                system=[{"type": "text", "text": SYSTEM_PROMPT, "cache_control": {"type": "ephemeral"}}],
                cache_control={"type": "ephemeral"},
                tools=tools.tool_definitions(),
                messages=self.messages,
                output_config={
                    "effort": "medium",
                    "format": {"type": "json_schema", "schema": ANSWER_SCHEMA},
                },
                # If Claude declines a request, the API retries it on a fallback model automatically.
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
            )
            # Keep Claude's full reply (including any thinking blocks) unchanged in the history.
            self.messages.append({"role": "assistant", "content": response.content})

            if response.stop_reason == "refusal":
                return self._failure("The model declined this request.", tool_calls)

            if response.stop_reason == "pause_turn":
                continue

            if response.stop_reason == "tool_use":
                results = []
                for block in response.content:
                    if block.type != "tool_use":
                        continue
                    result = tools.run_tool(block.name, block.input)
                    is_error = "error" in result
                    tool_calls.append({"tool": block.name, "input": block.input,
                                       "result": result, "is_error": is_error})
                    results.append({"type": "tool_result", "tool_use_id": block.id,
                                    "content": json.dumps(result), "is_error": is_error})
                # All results go back in one message, so parallel tool calls keep working.
                self.messages.append({"role": "user", "content": results})
                continue

            if response.stop_reason == "max_tokens":
                return self._failure("The answer was cut off (too long).", tool_calls)

            if response.stop_reason != "end_turn":  # e.g. the conversation outgrew the context window
                return self._failure(f"The model stopped early ({response.stop_reason}). "
                                     "Try a new chat.", tool_calls)

            # end_turn: the final answer is a JSON text block.
            text = next((b.text for b in response.content if b.type == "text"), None)
            if text is None:
                return self._failure("The model returned no answer text.", tool_calls)
            answer = json.loads(text)
            answer["tool_calls"] = tool_calls
            return answer

        return self._failure(f"Stopped after {MAX_STEPS} tool rounds without a final answer.", tool_calls)

    @staticmethod
    def _failure(reason, tool_calls):
        return {"answer": f"Sorry, I couldn't answer that. {reason}", "hubs_mentioned": [],
                "key_numbers": [], "data_sources": [], "confidence": "low", "caveats": [reason],
                "tool_calls": tool_calls, "failed": True}


def print_answer(a):
    print(f"\n{a['answer']}\n")
    for n in a["key_numbers"]:
        print(f"  • {n['label']}: {n['value']} {n['unit']}")
    if a["caveats"]:
        print("  Caveats: " + "; ".join(a["caveats"]))
    print(f"  Confidence: {a['confidence']} | Sources: {', '.join(a['data_sources'])}")
    print(f"  Tools used: {', '.join(c['tool'] for c in a['tool_calls']) or 'none'}\n")


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")  # Windows consoles otherwise fail on symbols like ° or ≤
    agent = Agent()
    print("Weather risk agent. Ask a question (empty line to quit).")
    while question := input("> ").strip():
        print_answer(agent.ask(question))
