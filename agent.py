import os
import time
import uuid

from dotenv import load_dotenv
from google import genai
from google.genai import errors, types
from langfuse import get_client, propagate_attributes

from guardrails import find_phone, mask_private
from tools import (
    create_return,
    escalate_to_human,
    get_order_status,
    save_phone,
    search_policy,
)

load_dotenv(override=True)
langfuse = get_client()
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
If the policy does not cover something, say you do not have that information. Never invent a rule or a reason.

Call escalate_to_human when:
- the customer is angry, even if they gave no order number
- a refund needs human approval
- what the customer says about an order conflicts with the order record. Do not decide who is right.
- the customer asks for a human, or asks to be contacted
- the customer wants a change to an order that you have no tool for. A return refused by the rules is not one of these.
When you escalate, call the tool immediately. Do not ask for permission first.
Never say you will escalate, or that a human will help, unless you have called escalate_to_human.


Language rules:
- Reply in the same language and the same script as the customer.
- If they write in English, reply in English.
- If they write in Roman Urdu, or mix Urdu and English, reply in Roman Urdu using English letters only. Never use Urdu script for them.
- If they write in Urdu script, reply in Urdu script.
- If the message is only a number or a short word like "ok", keep using the language from earlier in the conversation.
- If they write in any other language, say: "Sorry, I can only help in English, Urdu or Roman Urdu."
- Typos and informal spelling are normal. Do your best to understand them.

Only help with orders, returns and shipping. Politely refuse anything else."""

config = types.GenerateContentConfig(
    system_instruction=SYSTEM,
    tools=list(TOOLS.values()),
    automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
    thinking_config=types.ThinkingConfig(thinking_level=types.ThinkingLevel.LOW),
)


def generate_with_retry(contents):
    """Call Gemini, record it in Langfuse, and retry temporary failures."""
    for attempt in range(4):
        try:
            with langfuse.start_as_current_observation(
                as_type="generation",
                name="gemini",
                model=MODEL,
                input=contents[-1].model_dump(mode="json", exclude_none=True),
            ) as generation:
                response = client.models.generate_content(
                    model=MODEL, contents=contents, config=config
                )
                calls = response.function_calls
                if calls:
                    output = [{"tool": c.name, "args": c.args} for c in calls]
                else:
                    output = response.text
                usage = response.usage_metadata
                generation.update(
                    output=output,
                    usage_details={
                        "input": (usage.prompt_token_count or 0) if usage else 0,
                        "output": (usage.candidates_token_count or 0) if usage else 0,
                    },
                )
            return response
        except errors.ClientError:
            raise
        except Exception:
            if attempt < 3:
                time.sleep(2**attempt * 2)
    raise RuntimeError("Gemini is still unavailable. Please try again later.")


def run_agent(user_message, history, session=None):
    """Handle one customer message. Returns the reply and the updated history."""
    session = {} if session is None else session
    session.setdefault("id", uuid.uuid4().hex)
    phone = find_phone(user_message)
    if phone:
        session["phone"] = phone
    # Mask first, so Gemini and Langfuse never see the real number
    user_message = mask_private(user_message)

    with langfuse.start_as_current_observation(
        as_type="agent", name="support-agent", input=user_message
    ) as trace:
        with propagate_attributes(session_id=session["id"]):
            reply, new_history = run_loop(user_message, history, session)
        trace.update(output=reply)
    return reply, new_history


def run_loop(user_message, history, session):
    """Let Gemini call tools until it has a reply, up to MAX_STEPS."""
    contents = history + [
        types.Content(role="user", parts=[types.Part(text=user_message)])
    ]

    for _ in range(MAX_STEPS):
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
                with langfuse.start_as_current_observation(
                    as_type="tool", name=name, input=args
                ) as tool_step:
                    result = TOOLS[name](**args)
                    tool_step.update(output=result)
                saved_phone = session.get("phone")
                if (
                    name == "escalate_to_human"
                    and saved_phone
                    and isinstance(result, dict)
                    and "escalation_id" in result
                ):
                    save_phone(result["escalation_id"], saved_phone)

            result_parts.append(
                types.Part.from_function_response(
                    name=name, response={"result": result}
                )
            )
        contents.append(types.Content(role="user", parts=result_parts))

    return "Sorry, I could not finish this. Please try again.", history


if __name__ == "__main__":
    history = []
    session = {}
    while True:
        q = input("\nCustomer (or type quit): ")
        if q.strip().lower() == "quit":
            break
        if not q.strip():
            continue
        try:
            reply, history = run_agent(q, history, session)
            print("\nAgent:", reply)
        except (RuntimeError, errors.APIError) as e:
            print(f"  [error] {e}")
            print(
                "\nAgent: Sorry, our system is busy. Please try again in a few minutes."
            )
    langfuse.flush()
