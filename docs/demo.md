# Demo scenarios

Three synthetic scenes around Cotonou, played against the API by one command. They feed the live demo, the video and the evaluation ([evaluation.md](evaluation.md)). Code: [`backend/demo/`](../backend/demo/), checked by `backend/tests/demo/` on every test run.

Everything is invented: people, phones, reports. The four ambulances are **simulated** and parked near real hospitals so the map reads true; KinGuard is not connected to any SAMU fleet.

## The scenes

| Scene | What happens | What it proves |
|---|---|---|
| `crossroads` | Moto crash at Étoile Rouge. Witness 1 (browser), witness 2 (browser, 20 s later, network position, reports "injury"), a partner driver (40 s). A second crash at Vèdoko, 3 km away, from another browser. The dispatcher assigns the nearest ambulance, sends the pre-alert link, follows en route → arrived. | Grey at the first report, **red at the second independent witness**. Compatible types fuse (crash + injury). A crash 3 km away stays separate. The nearest unit is CNHU. |
| `childbirth` | A woman in labour taps SOS on her phone; GPS is weak, she picks her saved place "Home" in Fidjrossè. The dispatcher calls back, confirms, assigns, sends the pre-alert sheet to the maternity. | One sender never confirms alone, not even the victim. The dispatcher sees the position comes from a saved place. With `--relative-phone`, the relative receives the SMS with the signed link. |
| `hoax` | One browser sends the same fire three times at Dantokpa. The dispatcher dismisses it. | Three reports from one sender stay **one witness**: never confirmed. |

The replay checks every step: the expected state, the number of witnesses, and that reports land in the incident the scene names (no unexpected merge, no split). A difference stops the run, so the demo never shows something the tests have not checked.

## Run it

```bash
cd backend
export KINGUARD_ADMIN_TOKEN=...     # the API's admin token, never on the command line
uv run python -m demo.replay --api http://localhost:8000 --all --speed 0       # instant check
uv run python -m demo.replay --api http://localhost:8000 --scenario crossroads # real time
```

| Option | Use |
|---|---|
| `--scenario NAME` (repeatable), `--all` | Which scenes to play |
| `--speed` | `1` real time (filming), `0.5` twice as fast, `0` no waiting (checks) |
| `--relative-phone +229…` | Send the relative alert to this number. **Only a team member who agreed.** Needs the SMS gateway configured on the API ([sms-provider.md](sms-provider.md)) and `KINGUARD_PUBLIC_WEB_URL` |
| `--web https://…` | Print the pre-alert links as full URLs to open on a phone |

The replay pairs its own phones and dispatcher console (admin routes), parks the four units, and draws new browser ids on every run, so it can be replayed on the same database. On the in-memory store a restart gives a clean board.

**One network, one witness.** Web reports from one public address count as one witness (anti-hoax, [hoax-tests.md](hoax-tests.md)). Against the deployed API, every browser of the replay comes from your laptop's address, so `crossroads` stops at its second witness ("expected 'confirmed', got 'reported'"). Run the replay against a local API (`localhost` or a private network, where addresses are ignored), or set `KINGUARD_FUSION_ONE_WITNESS_PER_NETWORK=false` on the server for the take. With real phones on the PWA, put the second one on mobile data, or use the Android app.

## Filming checklist

1. Restart the API (memory store) or use a fresh database so the board is empty.
2. Open the dispatch map on the laptop, signed in with a dispatcher console, and the PWA on a phone.
3. Run `--scenario crossroads --speed 1` and film the map: grey dot, red at 20 s, the ambulance assigned at 55 s.
4. Open the printed pre-alert link on a phone: that is what the facility sees.
5. Run `hoax` to show the dot that never turns red.
