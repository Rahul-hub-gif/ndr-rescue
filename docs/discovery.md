# Discovery note

## Users
- **Customer:** missed a COD delivery; may write in English, Hinglish, Hindi or Tamil.
- **NDR desk:** 40 people who handle exceptions.
- **Head of last-mile operations:** cares about RTO rate and cost.
- **Brands:** pay INR 150 to 200 per return and allow no unapproved promises.

## Today
The desk calls customers from a spreadsheet and reaches about 35%, often after the parcel is already marked for return.

## Success metrics (4 weeks)
| Metric | Target |
|---|---|
| RTO rate on pilot brands | 31% to below 24% |
| Re-attempt success | above 70% |
| Median time to resolve | under 2 hours |
| First message | within 30 minutes of the failed attempt |
| Cost per rescued shipment | about INR 10 or less |

Week 1: reply rate, wrong-action rate, handoff rate, write failures, and whether booked re-attempts are actually delivered (compared with the manual desk).

The console's "rescued %" counts confirmed re-attempts, address fixes and prepaid switches. It does not prove delivery.

## Scope
Chat outreach, new slot, address correction, prepaid switch, RTO confirmation, opt-out, one reminder, ops takeover.

## Not in scope
Voice calls, real WhatsApp, refunds or discounts, per-brand settings.

## Risks
| Risk | Response |
|---|---|
| Lost response causes a double booking | Same idempotency key on retry |
| Customer is misunderstood | Confirm before writing; ops takeover |
| TMS outage | Retries with backoff; never report success without it |
| Personal data exposure | Name and address filtered before Gemini calls (pattern-based, not a guarantee); phones masked in chats; opt-outs stored as keyed hashes |
| Sandbox behaves differently from assumptions | Smoke script once a key is available |
| Free hosting loses data | Move to paid hosting with a disk before a pilot |

## Open questions
- Does an address update schedule a re-attempt automatically?
- How should a changed slot be handled after booking?
