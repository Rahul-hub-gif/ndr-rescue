# Architecture

```mermaid
flowchart LR
  TMS -->|poll| Service
  Customer[Web chat] <--> Service
  Service --> Agent
  Agent -->|filtered text| Gemini
  Service -->|idempotent writes| TMS
  Ops[Ops console] <--> Service
  Service --> DB[(SQLite)]
```

| File | Role |
|---|---|
| `app/tms.py` | TMS client and write store |
| `app/agent.py` | Conversation state machine |
| `app/service.py` | Saving, reminders, takeover, metrics |
| `app/main.py` | HTTP routes |

## Data model
- `conversations`: shipment, encrypted TMS key, agent state, status, outcome, takeover, times
- `timeline`: every message, write, failure and takeover
- `optouts`: keyed hash of opted-out phone numbers
- `writes`: idempotency key, status and response of each TMS write

## Trade-offs
- **LLM first, rules as backup:** safety checks run first; the LLM only classifies; it cannot write to the TMS or compose replies. If it fails, the rules carry on. PII filtering is pattern-based.
- **SQLite, one process:** simple; the rate limiter works only with a single instance.
- **One write of each kind per NDR:** prevents double booking; a customer who changes their mind needs ops.
- **Polling only:** no webhook receiver yet.
- **Free hosting:** sleeps when idle and loses the database on restart. Not suitable for production.
- **Customer chat:** protected only by a hard-to-guess link.
