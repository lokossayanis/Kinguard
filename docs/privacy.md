# Privacy and the APDP declaration (#73)

What KinGuard keeps, for how long, and what is missing before a real service opens in Benin. The public version is the page `/privacy` of the web app (FR/EN), which is also the privacy policy URL for Google Play.

> Not legal advice. Article numbers are those of Benin's digital code, [law n° 2017-20](https://sgg.gouv.bj/doc/loi-2017-20/download) (read in [this copy](https://database.cyberpolicyportal.org/api/files/1663679910216euq2m15qn6f.pdf) of the text). The amending law n° 2020-35 changed [articles 121, 125 and 464](https://www.village-justice.com/articles/overview-the-digital-code-amendment-act-benin-republic,38850.html), none of those used here. Have a lawyer or the APDP confirm before filing.

## What we keep

| Data | Where it comes from | Kept | Who sees it |
|---|---|---|---|
| Report: type, position, accuracy, source, time, landmark, saved-place label, "I need help" | the person, at alert time | **30 days** | dispatcher; facility and relative by a signed 72 h link |
| Position updates of a victim | their phone, while the incident is open | **30 days** | dispatcher, signed link |
| Sender key: device id, or a keyed hash of the browser id or phone number | each report | 30 days | nobody (counts distinct witnesses) |
| Incident: type, state, time of each step | the server | kept, for the delays | dispatcher, fleet view (no position) |
| Place of an incident | computed from the reports | exact for 30 days, then **within about 1 km** | dispatcher |
| Who confirmed, assigned or closed (device id) | the consoles | 30 days | nobody (audit) |
| Account name, relative's name and number, country, language | pairing and settings | until deletion is asked | the relative's number: SMS gateway |
| Trained responder: name, number, usual place, on duty or not | the volunteer, registered by the team with their agreement | until deletion is asked | dispatcher (never the number); SMS gateway (the number) |
| Responder alert: who was asked for which incident, distance, answer | the server and their SMS | **30 days** | dispatcher |
| Phone model, Android version, app version | pairing | until deletion is asked | nobody |
| Pairing code | admin | 10 minutes, deleted at the next purge | the tester |
| Saved places | typed in the app | **on the phone only** | nobody, except the one chosen in a report |
| IP address | every request | in memory for 10 minutes (rate limits); not in our database nor our access log | nobody |

Reports, positions and places older than 30 days are removed by the service itself, at startup and every 6 hours (`backend/app/incidents/retention.py`, `Store.purge`). `KINGUARD_RETENTION_DAYS` can shorten the period, never extend it. The access log hides addresses and the tokens of shared links (`app/core/accesslog.py`).

**Not covered by our code:** the logs of the hosting platform's own proxy, the database provider's backups, and the messages kept by the SMS gateway phone and its cloud service. Check each before a real opening.

**Deleting an account on request** (until there is a button for it): find the account, then

```sql
delete from reports where reporter_key in (select 'dev:' || id from devices where user_id = '<user id>');
delete from users where id = '<user id>';  -- pairing codes and devices go with it
```

## What the APDP needs

The APDP is Benin's data protection authority. Nothing has been filed. A demo with synthetic data and team phones has no third party's data in it; **real witnesses or victims must wait for the steps below.**

1. **A declaration is the rule** (art. 405) for any processing of personal data, before it starts. None of the exemptions of art. 410 fits us.
2. **KinGuard most likely needs an authorisation, not only a declaration** (art. 407), for two reasons:
   - *health data:* "injured" or "giving birth", sent by the person concerned, is health data (art. 394). It is forbidden by default and allowed with explicit consent, or to protect someone's vital interests when they cannot consent;
   - *transfer abroad:* hosting, database and SMS gateway outside Benin need the authorisation of the APDP **before** the transfer (art. 391 and 407). Hosting in Benin removes this point.
3. **If a public service runs it** (SAMU, a ministry), the processing is authorised by decree after the opinion of the APDP (art. 411). The partner files, not us.
4. **Delay:** the APDP answers within 60 days, extendable once by 30 days; silence counts as approval (art. 412). Plan three months.
5. An **impact assessment** (art. 428) and a **data protection officer** (art. 430) are required when health data is processed on a large scale: not for a pilot of a few dozen people, yes for a city.

### The file (art. 409), with our answers

| What the form must contain | KinGuard | Ready |
|---|---|---|
| Identity and full address of the controller | students' team today: **needs a legal entity or a named person**, or the partner | ❌ team |
| Purposes and general description | receive located emergency reports, confirm them, send help, warn the facility and a relative; measure delays | ✅ |
| Links with other processing | none. Partner fleet: its own phones' incidents only, no position | ✅ |
| Data, origin, categories of people | table above; witnesses, victims, relatives, drivers, dispatchers | ✅ |
| Retention | 30 days; delays and place within 1 km after that | ✅ |
| Service in charge, people with access | dispatchers (role given by an admin), team administrators: **name them** | ❌ team |
| Recipients | dispatch centre, crew, facility, relative; fleet or insurer (no position, no name) | ✅ |
| Where the right of access is exercised | contact address, `KINGUARD_PRIVACY_CONTACT`: **to choose** | ❌ team |
| Security measures | HTTPS; hashed device tokens; keys in the Android Keystore; row-level security on every table; roles per route; signed 72 h links; keyed hashes instead of numbers; logs without addresses; automatic deletion | ✅ |
| Processors | Deployxa (hosting), Supabase (database), SMSGate (SMS): **contracts and data locations to check** | ❌ team |
| Transfers to another State | yes as long as one of them hosts outside Benin: **list the countries** | ❌ team |
| Commitment to comply with the code | signed by the controller | ❌ team |

The request can be sent electronically or by post, against a receipt (art. 413).

## What people are told (art. 415), and where

| Moment | Where |
|---|---|
| Before the browser asks for the position | the notice on `/report`, with a link to `/privacy` |
| Before the app asks for the position, and before the first saved place | the app's own screens (#71) |
| At any time | `/privacy`, linked from the landing page and the report page |

Consent can be withdrawn as easily as given (art. 390): refuse or remove the permission, place the point by hand, delete a saved place in the app.

## Before opening to the public

- [ ] Set `KINGUARD_PRIVACY_CONTACT` on the web service: until then `/privacy` says that the address is missing.
- [ ] Put `https://<web URL>/privacy` in the Play Console (App content, Privacy policy).
- [ ] Choose the controller, name the administrators, list the hosting countries, file with the APDP, wait for the answer.
- [ ] Check the platform's own logs and backups.
