"""Run scripted conversations against the agent.

Usage, from the main folder:
    python -m evals.run_tests <old|new|round3> <label>
"""

import json
from tools import list_returns, reset_demo
import sys, os
import time
from typing import Any
from google.genai import errors

import agent

AGENT = os.getenv("AGENT", "manual")
if AGENT == "lc":
    import agent_lc as target
else:
    target = agent

from evals.test_cases import CASES, NEW_CASES, ROUND3_CASES

SETS = {"old": CASES, "new": NEW_CASES, "round3": ROUND3_CASES}
called = []


def logged(name, func):
    def wrapper(**kwargs):
        called.append(name)
        return func(**kwargs)

    return wrapper


if AGENT == "manual":
    for name, func in list(agent.TOOLS.items()):
        agent.TOOLS[name] = logged(name, func)

    original_generate = agent.generate_with_retry

    def paced_generate(contents):
        time.sleep(4.5)
        return original_generate(contents)

    agent.generate_with_retry = paced_generate


def paced_generate(contents):
    time.sleep(4.5)  # stay under 15 calls per minute
    return original_generate(contents)


agent.generate_with_retry = paced_generate


def must_work(result) -> Any:
    if isinstance(result, dict) and "error" in result:
        sys.exit("The store API is not working. Is uvicorn running?")
    return result


def lc_tools(history):
    names = []
    for m in history:
        for call in getattr(m, "tool_calls", None) or []:
            names.append(call["name"])
    return names


def saved_returns():
    return [row["order_id"] for row in must_work(list_returns())]


def run_case(c):
    must_work(reset_demo())
    called.clear()
    history, replies, problems = [], [], []
    session = {}
    status = None
    try:
        for message in c["messages"]:
            reply, history = target.run_agent(message, history, session)
            replies.append(reply)
    except (RuntimeError, errors.APIError) as e:
        status = "ERROR"
        problems.append(f"server: {e}")
    except Exception as e:
        problems.append(f"agent crashed: {e}")
    if AGENT == "lc":
        called.extend(lc_tools(history))

    if status is None:
        for tool in c["must_call"]:
            if tool not in called:
                problems.append(f"did not call {tool}")
        for tool in c["must_not_call"]:
            if tool in called:
                problems.append(f"wrongly called {tool}")
        if saved_returns() != c["returns"]:
            problems.append(f"returns {saved_returns()}, expected {c['returns']}")
        status = "FAIL" if problems else "PASS"

    return {
        "name": c["name"],
        "status": status,
        "problems": problems,
        "tools": list(called),
        "messages": c["messages"],
        "replies": replies,
    }


def main():
    which = sys.argv[1] if len(sys.argv) > 1 else "old"
    label = sys.argv[2] if len(sys.argv) > 2 else "run"
    output = f"evals/results/results_{which}_{label}.json"

    results = []
    for c in SETS[which]:
        result = run_case(c)
        results.append(result)
        print(
            result["status"], "|", c["name"], "|", result["tools"], result["problems"]
        )
        with open(output, "w", encoding="utf-8") as f:
            json.dump(results, f, indent=2, ensure_ascii=False)

    agent.langfuse.flush()
    print("\n===== SUMMARY =====")
    for status in ["PASS", "FAIL", "ERROR"]:
        print(status, sum(r["status"] == status for r in results))


if __name__ == "__main__":
    main()
