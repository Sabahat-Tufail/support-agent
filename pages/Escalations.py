import streamlit as st

from tools import list_escalations, list_returns

st.title("Escalations")
st.caption("Cases the agent passed to a human.")

escalations = list_escalations()
returns = list_returns()
if isinstance(escalations, dict) or isinstance(returns, dict):
    st.error("The store system is not available right now.")
    st.stop()

st.metric("Total escalations", len(escalations))
st.table(
    [
        {
            "Case": e["id"],
            "Reason": e["reason"],
            "Phone": "Saved" if e["phone_saved"] else "Not given",
        }
        for e in escalations
    ]
)

st.subheader("Returns created")
st.table([{"Order": r["order_id"], "Reason": r["reason"]} for r in returns])
