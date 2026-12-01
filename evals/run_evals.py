"""Step 6: run the eval set against the real agent and grade every answer.

For each case in evals/cases.json, a fresh Agent is asked the case's question(s), and the
answer is graded with these checks:
  facts      every expected fact (any one of its alternatives) is in the answer
  phrases    the expected wording is in the answer (e.g. "8th" for Dallas)
  grounded   every number in key_numbers appears in a tool result or is one of the scoring
             constants the agent is given (days per event, thresholds, window): no invented numbers
  judge      a second Claude call checks the behaviour described in the case's "judge" text
  tools      the expected tools were called with the expected arguments
             (shown for diagnosis only: a correct answer reached another way still passes)
  prose      numbers written in the answer TEXT that appear in no tool result, method constant or the
             question (diagnostic only: listed for a human to review, because derived phrasings such as
             "about 3 in 10 years" are legitimate but cannot be matched mechanically)

A trial passes when facts, phrases, grounded and judge all pass. The agent is not
deterministic, so each case can be run several times (--trials) and reported as a pass rate.

Run:
  python evals/run_evals.py                      all cases, 1 trial, with the judge
  python evals/run_evals.py --trials 3           each case 3 times
  python evals/run_evals.py --case dallas_why_high
  python evals/run_evals.py --no-judge           cheaper, fully code-graded
Results are saved to evals/results/<date-time>.json.
"""
import argparse
import json
import os
import re
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
sys.path.insert(0, ROOT)

import anthropic  # noqa: E402

from app import scoring, tools  # noqa: E402
from app.agent import MODEL, SYSTEM_PROMPT, Agent  # noqa: E402

# Claude Opus 5.5, USD per million tokens. Cache writes (5-minute) cost 1.25x input; cache reads $0.20.
PRICE_PER_MTOK = {"input": 4.0, "output": 20.0, "cache_write": 5.0, "cache_read": 0.20}

JUDGE_SCHEMA = {
    "type": "object",
    "properties": {
        "pass": {"type": "boolean"},
        "reason": {"type": "string", "description": "One sentence explaining the verdict."},
    },
    "required": ["pass", "reason"],
    "additionalProperties": False,
}


# ---------- grading (plain functions, unit-tested in tests/test_evals.py) ----------

def answer_text(answer):
    """The text the fact and phrase checks search: the answer plus its key numbers."""
    parts = [answer["answer"]]
    parts += [f"{n['label']} {n['value']:g} {n['unit']}" for n in answer["key_numbers"]]
    return " ".join(parts).lower()


def check_groups(groups, answer):
    """Each group is a list of alternatives; at least one must appear. Returns the missing groups."""
    text = answer_text(answer)
    return [g for g in groups if not any(alt.lower() in text for alt in g)]


def args_match(expected, actual):
    """Every expected argument is present with the same value (lists: expected items are included)."""
    for key, want in expected.items():
        got = actual.get(key)
        if isinstance(want, list):
            if not isinstance(got, list) or not set(want) <= set(got):
                return False
        elif got != want:
            return False
    return True


def check_tools(expected_tools, calls):
    """Returns the expected calls that were not made. An entry may list acceptable 'alternatives'."""
    missing = []
    for exp in expected_tools:
        options = [exp] + exp.get("alternatives", [])
        if not any(c["tool"] == o["name"] and args_match(o["args"], c["input"])
                   for o in options for c in calls):
            missing.append(exp["name"])
    return missing


def numbers_in(value):
    """All numbers anywhere inside a tool result."""
    if isinstance(value, bool):
        return []
    if isinstance(value, (int, float)):
        return [value]
    if isinstance(value, dict):
        return [n for v in value.values() for n in numbers_in(v)]
    if isinstance(value, list):
        return [n for v in value for n in numbers_in(v)]
    return []


def is_grounded(value, tool_numbers):
    """A key number is grounded if some tool number equals it, or rounds to it."""
    return any(value == n or any(value == round(n, d) for d in range(4)) for n in tool_numbers)


# Method numbers the agent may quote without a tool: the scoring constants it is given in its prompt
# (days lost per event, event thresholds, window lengths, hub count, data years). Only these, not every
# number in ASSUMPTIONS.md, so an invented small number is still caught.
METHOD_NUMBERS = sorted({
    *(e["days"] for e in scoring.EVENTS),
    *(float(x) for e in scoring.EVENTS for x in re.findall(r"\d+(?:\.\d+)?", e["label"])),
    len(scoring.EVENTS), len(tools.HUBS), scoring.WINDOW_YEARS, scoring.RECENT_YEARS,
    scoring.WORST_EVENT_MIN_PER_YEAR, tools.FIRST_YEAR, tools.LAST_YEAR, tools.WINDOW_FIRST,
    tools.LAST_YEAR - tools.FIRST_YEAR + 1,
})


def check_grounding(answer, calls, method_numbers=METHOD_NUMBERS):
    """Returns the key numbers that appear neither in a tool result nor in the method description."""
    tool_numbers = [n for c in calls for n in numbers_in(c["result"])] + list(method_numbers)
    return [f"{n['label']} = {n['value']:g}" for n in answer["key_numbers"]
            if not is_grounded(n["value"], tool_numbers)]


def text_numbers(text):
    """Numbers written in a piece of text, e.g. '6.0', '1,226', the 8 in '8th', both years in '2006-2025'."""
    return [float(x.replace(",", "")) for x in re.findall(r"(?<![\w.])\d[\d,]*(?:\.\d+)?", text)]


def check_prose_grounding(answer, calls, question="", method_numbers=METHOD_NUMBERS):
    """Diagnostic: numbers in the answer text that appear in no tool result, method constant or question.
    List markers ("1. ") and the small counts 0-3 ("two hubs", "top 3") are ignored."""
    pool = [n for c in calls for n in numbers_in(c["result"])]
    pool += [n for c in calls for n in text_numbers(json.dumps(c["result"]))]  # numbers inside strings
    pool += list(method_numbers) + text_numbers(question)
    text = re.sub(r"(?m)^\s*\d{1,2}[.)]\s", "", answer["answer"])
    return sorted({f"{v:g}" for v in text_numbers(text) if v > 3 and not is_grounded(v, pool)}, key=float)


# ---------- running ----------

class CountingClient:
    """Wraps the Claude client and adds up the tokens used, so we can report the cost of a run."""

    def __init__(self, client):
        self._client = client
        self.input_tokens = 0
        self.output_tokens = 0
        self.cache_write_tokens = 0
        self.cache_read_tokens = 0
        self._lock = threading.Lock()
        self.beta = self  # the agent calls client.beta.messages.create
        self.messages = self

    def create(self, **kwargs):
        create = self._client.beta.messages.create if "betas" in kwargs else self._client.messages.create
        response = create(**kwargs)
        with self._lock:
            self.input_tokens += response.usage.input_tokens
            self.output_tokens += response.usage.output_tokens
            self.cache_write_tokens += getattr(response.usage, "cache_creation_input_tokens", 0) or 0
            self.cache_read_tokens += getattr(response.usage, "cache_read_input_tokens", 0) or 0
        return response

    def cost(self):
        return (self.input_tokens * PRICE_PER_MTOK["input"]
                + self.output_tokens * PRICE_PER_MTOK["output"]
                + self.cache_write_tokens * PRICE_PER_MTOK["cache_write"]
                + self.cache_read_tokens * PRICE_PER_MTOK["cache_read"]) / 1_000_000


def judge(client, case, answer):
    """Ask Claude whether the answer shows the behaviour described in the case."""
    shown = {k: answer[k] for k in ("answer", "key_numbers", "data_sources", "confidence", "caveats")}
    prompt = f"""You are grading an AI weather-risk analyst for a logistics company.

The user asked (in order):
{json.dumps(case["turns"], indent=2)}

The analyst's final answer:
{json.dumps(shown, indent=2)}

What a good answer must do:
{case["judge"]}

Pass the answer if it does what is described, even if worded differently. Fail it if it \
misses a required point, states something the description contradicts, or invents facts."""
    response = client.messages.create(
        model=MODEL,
        max_tokens=4000,
        messages=[{"role": "user", "content": prompt}],
        output_config={"effort": "low", "format": {"type": "json_schema", "schema": JUDGE_SCHEMA}},
    )
    text = next(b.text for b in response.content if b.type == "text")
    return json.loads(text)


def run_trial(client, case, use_judge):
    """Ask one case's questions to a fresh agent and grade the final answer."""
    agent = Agent(client)
    calls = []
    try:
        for turn in case["turns"]:
            answer = agent.ask(turn)
            calls += answer["tool_calls"]
    except anthropic.AnthropicError as e:
        return {"error": f"{e.__class__.__name__}: {e}", "passed": False}

    # Questions about the method itself may quote figures from the method notes in the prompt
    # (e.g. the sensitivity results); everything else must come from tools or the scoring constants.
    method_numbers = METHOD_NUMBERS + (text_numbers(SYSTEM_PROMPT) if case.get("allow_prompt_numbers") else [])
    checks = {
        "facts": check_groups(case["facts"], answer),
        "phrases": check_groups(case["phrases"], answer),
        "grounded": check_grounding(answer, calls, method_numbers),
        "tools": check_tools(case["expected_tools"], calls),
        "prose": check_prose_grounding(answer, calls, " ".join(case["turns"]), method_numbers),
    }
    passed = not (checks["facts"] or checks["phrases"] or checks["grounded"])
    verdict = None
    if use_judge:
        try:
            verdict = judge(client, case, answer)
        except anthropic.AnthropicError as e:  # one failed judge call must not lose the whole run
            verdict = {"pass": False, "reason": f"Judge call failed: {e.__class__.__name__}"}
        passed = passed and verdict["pass"]
    return {
        "passed": passed,
        "checks": checks,  # each list holds what was missing (empty = passed)
        "judge": verdict,
        "answer": {k: v for k, v in answer.items() if k != "tool_calls"},
        "tool_calls": [{"tool": c["tool"], "input": c["input"], "is_error": c["is_error"]} for c in calls],
    }


def mark(trials, key):
    """Summary cell for one check across trials, e.g. 'ok' or '2/3'."""
    good = sum(1 for t in trials if "error" not in t and
               (t["judge"]["pass"] if key == "judge" else not t["checks"][key]))
    return "ok" if good == len(trials) else f"{good}/{len(trials)}"


def main():
    parser = argparse.ArgumentParser(description="Run the eval set against the real agent.")
    parser.add_argument("--trials", type=int, default=1, help="runs per case (default 1)")
    parser.add_argument("--case", help="run only this case id")
    parser.add_argument("--no-judge", action="store_true", help="skip the AI judge")
    parser.add_argument("--workers", type=int, default=4, help="cases run in parallel (default 4)")
    args = parser.parse_args()

    cases = json.load(open("evals/cases.json", encoding="utf-8"))
    if args.case:
        cases = [c for c in cases if c["id"] == args.case]
        if not cases:
            sys.exit(f"No case with id {args.case!r}.")

    client = CountingClient(anthropic.Anthropic())
    jobs = [(c, t) for c in cases for t in range(args.trials)]
    print(f"Running {len(cases)} case(s) x {args.trials} trial(s) on {MODEL}...\n")
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        outcomes = list(pool.map(lambda job: run_trial(client, job[0], not args.no_judge), jobs))

    results = {c["id"]: [] for c in cases}
    for (case, _), outcome in zip(jobs, outcomes):
        results[case["id"]].append(outcome)

    columns = ["facts", "phrases", "grounded"] + ([] if args.no_judge else ["judge"]) + ["tools", "prose"]
    print(f"{'case':<22}" + "".join(f"{c:<10}" for c in columns) + "passed")
    fully_passed = 0
    for case in cases:
        trials = results[case["id"]]
        good = sum(t["passed"] for t in trials)
        fully_passed += good == len(trials)
        if any("error" in t for t in trials):
            print(f"{case['id']:<22}ERROR: {next(t['error'] for t in trials if 'error' in t)}")
            continue
        print(f"{case['id']:<22}" + "".join(f"{mark(trials, c):<10}" for c in columns)
              + f"{good}/{len(trials)}")
        for t in trials:  # explain each failure in one line
            problems = [f"{k}: {v}" for k, v in t["checks"].items() if v and k not in ("tools", "prose")]
            if t["judge"] and not t["judge"]["pass"]:
                problems.append(f"judge: {t['judge']['reason']}")
            if problems:
                print(f"{'':<24}- " + " | ".join(problems))
            if t["checks"]["prose"]:
                print(f"{'':<24}  (review: numbers in the text not found in tool output: {t['checks']['prose']})")

    total_trials = sum(len(v) for v in results.values())
    passed_trials = sum(t["passed"] for v in results.values() for t in v)
    print(f"\n{fully_passed}/{len(cases)} cases passed every trial "
          f"({passed_trials}/{total_trials} trials passed). 'tools' and 'prose' are diagnostic only.")
    print(f"Tokens: {client.input_tokens:,} in, {client.cache_read_tokens:,} read from cache, "
          f"{client.cache_write_tokens:,} written to cache, {client.output_tokens:,} out. "
          f"Estimated cost: ${client.cost():.2f}")

    os.makedirs("evals/results", exist_ok=True)
    path = f"evals/results/{datetime.now():%Y-%m-%d_%H%M%S}.json"
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"model": MODEL, "trials": args.trials, "judge": not args.no_judge,
                   "cases_fully_passed": fully_passed, "cases": len(cases),
                   "trials_passed": passed_trials, "trials_total": total_trials,
                   "cost_usd": round(client.cost(), 2), "results": results}, f, indent=2)
    print(f"Details saved to {path}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
