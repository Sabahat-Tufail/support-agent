import streamlit as st
from google.genai import errors

from agent import langfuse, run_agent

st.set_page_config(page_title="AI Support Agent", page_icon="🛍️")
st.title("🛍️ AI Support Agent")
st.caption("Demo store with fake orders. Try order 1001, 1002, 1003, 1004 or 1005.")

if "messages" not in st.session_state:
    st.session_state.messages = []  # what the page shows
    st.session_state.history = []  # what Gemini remembers
    st.session_state.session = {}  # chat id and phone number

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.write(message["text"])

question = st.chat_input("Ask about an order or a return")
if question:
    st.session_state.messages.append({"role": "user", "text": question})
    with st.chat_message("user"):
        st.write(question)

    with st.chat_message("assistant"):
        with st.spinner("Checking..."):
            try:
                reply, st.session_state.history = run_agent(
                    question, st.session_state.history, st.session_state.session
                )
            except (RuntimeError, errors.APIError):
                reply = "Sorry, our system is busy. Please try again in a few minutes."
        reply = reply.replace("$", "\\$")
        st.write(reply)

    st.session_state.messages.append({"role": "assistant", "text": reply})
    langfuse.flush()
