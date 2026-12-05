# Evaluation data

## `scenarios/` (#8)

Synthetic scam conversations for the demo replay (#17), the evaluation (#26), the drills
(#33) and the video. **All data is fake**: fictional operator *DemoPay*, numbers of the
form `+229 01 9x 00 00 xx`, `.example` domains, a public EIP-55 test-vector wallet. No real
brand, person or message.

| File | What | Ends with |
|---|---|---|
| `task_scam.{fr,en}.json` | **Hero.** SMS recruitment → WhatsApp coach → small real payout → Telegram group → isolation → "last chance" → unlock fee | the victim opening DemoPay (`demo_end`, payment guard #48) |
| `send_it_back.{fr,en}.json` | Fake deposit SMS from an ordinary number → "I sent it by mistake, send it back" (fast path) | a second number to pay |
| `investment_group.{fr,en}.json` | Friend's referral → group with fake profits → USDT deposit → blocked withdrawal "fee" | wallet + threat |
| `benign.{fr,en}.json` | 5 normal conversations about money (taxi, shop, savings group, shared bill, delivery) | measures false alerts |

One JSON item per message:

```json
{
  "minute": 30,                          // since the first message
  "channel": "whatsapp_notification",    // as the Android app sends it
  "sender": {"name": null, "number": "+229 01 96 00 00 11"},
  "conversation": "wa:coach",            // same value = same chat
  "group_title": null,
  "text": "…",
  "expected_stage": "trust",             // ground truth for the reader (#10, #26)
  "expected_signals": [],
  "links_by": ["phone"]                  // why the engine must attach it to the case
}
```

FR and EN versions have the same items, stages and links; only `text` differs.

## Checks

`backend/tests/eval/test_scenarios.py` runs every scenario through the real extractor and
case engine (the expected labels play the LLM) and checks: one case per scam, every
`links_by` reason found, an alert at or before the first money request, the trusted person
alerted by the end, no warning on the benign conversations, and fake data only.

Engine behavior on the French versions (Dec 5):

| Scenario | User warned at message | Trusted person at message | First money request |
|---|---|---|---|
| Task scam (8 messages) | 2 | 7 | 8 |
| Send it back (3) | 2 | 2 | 2 |
| Investment group (5) | 4 | 4 | 4 |
| Benign (5 conversations) | never (max: `watch`) | never | — |

These use ground-truth labels, so they measure the deterministic engine, not the LLM.
The real metric with the reader in the loop is #26.
