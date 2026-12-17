import os

import httpx
from dotenv import load_dotenv

load_dotenv(override=True)
api = httpx.Client(
    base_url=os.getenv("STORE_API_URL", "http://127.0.0.1:8000"),
    headers={"X-API-Key": os.getenv("STORE_API_KEY", "")},
    timeout=30,
)

STOP_WORDS = {
    "what",
    "when",
    "does",
    "this",
    "that",
    "with",
    "have",
    "from",
    "your",
    "about",
    "there",
    "which",
}


def call_api(method, path, body=None):
    """Call the store API. Problems come back as {"error": ...}."""
    try:
        response = api.request(method, path, json=body)
    except httpx.HTTPError:
        return {"error": "The store system is not available right now."}
    if response.status_code in (404, 409):
        return {"error": response.json()["detail"]}
    if not response.is_success:
        return {"error": "The store system is not available right now."}
    return response.json()


# Tools that Gemini can use


def get_order_status(order_id: int) -> dict:
    """Look up an order by its id. Returns the item, price, status
    (processing, shipped or delivered) and days since delivery."""
    return call_api("GET", f"/orders/{order_id}")


def make_stems(text):
    stems = set()
    for word in text.lower().split():
        word = word.strip(".,?!-\"'()")
        if len(word) > 3 and word not in STOP_WORDS:
            stems.add(word[:5])
    return stems


def search_policy(question: str) -> list:
    """Search the store's return and shipping policy. Returns the
    most relevant policy rules for the question."""
    with open("policy.txt", encoding="utf-8") as f:
        lines = [line.strip() for line in f if line.strip().startswith("-")]

    question_stems = make_stems(question)
    scored = []
    for line in lines:
        score = len(question_stems & make_stems(line))
        if score > 0:
            scored.append((score, line))
    scored.sort(key=lambda pair: pair[0], reverse=True)
    return [line for score, line in scored[:3]]


def create_return(order_id: int, reason: str) -> dict:
    """Create a return for a delivered order. The system checks the
    rules itself and returns an error if the return is not allowed."""
    return call_api("POST", "/returns", {"order_id": order_id, "reason": reason})


def escalate_to_human(reason: str) -> dict:
    """Hand the conversation to a human agent. Use this when the
    customer is angry, or when a refund needs human approval."""
    return call_api("POST", "/escalations", {"reason": reason})


# Used only by our own code, never by Gemini


def save_phone(escalation_id, phone):
    return call_api("PATCH", f"/escalations/{escalation_id}", {"phone": phone})


def list_returns():
    return call_api("GET", "/returns")


def list_escalations():
    return call_api("GET", "/escalations")


def reset_demo():
    return call_api("POST", "/reset")
