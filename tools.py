import sqlite3

RETURN_WINDOW_DAYS = 30
HUMAN_APPROVAL_PRICE = 200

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


def check_return(order):
    if order["status"] != "delivered":
        return "This order has not been delivered yet, so it cannot be returned."
    if order["delivered_days_ago"] > RETURN_WINDOW_DAYS:
        return f"The {RETURN_WINDOW_DAYS}-day return window has passed."
    if order["price"] > HUMAN_APPROVAL_PRICE:
        return "Refunds above 200 need human approval. Escalate to a human."
    return "allowed"


def get_order_status(order_id: int) -> dict:
    """Look up an order by its id. Returns the item, price, status
    (processing, shipped or delivered) and days since delivery."""
    conn = sqlite3.connect("store.db")
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute("SELECT * FROM orders WHERE order_id = ?", (order_id,))
    row = cur.fetchone()
    conn.close()

    if row is None:
        return {"error": f"No order found with id {order_id}"}
    order = dict(row)
    order["return_check"] = check_return(order)
    return order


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


def ensure_tables(cur):
    cur.execute(
        "CREATE TABLE IF NOT EXISTS returns (order_id INTEGER PRIMARY KEY, reason TEXT)"
    )
    cur.execute(
        "CREATE TABLE IF NOT EXISTS escalations (id INTEGER PRIMARY KEY AUTOINCREMENT, reason TEXT,phone TEXT)"
    )


def create_return(order_id: int, reason: str) -> dict:
    """Create a return for a delivered order. The system checks the
    rules itself and returns an error if the return is not allowed."""
    order = get_order_status(order_id)
    if "error" in order:
        return order
    if order["return_check"] != "allowed":
        return {"error": order["return_check"]}

    conn = sqlite3.connect("store.db")
    cur = conn.cursor()
    ensure_tables(cur)
    cur.execute("SELECT 1 FROM returns WHERE order_id = ?", (order_id,))
    if cur.fetchone():
        conn.close()
        return {"error": "A return already exists for this order."}
    cur.execute("INSERT INTO returns VALUES (?, ?)", (order_id, reason))
    conn.commit()
    conn.close()
    return {
        "success": f"Return created for order {order_id}. No email is sent. There are no further instructions."
    }


def escalate_to_human(reason: str) -> dict:
    """Hand the conversation to a human agent. Use this when the
    customer is angry, or when a refund needs human approval."""
    conn = sqlite3.connect("store.db")
    cur = conn.cursor()
    ensure_tables(cur)
    cur.execute("INSERT INTO escalations (reason) VALUES (?)", (reason,))
    escalation_id = cur.lastrowid
    conn.commit()
    conn.close()
    return {
        "success": "A human agent will contact the customer.",
        "escalation_id": escalation_id,
    }


def save_phone(escalation_id, phone):
    conn = sqlite3.connect("store.db")
    conn.execute(
        "UPDATE escalations SET phone = ? WHERE id = ?", (phone, escalation_id)
    )
    conn.commit()
    conn.close()


if __name__ == "__main__":
    print("1001 first try :", create_return(1001, "wrong size"))
    print("1001 again     :", create_return(1001, "wrong size"))
    print("1002 shipped   :", create_return(1002, "changed mind"))
    print("1003 too late  :", create_return(1003, "broken"))
    print("1005 expensive :", create_return(1005, "not needed"))
    print("9999 missing   :", create_return(9999, "test"))
    print("escalate       :", escalate_to_human("customer is angry"))
