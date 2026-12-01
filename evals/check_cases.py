"""Validate the eval set itself, before any LLM is involved.

For every case in evals/cases.json, run the expected tool calls directly and check
that each expected fact really appears in the tool output. If a fact is missing,
the expected answer is wrong (or the data changed), not the agent.

Later, run_evals.py (Step 6) sends the same prompts to the agent and grades its answers:
  1. tools:   did it call the expected tools with the expected arguments?
  2. facts:   does the answer contain every expected fact?
  3. phrases: does it contain the expected wording (e.g. the data years)?
  4. judge:   a short behaviour description for a human or LLM reviewer.

Run:  python evals/check_cases.py
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
sys.path.insert(0, ROOT)

from app import tools  # noqa: E402

CASES = json.load(open("evals/cases.json"))


def check_case(case):
    problems = []
    outputs = []
    if case.get("live"):  # live data (e.g. today's NWS alerts) has no fixed expected answer to check
        return problems
    for call in case["expected_tools"]:
        result = tools.run_tool(call["name"], call["args"])
        if "error" in result:
            problems.append(f"expected call {call['name']}({call['args']}) failed: {result['error']}")
        outputs.append(json.dumps(result).lower())
    text = " ".join(outputs)
    for group in case["facts"]:
        if not any(alt.lower() in text for alt in group):
            problems.append(f"fact {group} is not in the tool output")
    return problems


def main():
    failed = 0
    for case in CASES:
        problems = check_case(case)
        status = "OK  " if not problems else "FAIL"
        print(f"{status} {case['id']:<22} ({case['category']})")
        for p in problems:
            print(f"       - {p}")
        failed += bool(problems)
    print(f"\n{len(CASES) - failed}/{len(CASES)} cases have expected answers backed by the data.")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
