# SMS provider decision (#74)

Status: proposed, Dec 6, 2026. Owner: Shalom.

## What we need

| Need | Used by |
|---|---|
| **Receive** an SMS sent by a witness without mobile data (`KG <type> <plus code>`) on a number they can text at local rates | #76 SMS fallback |
| **Send** an SMS to a relative, a facility and partner drivers (MTN, Moov, Celtiis) | #75 alerts |
| A webhook to our backend, and a way to test before Dec 18 (feature freeze) | both |

## Options compared

| | Twilio | International aggregators (Plivo, BudgetSMS, BulkGate…) | Africa's Talking | Android gateway with a local SIM (SMSGate, open source) |
|---|---|---|---|---|
| Inbound SMS on a Benin number | **No**: "Two-way SMS supported: No", domestic long code not supported | No public inbound offer for Benin | Benin not confirmed in their country list | **Yes**: any MTN or Moov SIM |
| Outbound price | $0.2985 / SMS | ~€0.04 to €0.11 / SMS depending on network | not published for Benin | local SIM tariff (prepaid SMS bundles) |
| Sender | Alphanumeric ID, **pre-registration ~3 weeks**; numeric sender refused on MTN | Same constraints | n/a | The SIM's own number |
| Webhook | Yes | Yes | Yes | Yes (`sms:received` event, POST to our URL) |
| Cost to start | $27 / month for a number that cannot receive here | prepaid credit | n/a | a spare Android phone + a SIM |
| Limit | | | | ~1,000 SMS / day, one phone = one point of failure |

## Decision

**Use an Android SMS gateway with a local SIM: [SMS Gateway for Android (SMSGate)](https://sms-gate.app/), Apache 2.0.**

- It is the only option that gives a **Benin number witnesses can text** without paying international rates, which #76 depends on.
- It also sends the #75 alerts from the same number at local prices, so a relative sees one familiar Benin number.
- An alphanumeric sender ID cannot be registered before the feature freeze (~3 weeks), so the aggregators bring no advantage for the demo.

How it plugs in:

- The backend talks to an `SmsSender` interface with two implementations: `SmsGateSender` (real) and `FakeSender` (tests, demo replay). An aggregator can be added later without touching #75.
- Inbound: SMSGate posts `sms:received` to `POST /sms/inbound`, signed with a shared secret checked by the backend, then parsed into `POST /reports` (#76).
- Cloud mode (`api.sms-gate.app`) for the hackathon, so the phone does not need a public IP. Self-hosting the relay server is possible later.

## Status on Dec 25, 2026

The code is done and tested: signed inbound webhook, parser (`KG <type> <plus code> <landmark>`), replies capped per sender, relative alerts through `SmsGateSender`. **No gateway phone is connected to the live deployment**, so the deployed API runs with the in-memory fake sender: SMS reports and SMS alerts are not live, and the demo video shows the SMS scene with a mock-up phone labelled "simulated". Connecting a gateway needs only an Android phone with a local SIM and the five variables in [deployment.md](deployment.md); no code change.

## The gateway phone

Planned: Yanis's Samsung Galaxy S10 (dual SIM): his personal SIM stays in slot 1, a dedicated MTN or Moov SIM goes in slot 2, and `KINGUARD_SMSGATE_SIM_NUMBER=2`. Alerts leave from slot 2, and SMS received on slot 1 are dropped by the backend, so personal messages never reach the server.

## After the hackathon

For real scale, the gateway phone is a single point of failure. Next step: a contract with a local aggregator or directly with MTN/Moov (short code, registered sender ID), behind the same `SmsSender` interface.

## Risks

- The phone must stay powered and online: keep it plugged in, on Wi-Fi plus mobile data.
- Operators may throttle bulk sending from a consumer SIM: stay far below 1,000 SMS/day, which the demo does.
- Phone numbers use the 10-digit format since Nov 30, 2024; `backend/app/core/phones.py` already migrates old 8-digit numbers.

## Sources

- Twilio, Benin SMS guidelines: https://www.twilio.com/en-us/guidelines/bj/sms
- Twilio, Benin SMS pricing: https://www.twilio.com/en-us/sms/pricing/bj
- BudgetSMS, Benin: https://www.budgetsms.net/sms-gateway-pricing/bj/benin/
- Plivo, Benin: https://www.plivo.com/sms/pricing/bj/
- Africa's Talking, countries: https://help.africastalking.com/en/articles/2727792-which-countries-are-africa-s-talking-products-in
- SMSGate: https://sms-gate.app/
- Telerivet (paid alternative with the same Android approach): https://telerivet.com/api/webhook
