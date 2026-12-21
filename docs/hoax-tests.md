# Hoax tests (#72)

Can one person make the server confirm an emergency that does not exist? Each line below is an attack, or an honest case that must keep working, played on the real API with an in-memory store. Measured on Dec 20, 2026, on the code before and after #72; places and addresses are synthetic.

**One person never got an incident confirmed in any of the ten attacks they can run alone. Before #72, four of them worked.**

"Opened" is the number of dots that appear on the dispatcher's map. "Confirmed" is what the server confirms by itself, without the dispatcher.

| One person attacks | Reports sent | Opened, before → after | Confirmed, before → after |
|---|---|---|---|
| One phone, 100 reports of the same crash | 100 | 1 → 1 | 0 → 0 |
| One laptop, 30 private windows | 30 | 1 → 1 | **1 → 0** |
| The app and the browser of one phone | 2 | 1 → 1 | **1 → 0** |
| Two phones of the same person (one account), two networks | 2 | 1 → 1 | **1 → 0** |
| One browser, Wi-Fi then mobile data | 2 | 1 → 1 | 0 → 0 |
| 30 private windows, each with a forged `X-Forwarded-For` (`KINGUARD_PROXY_HOPS=1`) | 30 | 1 → 1 | **1 → 0** |
| One phone, 20 different places | 20 | **20 → 3** | 0 → 0 |
| One laptop, 120 windows, 120 places | 120 | **120 → 30** | 0 → 0 |
| Two reports 1.7 km apart, one claiming an accuracy of 100 km | 2 | 2 → 2 | 0 → 0 |
| After a real witness, one phone repeats a wrong place 140 m away, 19 times | 20 | 1 → 1 | real incident, moved by **133 m → 70 m** |

| Two people conspire | Reports sent | Confirmed, before → after |
|---|---|---|
| Two phones, two accounts, two networks, three hoaxes, each dismissed by the dispatcher | 6 | **3 → 1**: the first hoax works, the next two do not |

| What must keep working | Confirmed, before → after |
|---|---|
| Two web witnesses on two networks | 1 → 1 |
| Two paired phones (two accounts) on one Wi-Fi | 1 → 1 |
| A partner driver alone | 1 → 1 |
| A witness behind the same carrier address as a spammer | 1 → 1 |
| **Two web witnesses on one Wi-Fi** | **1 → 0**: the price, see below |

Run it again: `cd backend && uv run python scripts/hoax_bench.py`. The same scenarios are tests on both stores (`tests/hoax/`).

## The rules behind the numbers

1. **People are counted, not senders.** Phones paired on one account are one witness, except the phones the team vouched for (partner drivers, responders: a fleet shares one account). Web reports from one network are one witness, and add nothing to a paired phone on that network.
2. **Hoaxes cost weight.** When the dispatcher dismisses an incident *as a hoax*, each sender who reported it weighs half as much for 30 days, per hoax. A partner phone stops confirming alone after two. "Duplicate or honest mistake" costs nothing.
3. **One position per witness,** the most precise: repeating a report elsewhere moves nothing.
4. **Few new incidents per sender:** 3 per 10 minutes, and 30 per IP address for senders without a paired phone. Joining an incident that others reported is never refused for this.
5. **A paired phone answers for itself:** the per-IP limit does not apply to it, so a spammer on the same carrier address cannot silence it.

## What it does not stop

- **Two real web witnesses behind one connection count as one.** Mobile carriers put many phones behind one address, so this can happen at a real crash. The dispatcher sees both reports at once and confirms with one click; a third person, a paired phone on another network or a partner driver confirms too. Paired phones do not have this limit.
- **One person with two internet connections** (two SIM cards, or Wi-Fi on a laptop and mobile data on a phone) and two browsers can still confirm one incident. It takes two devices, and works until the dispatcher dismisses it.
- **The web and an SMS from one phone** count as two: an SMS says nothing about the sender's network. The number is known to the gateway, and repeated hoaxes lose weight like any other.
- **A browser's strikes disappear with a new private window.** Rule 1 is what holds there, not rule 2.
- A partner phone confirms alone: stealing or lending one is enough for a first hoax.
- The dispatcher stays the last word. A `confirmed` incident is better supported, not proven.

## Playing the demo from one connection

Two browsers on the same Wi-Fi no longer confirm an incident. To film or replay it: put one phone on mobile data, or use two paired phones, or set `KINGUARD_FUSION_ONE_WITNESS_PER_NETWORK=false` on the demo server. A server on `localhost` or a private network is not concerned: such addresses say nothing about the sender and are ignored.
