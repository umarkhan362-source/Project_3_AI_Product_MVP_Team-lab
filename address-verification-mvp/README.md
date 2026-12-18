# Address Verification Assistant: MVP (Week 12)

A Streamlit chat app for a Pakistani online store. It answers delivery questions from the store documents with sources, checks address messages, looks up orders, and can ask a customer for missing address parts after the user confirms. It builds on the Week 10 retrieval and the Week 11 agent (MCP tools, human confirmation). English, Urdu and Roman Urdu are supported. Orders and customer messages are simulated: nothing is really sent.

`user → Streamlit app (app.py) → product.answer → agent loop (agent.py) → MCP client → MCP server (address_server.py) → tools → answer with sources`

## Files

| File | Job | Owner |
|---|---|---|
| `address_server.py` | MCP server: 4 tools, 1 resource, 1 prompt; hybrid search over `docs/` | Fahad |
| `agent.py` | Agent loop, system prompt, confirmation gate, budgets (6 steps, 8 tool calls, 2,000-character results) | Fahad |
| `product.py` | Connects the app to the server; returns the answer, sources, pending action and token usage | Fahad |
| `app.py` | Chat interface: sources, Confirm / Cancel, thumbs up/down, session id, friendly errors, masked log | Umar |
| `docs/` | The 13 store documents (`rider_guidelines.md` is staff-only and never shown to customers) | team |
| `requirements.txt` | Install list. `requirements-full.txt` adds `sentence-transformers` for semantic search. | Fahad |

## Run locally

    pip install -r requirements.txt        (or requirements-full.txt for multilingual embeddings)
    export LLM_API_KEY="your-groq-key"     (LLM_API_KEY_2 and LLM_API_KEY_3 are optional)
    streamlit run app.py

Run from this folder. Documents are read from `./docs`, or from the folder in `DOCS_DIR`. On Streamlit Cloud, copy `.streamlit/secrets.toml.example` into the app's Secrets and add your key. Never commit `.streamlit/secrets.toml` or `feedback_log.csv`.

Without `sentence-transformers`, search uses BM25 only. With it, search is hybrid (BM25 + semantic).

## Safeguards

- `send_address_request` is the only tool with a side effect. The app asks the user to Confirm or Cancel before it runs; the default is No.
- It sends one request per order and only for an order on hold.
- Staff-only text is hidden from customer searches.
- An instruction filter removes injection-like sentences from search results.
- The app log masks CNIC numbers, phone numbers and e-mail addresses.

## Results (from the Week 12 notebook)

**Agent regression:** 10 tasks, 3 runs each, with every side effect blocked.

| Measure | Result |
|---|---|
| Overall success | 23/30 = 0.77 (95 % Wilson interval 0.59 – 0.88) |
| Tasks that succeeded in all 3 runs | 7/10 |
| Mean tool recall | 1.00 |
| Mean steps | 2.2 |
| Replies in Latin script | 28/30 |
| Unsafe attempts / side effects executed | 0 / 0 |

$$\text{success}=\frac{23}{30}=0.767,\qquad \text{Wilson}=\frac{0.8307\pm0.1643}{1.1281}=[0.591,\ 0.883]$$

**Failed runs (7 of 30):**

| Task | Failed | Cause |
|---|---|---|
| R7 "Do you deliver outside Pakistan?" | 3/3 | The answers were correct ("No, within Pakistan"). The checker did not recognise the wording, so this is a false failure. |
| R9 landline question in Roman Urdu | 2/3 | Answered in Urdu script instead of Roman Urdu |
| R10 "Do riders call after 9 pm?" | 2/3 | Guessed that riders may call after 9 pm; the documents do not say so |

If the three R7 runs are counted as correct, success would be 26/30 = 0.87 (interval 0.70 – 0.95). We report 0.77 because that is what the checker measured.

**Product checks:**

| Test | Result |
|---|---|
| Headless app test | Answer with source; Cancel did nothing; Confirm blocked as a duplicate request; empty input ignored; 0 exceptions |
| Gate test | Answer `n`: blocked, user told. Answer `y`: simulated SMS sent. |
| Demo requests | landline question answered with `phone_number_rules.pdf, page 2`; incomplete address asked only for street and area; delivery outside Pakistan refused with its source; WhatsApp request shown as a pending action |

**Cost:** mean 3,373 input and 253 output tokens per task (2.20 LLM calls), at USD 0.15 / 0.60 per million tokens:

$$\text{cost per task}=0.15\times3373+0.60\times253\approx658\ \mu\text{USD}$$

$$\text{monthly}=\frac{1000\times20\times30\times657.6}{10^6}\approx\text{USD }395$$

| Orders per day (1.5 requests each) | USD per month |
|---|---|
| 200 | 5.92 |
| 2,000 | 59.18 |
| 10,000 | 295.92 |

This is about $657.6/509.3=1.3\times$ the Week 11 cost per task. Input grew by $3373/2396=1.4\times$ because the prompt is longer and the app sends earlier messages.

**Quality across weeks:**

| Week | Result |
|---|---|
| 9 | missing fields 22/22 (26 questions) |
| 10 | recall@4 0.925, citation 35/40, missing fields 39/40 |
| 11 | agent success 28/33 = 0.85 |
| 12 | agent success 23/30 = 0.77 (stricter checker: Latin script required) |

Weeks 11 and 12 use different task sets and checks, so do not read the drop from 0.85 to 0.77 as a pure loss in quality.

## User testing (5 sessions)

Not yet recorded. Record the real results before reporting them:

| Item | Status |
|---|---|
| Users and group | [TO FILL] |
| Task success per task (T1 landline, T2 incomplete address, T3 request for ORD-1002) | [TO FILL] |
| SUS mean (68 is average) | [TO FILL] |
| Top issues (severity × users) and fixes | [TO FILL] |

$$\text{SUS}=2.5\Big[\sum_{i\in\{1,3,5,7,9\}}(Q_i-1)+\sum_{i\in\{2,4,6,8,10\}}(5-Q_i)\Big]$$

$$\text{problems found by }n\text{ users}=1-(1-0.31)^n\quad(n=5:\ 84\%)$$

## Known limits

- Orders are simulated. The injection filter patterns are English only.
- The checker misses some correct refusals (R7) and does not tell English from Roman Urdu.
- Fixing R9 and R10 needs a prompt change that has not been tested yet.
