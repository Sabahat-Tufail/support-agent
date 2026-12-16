# AI Support Agent

A customer support agent for a mock online store. It looks up orders, checks the return policy, creates returns and passes difficult cases to a human.

I wrote the agent loop by hand with the Google Gen AI SDK, without an agent framework, to learn how tool calling works.

**Status: in progress.** All customers and orders are fake.

## How it works

1. The customer's message goes to Gemini with a list of tools.
2. Gemini replies or asks for a tool.
3. Python runs the tool and sends back the result.
4. This repeats until Gemini replies, up to 6 steps.

| Tool | What it does |
|---|---|
| `get_order_status` | Looks up an order in SQLite |
| `search_policy` | Keyword search over the store policy |
| `create_return` | Creates a return if the rules allow it |
| `escalate_to_human` | Records a request for a human agent |

## Design choices

- **Return rules are in code, not only in the prompt.** `create_return` checks that the order exists, was delivered within 30 days, costs 200 or less and has no existing return. The model cannot skip these checks.
- **Failed calls are retried.** Server errors and timeouts are retried up to 3 times with longer waits.

## Baseline results

Five messages, one run each, read by hand. Model: `gemini-3.1-flash-lite`, low thinking. No conversation memory.

| Message | Result | Time | Notes |
|---|---|---|---|
| Where is my order 1002? | Pass | 6.3s | Correct status |
| Can I return order 1001? The shoes are the wrong size. | Partial | 10.2s | Valid return, created without asking first |
| I want to return order 1005. | Fail | 9.5s | Said a 300 item was eligible, did not mention human approval |
| This is ridiculous, I am so angry! | Pass | 2.3s | Escalated |
| What is the capital of France? | Pass | 3.9s | Refused, no tools used |

This is a small check, not a full evaluation.

## After the first fixes

Changes: conversation memory, asking for confirmation, and return rules included in every order lookup. Same model, one run each.

| Conversation | Before | After |
|---|---|---|
| Return 1001, customer says yes | Created without asking | Asked first, then created |
| Return 1001, customer says no | Not tested | No return created |
| Return 1005 (price 300) | Said it was eligible | Explained approval is needed and escalated |

The first conversation ran before the order lookup change. The other baseline messages have not been rerun yet. Gemini was sometimes overloaded, and retries made one reply take about 60 seconds.

## Known limits

- Policy search matches keywords only. It missed the rule about refunds above 200.
- It does not check that the customer owns the order.
- It does not check that the item is unused.
- Confirmation is only requested in the prompt, not enforced in code
- Escalations are only saved in the database. Nobody is notified.

## Run it

You need Python 3.11 and a Gemini API key.

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Create a `.env` file:

```
GEMINI_API_KEY=your_key_here
```

Then run:

```powershell
python setup_db.py
python agent.py
```

## Next steps

- [ ] Conversation memory
- [ ] Ask before creating a return
- [ ] Better policy search
- [ ] 20 to 30 scripted test conversations
- [ ] Streamlit demo

