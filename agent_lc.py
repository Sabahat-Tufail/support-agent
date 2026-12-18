import json
import os
from langfuse.langchain import CallbackHandler
from langchain.agents import create_agent
from langchain_google_genai import ChatGoogleGenerativeAI
from agent import MODEL, SYSTEM, langfuse
from guardrails import find_phone, mask_private
from tools import (
    create_return,
    escalate_to_human,
    get_order_status,
    save_phone,
    search_policy,
)
from langchain_core.rate_limiters import InMemoryRateLimiter

model = ChatGoogleGenerativeAI(
    model=MODEL,
    google_api_key=os.getenv("GEMINI_API_KEY"),
    thinking_level="low",
    max_retries=3,
    timeout=15,
    rate_limiter=InMemoryRateLimiter(requests_per_second=1 / 4.5),
)

lc_agent = create_agent(
    model=model,
    tools=[get_order_status, search_policy, create_return, escalate_to_human],
    system_prompt=SYSTEM,
)

handler = CallbackHandler()


def run_agent(user_message, history, session=None):
    original_message = user_message
    user_message = mask_private(user_message)
    result = lc_agent.invoke(
        {"messages": history + [{"role": "user", "content": user_message}]},
        config={"callbacks": [handler]},
    )

    messages = result["messages"]
    phone = find_phone(original_message)
    if phone:
        for m in messages[len(history) :]:
            if type(m).__name__ == "ToolMessage" and m.name == "escalate_to_human":
                result_data = json.loads(m.content)
                if "escalation_id" in result_data:
                    save_phone(result_data["escalation_id"], phone)
    return messages[-1].text, messages


if __name__ == "__main__":
    history = []
    while True:
        q = input("\nCustomer (or type quit): ")
        if q.strip().lower() == "quit":
            break
        if not q.strip():
            continue
        reply, history = run_agent(q, history)
        print("\nAgent:", reply)
        # loop that prints every message in the history
        print("\n--- What happened inside ---")
        for i, m in enumerate(history, start=1):
            kind = type(m).__name__
            print(f"{i}. {kind}: {m.text[:150]}")
            calls = getattr(m, "tool_calls", None)
            if calls:
                for call in calls:
                    print(f"   wants tool: {call['name']}({call['args']})")
    langfuse.flush()
