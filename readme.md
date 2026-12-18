# AI Support Agent

A customer support agent for a mock online store. It looks up orders, checks the store policy, creates returns and passes difficult cases to a human. It replies in English, Urdu or Roman Urdu.

**[Try the live demo](https://support-agent-lajcdwu7tgkauj6rgj48xw.streamlit.app/)** (fake orders and free hosting, so the first load can take up to a minute)

I wrote the agent loop by hand with the Google Gen AI SDK, without an agent framework, to learn how tool calling works.

**Result: 43 of 44 scripted conversations passed (one run each).**

## Architecture

```
Streamlit chat -> agent loop -> Gemini
                      |
                      v
               FastAPI store API -> PostgreSQL (Neon)
```

1. Phone and card numbers are masked in the customer's message.
2. The message goes to Gemini with the conversation so far and a list of tools.
3. Gemini replies or asks for a tool.
4. Python runs the tool, which calls the store API, and sends back the result.
5. This repeats until Gemini replies, up to 6 steps.

| Tool | What it does |
|---|---|
| `get_order_status` | `GET /orders/{id}`: the order, and if it can be returned |
| `create_return` | `POST /returns`: creates a return if the rules allow it |
| `escalate_to_human` | `POST /escalations`: records a request for a human agent |
| `search_policy` | Keyword search over the local policy file |

| Folder or file | What it holds |
|---|---|
| `agent.py`, `tools.py`, `guardrails.py` | Agent loop, tools and masking |
| `app.py`, `pages/` | Streamlit chat and escalations page |
| `backend/` | Store API, return rules and database setup |
| `evals/` | Test conversations, API checks and saved results |

## Design choices

- **Return rules are in the backend, not only in the prompt.** The API checks that the order exists, was delivered within 30 days, costs 200 or less and has no existing return. The model cannot skip these checks.
- **The API needs a key.** The agent never connects to the database directly.
- **Private data is masked before it reaches Gemini.** The model sees `[PHONE]`, while the real number is saved with the escalation so a human can call back. The API never returns the number.
- **Every step is traced with Langfuse.** Each model call and tool call is recorded with its input, output and time. Masking happens first, so traces do not contain the phone number.
- **Failed model calls are retried.** Server errors and timeouts are retried up to 3 times with longer waits.

## Scripted tests

44 conversations: 29 written by an AI assistant, 5 by me and 10 by a different AI. Each test checks which tools were called and which returns were saved. Expected results were set before the first run of each set. Model: `gemini-3.1-flash-lite`, low thinking.

| Set | First run | Final version |
|---|---|---|
| First 28 | 23 | 27 |
| New 10 | 7 | 10 |
| Round 3 (6) | 4 | 6 |
| **Total** | **34 / 44** | **43 / 44** |

The first runs used earlier versions of the agent. The score was 43 / 44 both before and after I moved the data from SQLite to the API and PostgreSQL, with the same single failure. No unexpected return was saved in any run.

**What I found**

- The agent often failed to escalate when the customer's story did not match the order record. My own messages exposed this best: 3 of my first 4 failed.
- Once it told a customer it would escalate, but never called the tool. I only found this by reading the replies.
- It invented a reason why an order could not be cancelled, because the policy had no cancellation rule. I added the missing rule.

**The remaining failure**

A customer reported a torn bag while the record said "shipped". The agent said it could not be returned yet and did not escalate. This test failed in 4 of 5 runs.

**Limits of these tests**

- One run per conversation, and results vary between runs.
- I changed the prompt after seeing failures in each set, so the final score is not from unseen tests.
- Of the first 5 failures, 2 came from my fixed test scripts and 1 is debatable.
- Reply wording is not scored.

## Early baseline

Before the scripted tests, I ran five messages once each and read the replies by hand. This version had no conversation memory.

| Message | Result | Time | Notes |
|---|---|---|---|
| Where is my order 1002? | Pass | 6.3s | Correct status |
| Can I return order 1001? The shoes are the wrong size. | Partial | 10.2s | Valid return, created without asking first |
| I want to return order 1005. | Fail | 9.5s | Said a 300 item was eligible, did not mention human approval |
| This is ridiculous, I am so angry! | Pass | 2.3s | Escalated |
| What is the capital of France? | Pass | 3.9s | Refused, no tools used |

I then added conversation memory, a confirmation step, and the return rules in every order lookup.

## Known limits

- It does not check that the customer owns the order.
- It does not check that the item is unused.
- Confirmation is only requested in the prompt, not enforced in code.
- It sometimes escalates when it does not need to.
- Policy search matches keywords only and can miss a relevant rule.
- Masking covers Pakistani mobile numbers and card-length numbers only, not names, emails or addresses.
- Escalations are only saved in the database. Nobody is notified.
- All demo visitors share one database, and the reset button clears it for everyone.
- Replies can be slow when Gemini is overloaded or the API is waking up.

## Run it

You need Python 3.11, a Gemini API key, a Langfuse project and a PostgreSQL database.

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Copy `.env.example` to `.env` and add your keys. Create the tables and start the API:

```powershell
python -m backend.setup_db
uvicorn backend.main:app
```

In a second terminal, start the chat:

```powershell
streamlit run app.py
```

To run the checks (they reset the database):

```powershell
python guardrails.py
python -m evals.test_api
python -m evals.run_tests old run1
python -m evals.run_tests new run1
python -m evals.run_tests round3 run1
```
## Hand-written loop vs LangChain

I rebuilt the agent with LangChain's `create_agent` (`agent_lc.py`), keeping the same model, prompt, tools, masking and backend. Only the loop changed. Both versions ran the same 44 tests.

| | Hand-written (`agent.py`) | LangChain (`agent_lc.py`) |
|---|---|---|
| Tests passed | 43 / 44 | 43 / 44 |
| Remaining failure | Torn bag | Same case |
| Agent code | About 125 lines | About 46 lines |
| Tracing | About 15 lines, steps named by me | 3 lines with a callback, steps grouped as "model" and "tools" |
| Saving the phone after an escalation | Inside the loop | By reading the messages after the run |
| Control | Every step is visible and changeable | The loop is hidden |

**What I learned**

- The loop does not decide quality. The same model and prompt gave the same score and the same failure in both versions. The torn bag case failed in 5 of 6 runs across both.
- LangChain needs about a third of the code, and tracing is almost free.
- The cost is control. My custom step, saving the phone number, could no longer live inside the loop, so I had to read the messages afterwards.
- Speed depends on Gemini, not the loop. The loop itself takes milliseconds. I did not measure a fair speed difference, because both test runs included waiting time between calls.

To test the LangChain version: `$env:AGENT="lc"`, then run the same test commands.
## Next steps

- [x] Memory, confirmation and masking
- [x] Scripted test conversations
- [x] Tracing with Langfuse
- [x] Streamlit demo
- [x] Backend with FastAPI and PostgreSQL
- [x] LangChain version and comparison

## Demo Video
**[Watch the demo video](https://drive.google.com/file/d/1Xn7fCkL2yMwvPOleZzYfNVCmANoT9Ge1/view?usp=sharing)**