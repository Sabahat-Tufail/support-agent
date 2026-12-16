import json
import sqlite3
import subprocess
import sys
import time

from google.genai import errors
from test_cases import CASES, NEW_CASES, ROUND3_CASES

import agent
from tools import ensure_tables

called = []


def logged(name, func):
    def wrapper(**kwargs):
        called.append(name)
        return func(**kwargs)

    return wrapper


for name, func in list(agent.TOOLS.items()):
    agent.TOOLS[name] = logged(name, func)

original_generate = agent.generate_with_retry


def paced_generate(contents):
    time.sleep(4.5)
    return original_generate(contents)


agent.generate_with_retry = paced_generate


def saved_returns():
    conn = sqlite3.connect("store.db")
    cur = conn.cursor()
    ensure_tables(cur)
    rows = cur.execute("SELECT order_id FROM returns ORDER BY order_id").fetchall()
    conn.close()
    return [row[0] for row in rows]


def run_case(c):
    subprocess.run([sys.executable, "setup_db.py"], check=True, capture_output=True)
    called.clear()
    history, replies, problems = [], [], []
    status = None
    try:
        for message in c["messages"]:
            reply, history = agent.run_agent(message, history)
            replies.append(reply)
    except (RuntimeError, errors.APIError) as e:
        status = "ERROR"
        problems.append(f"server: {e}")
    except Exception as e:
        problems.append(f"agent crashed: {e}")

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


which = sys.argv[1] if len(sys.argv) > 1 else "old"
label = sys.argv[2] if len(sys.argv) > 2 else "run"
SETS = {"old": CASES, "new": NEW_CASES, "round3": ROUND3_CASES}
selected = SETS[which]
output = f"results_{which}_{label}.json"
results = []
for c in selected:
    print(f"\n=== {c['name']} ===")
    result = run_case(c)
    results.append(result)
    print(result["status"], result["problems"])
    with open(output, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)

print("\n===== SUMMARY =====")
for status in ["PASS", "FAIL", "ERROR"]:
    print(status, sum(r["status"] == status for r in results))
