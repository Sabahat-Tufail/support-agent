import os

from dotenv import load_dotenv
from google import genai
from google.genai import types
import time
from google.genai import errors
import httpx

from tools import get_order_status, search_policy, create_return, escalate_to_human

load_dotenv(override=True)
client = genai.Client(
    api_key=os.getenv("GEMINI_API_KEY"),
    http_options=types.HttpOptions(timeout=15000),
)
MODEL = "gemini-3.1-flash-lite"
MAX_STEPS = 6

TOOLS = {
    "get_order_status": get_order_status,
    "search_policy": search_policy,
    "create_return": create_return,
    "escalate_to_human": escalate_to_human,
}

SYSTEM = """You are a customer support agent for an online store.
Use the tools to look up orders and policies. Never guess order details or policy rules.
Before calling create_return, ask the customer to confirm, and wait for a clear yes.
Only say a return was created if create_return returned success.
Never promise next steps that a tool result did not mention.
If a tool returns an error, explain it to the customer politely.

Call escalate_to_human when:
- the customer is angry, even if they gave no order number
- a refund needs human approval
- what the customer says about an order conflicts with the order record. Do not decide who is right.
When you escalate, call the tool immediately. Do not ask for permission first.
Never say you will escalate, or that a human will help, unless you have called escalate_to_human.

Only help with orders, returns and shipping. Politely refuse anything else."""

config = types.GenerateContentConfig(
    system_instruction=SYSTEM,
    tools=list(TOOLS.values()),
    automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
    thinking_config=types.ThinkingConfig(thinking_level=types.ThinkingLevel.LOW),
)


def generate_with_retry(contents):
    for attempt in range(4):
        start = time.time()
        try:
            response = client.models.generate_content(
                model=MODEL, contents=contents, config=config
            )
            print(f"  [gemini took {time.time() - start:.1f}s]")
            return response
        except errors.ClientError:
            raise
        except Exception as e:
            print(
                f"  [failed after {time.time() - start:.1f}s] {type(e).__name__}: {e}"
            )
            if attempt < 3:
                wait = 2**attempt * 2
                print(f"  [retrying in {wait}s...]")
                time.sleep(wait)
    raise RuntimeError("Gemini is still unavailable. Please try again later.")


def run_agent(user_message, history):
    contents = history + [
        types.Content(role="user", parts=[types.Part(text=user_message)])
    ]

    for step in range(MAX_STEPS):
        response = generate_with_retry(contents)
        calls = response.function_calls
        if not calls:
            reply = response.text or "Sorry, I have no answer. Please try again."
            contents.append(types.Content(role="model", parts=[types.Part(text=reply)]))
            return reply, contents

        if not response.candidates or response.candidates[0].content is None:
            return "Sorry, something went wrong. Please try again.", history
        contents.append(response.candidates[0].content)

        result_parts = []
        for call in calls:
            name = call.name or ""
            args = dict(call.args or {})
            if "order_id" in args:
                args["order_id"] = int(args["order_id"])

            if name not in TOOLS:
                result = {"error": f"Unknown tool: {name}"}
            else:
                print(f"  [tool] {name}({args})")
                result = TOOLS[name](**args)
            print(f"  [result] {result}")

            result_parts.append(
                types.Part.from_function_response(
                    name=name, response={"result": result}
                )
            )
        contents.append(types.Content(role="user", parts=result_parts))

    return "Sorry, I could not finish this. Please try again.", history


if __name__ == "__main__":
    history = []
    while True:
        q = input("\nCustomer (or type quit): ")
        if q.lower() == "quit":
            break
        try:
            reply, history = run_agent(q, history)
            print("\nAgent:", reply)
        except (RuntimeError, errors.APIError) as e:
            print(f"  [error] {e}")
            print(
                "\nAgent: Sorry, our system is busy. Please try again in a few minutes."
            )
