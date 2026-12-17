import os

import psycopg
from dotenv import load_dotenv
from psycopg.rows import DictRow, dict_row

load_dotenv(override=True)

RETURN_WINDOW_DAYS = 30
HUMAN_APPROVAL_PRICE = 200


def connect():
    return psycopg.Connection[DictRow].connect(
        os.environ["DATABASE_URL"], row_factory=dict_row
    )


def check_return(order):
    if order["status"] != "delivered":
        return "This order has not been delivered yet, so it cannot be returned."
    if order["delivered_days_ago"] > RETURN_WINDOW_DAYS:
        return f"The {RETURN_WINDOW_DAYS}-day return window has passed."
    if order["price"] > HUMAN_APPROVAL_PRICE:
        return "Refunds above 200 need human approval. Escalate to a human."
    return "allowed"


def get_order(order_id):
    with connect() as conn:
        order = conn.execute(
            """
            SELECT o.id AS order_id, c.name AS customer, p.name AS item,
                   o.price::float AS price, o.status,
                   CURRENT_DATE - o.delivered_on AS delivered_days_ago
            FROM orders o
            JOIN customers c ON c.id = o.customer_id
            JOIN products p ON p.id = o.product_id
            WHERE o.id = %s
            """,
            (order_id,),
        ).fetchone()
    if order is None:
        return None
    order["return_check"] = check_return(order)
    return order


def add_return(order_id, reason):
    """Save a return. Gives False if one already exists."""
    with connect() as conn:
        row = conn.execute(
            """
            INSERT INTO returns (order_id, reason) VALUES (%s, %s)
            ON CONFLICT (order_id) DO NOTHING
            RETURNING order_id
            """,
            (order_id, reason),
        ).fetchone()
    return row is not None


def list_returns():
    with connect() as conn:
        return conn.execute(
            "SELECT order_id, reason FROM returns ORDER BY order_id"
        ).fetchall()


def add_escalation(reason, phone):
    with connect() as conn:
        row = conn.execute(
            "INSERT INTO escalations (reason, phone) VALUES (%s, %s) RETURNING id",
            (reason, phone),
        ).fetchone()
    if row is None:
        raise RuntimeError("The escalation was not saved.")
    return row["id"]


def list_escalations():
    with connect() as conn:
        return conn.execute("""
            SELECT id, reason, phone IS NOT NULL AS phone_saved
            FROM escalations ORDER BY id DESC
            """).fetchall()


def set_phone(escalation_id, phone):
    with connect() as conn:
        conn.execute(
            "UPDATE escalations SET phone = %s WHERE id = %s", (phone, escalation_id)
        )
