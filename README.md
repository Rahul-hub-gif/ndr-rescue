# NDR Rescue

A chat agent that helps recover failed cash-on-delivery shipments: it asks the customer what went wrong, confirms the fix and writes it to the TMS.

**Live:** https://ndr-rescue-9wrq.onrender.com/ops (free hosting: the first load can take a minute)

**Test login:** any username, password: `2dfd5ad054d3f369637048abe1e563b0`

## Run it locally
```
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m pytest
set -a; source .env; set +a      # copy .env.example to .env first
uvicorn app.main:create_app --factory
```

## Test hooks (`EVAL_HOOKS=1`)
- `POST /api/eval/conversations` with `{"awb", "tms_api_key"}`
- `POST /api/eval/conversations/{id}/messages` with `{"text"}`

## Feature status
| Feature | Status |
|---|---|
| TMS client: retries, rate limit, pagination, idempotency | Built; failure cases tested against a fake TMS, re-attempt verified on the sandbox |
| Agent in English, Hinglish, Hindi, Tamil | Gemini first, rule backup |
| Confirmation, pincode check, reminder, refusal, abuse, STOP | Built |
| Ops console, takeover, metrics, timeline | Built |
| AI fallback | Gemini reads messages first and classifies them; code still decides and confirms. Rules are the backup |
| PII | Messages that look like they hold an address or name are not sent to the AI; long numbers are masked; the customer's own name and address are removed before AI calls, and phone numbers are masked in stored chats. This is pattern-based, not a guarantee |
| Per-brand tone, allowed actions, languages (`app/brands.json`) | Built |
| Voice calls | Not built |

**Sandbox check (27 Dec):** reading NDRs, shipments and pincodes works, and the deployed app booked a re-attempt end to end. Address change, prepaid (PREPAID_PENDING), RTO and opt-out were also verified on the live app. After an address change the agent asks for a delivery slot and books it.

## Evaluation
`python -m eval.run sample_conversations.jsonl` scored 300/300. This overstates real accuracy: the samples are templated and the rules were written after reading them. Before the AI fallback, phrasings such as "send it after 2 days" or Tamil in Latin letters were not understood. The 300 samples were scored with rules only.

The demo uses Gemini's free tier. Paid LLM cost per rescued shipment has not been measured. Staff and paid-hosting costs are not included.

## AI usage log
- Claude (Anthropic) wrote the application code, tests and these documents.
- Rahul set up the environment, ran the tests, pushed to GitHub and deployed on Render, with Claude's step-by-step guidance.
