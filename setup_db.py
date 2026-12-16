import sqlite3

conn = sqlite3.connect("store.db")
cur = conn.cursor()

cur.execute("DROP TABLE IF EXISTS orders")
cur.execute("DROP TABLE IF EXISTS returns")
cur.execute("DROP TABLE IF EXISTS escalations")
cur.execute("""
    CREATE TABLE orders (
        order_id INTEGER PRIMARY KEY,
        customer TEXT,
        item TEXT,
        price REAL,
        status TEXT,
        delivered_days_ago INTEGER
    )
    """)

orders = [
    (1001, "Ayesha", "Running shoes", 60.0, "delivered", 5),
    (1002, "Bilal", "Laptop bag", 45.0, "shipped", None),
    (1003, "Sara", "Headphones", 250.0, "delivered", 40),
    (1004, "Usman", "Water bottle", 12.0, "processing", None),
    (1005, "Hina", "Tablet", 300.0, "delivered", 3),
]
cur.executemany("INSERT INTO orders VALUES (?, ?, ?, ?, ?, ?)", orders)

conn.commit()
conn.close()
print("Database created with", len(orders), "orders")
