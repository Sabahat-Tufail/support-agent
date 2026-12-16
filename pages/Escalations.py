import sqlite3

import streamlit as st

from tools import ensure_tables

st.title("Escalations")
st.caption("Cases the agent passed to a human.")

conn = sqlite3.connect("store.db")
cur = conn.cursor()
ensure_tables(cur)
rows = cur.execute(
    "SELECT id, reason, phone FROM escalations ORDER BY id DESC"
).fetchall()
conn.close()

st.metric("Total escalations", len(rows))
st.table(
    [
        {"Case": i, "Reason": reason, "Phone": "Saved" if phone else "Not given"}
        for i, reason, phone in rows
    ]
)
