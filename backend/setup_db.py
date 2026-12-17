import os

import psycopg
from dotenv import load_dotenv

load_dotenv(override=True)

TABLES = """
DROP TABLE IF EXISTS returns, escalations, orders, products, customers;

CREATE TABLE customers (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL
);
CREATE TABLE products (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL
);
CREATE TABLE orders (
    id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customers(id),
    product_id INTEGER NOT NULL REFERENCES products(id),
    price NUMERIC(10, 2) NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('processing', 'shipped', 'delivered')),
    delivered_on DATE
);
CREATE TABLE returns (
    order_id INTEGER PRIMARY KEY REFERENCES orders(id),
    reason TEXT NOT NULL,
    created_at TIMESTAMPTZ DEFAULT now()
);
CREATE TABLE escalations (
    id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    reason TEXT NOT NULL,
    phone TEXT,
    created_at TIMESTAMPTZ DEFAULT now()
);
"""

CUSTOMERS = [(1, "Ayesha"), (2, "Bilal"), (3, "Sara"), (4, "Usman"), (5, "Hina")]
PRODUCTS = [
    (1, "Running shoes"),
    (2, "Laptop bag"),
    (3, "Headphones"),
    (4, "Water bottle"),
    (5, "Tablet"),
]
# order id, customer, product, price, status, delivered how many days ago
ORDERS = [
    (1001, 1, 1, 60, "delivered", 5),
    (1002, 2, 2, 45, "shipped", None),
    (1003, 3, 3, 250, "delivered", 40),
    (1004, 4, 4, 12, "processing", None),
    (1005, 5, 5, 300, "delivered", 3),
]


def reset_database():
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        conn.execute(TABLES)
        with conn.cursor() as cur:
            cur.executemany("INSERT INTO customers VALUES (%s, %s)", CUSTOMERS)
            cur.executemany("INSERT INTO products VALUES (%s, %s)", PRODUCTS)
            cur.executemany(
                "INSERT INTO orders VALUES (%s, %s, %s, %s, %s, CURRENT_DATE - %s::int)",
                ORDERS,
            )


if __name__ == "__main__":
    reset_database()
    print("Database created with", len(ORDERS), "orders")
