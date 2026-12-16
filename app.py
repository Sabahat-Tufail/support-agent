import os
import runpy

import streamlit as st
from google.genai import errors

from agent import langfuse, run_agent

MAX_MESSAGES = 15


def tool_steps(contents):
    """Pull the tool calls and their results out of the new history."""
    calls, results = [], []
    for content in contents:
        for part in content.parts or []:
            if part.function_call:
                calls.append(part.function_call)
            if part.function_response:
                results.append((part.function_response.response or {}).get("result"))
    return [
        {"tool": c.name, "input": dict(c.args or {}), "result": r}
        for c, r in zip(calls, results)
    ]


def show_steps(steps):
    if steps:
        with st.expander(f"What the agent did ({len(steps)} steps)"):
            for step in steps:
                st.markdown(f"**{step['tool']}**")
                st.json({"input": step["input"], "result": step["result"]})


st.set_page_config(page_title="AI Support Agent", page_icon="🛍️")
st.title("🛍️ AI Support Agent")
st.caption("Demo store with fake orders. Try order 1001, 1002, 1003, 1004 or 1005.")

# Create the database the first time the app runs
if not os.path.exists("store.db"):
    runpy.run_path("setup_db.py")

if st.sidebar.button("Reset demo"):
    runpy.run_path("setup_db.py")
    st.session_state.clear()
    st.rerun()

if "messages" not in st.session_state:
    st.session_state.messages = []  # what the page shows
    st.session_state.history = []  # what Gemini remembers
    st.session_state.session = {}  # chat id and phone number

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.write(message["text"])
        show_steps(message.get("steps"))

sent = sum(m["role"] == "user" for m in st.session_state.messages)
limit_reached = sent >= MAX_MESSAGES
if limit_reached:
    st.info("You have reached the demo limit. Click 'Reset demo' to start again.")

question = st.chat_input("Ask about an order or a return", disabled=limit_reached)
if question:
    st.session_state.messages.append({"role": "user", "text": question})
    with st.chat_message("user"):
        st.write(question)

    steps = []
    with st.chat_message("assistant"):
        with st.spinner("Checking..."):
            try:
                old_length = len(st.session_state.history)
                reply, st.session_state.history = run_agent(
                    question, st.session_state.history, st.session_state.session
                )
                steps = tool_steps(st.session_state.history[old_length:])
            except (RuntimeError, errors.APIError):
                reply = "Sorry, our system is busy. Please try again in a few minutes."
        reply = reply.replace("$", "\\$")
        st.write(reply)
        show_steps(steps)

    st.session_state.messages.append(
        {"role": "assistant", "text": reply, "steps": steps}
    )
    langfuse.flush()
