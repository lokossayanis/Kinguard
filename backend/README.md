# KinGuard backend

FastAPI service for emergency reports. It holds the base kept from the anti-scam version
(settings, error envelope, device pairing and tokens, rate limits, signed links) and
`POST /reports` (#62) with incident fusion and confirmation (#63), and the dispatch map and
dispatcher actions (#64). The contract is [docs/api/incidents-api.md](../docs/api/incidents-api.md).

## Run it

Needs Python 3.12 and [uv](https://docs.astral.sh/uv/).

```bash
cd backend
cp .env.example .env        # then set KINGUARD_SECRET_KEY (see the comment in the file)
uv sync
uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

- `GET /health` answers `{"status": "ok", …}`; API docs at <http://localhost:8000/docs> (dev only).
- With `KINGUARD_DEV_PAIRING_CODE=true` the log prints a pairing code for a demo account.
- Otherwise set `KINGUARD_ADMIN_TOKEN` and create one per tester:

```bash
curl -X POST localhost:8000/admin/pairing-codes -H "X-Admin-Token: $KINGUARD_ADMIN_TOKEN" \
     -H "Content-Type: application/json" -d '{"name": "Awa"}'
```

In the app, set the server address to `http://<this computer's IP>:8000` (same Wi-Fi) and
type the code. This replaces `android/tools/mock_backend.py`.

A dispatch console for the demo: pair a device (code above), then give it the role and
create a unit:

```bash
curl -X PUT localhost:8000/admin/devices/<device_id>/role -H "X-Admin-Token: $KINGUARD_ADMIN_TOKEN" \
     -H "Content-Type: application/json" -d '{"role": "dispatcher"}'
curl -X PUT localhost:8000/admin/units/amb-1 -H "X-Admin-Token: $KINGUARD_ADMIN_TOKEN" \
     -H "Content-Type: application/json" -d '{"name": "Ambulance 1", "lat": 6.37, "lon": 2.41}'
```

A fleet console for the buyer view (#65): create the fleet's account with a pairing code,
pair the console and give it the role `buyer`, then pair the drivers' phones on the same
account (`user_id` from the first answer):

```bash
curl -X POST localhost:8000/admin/pairing-codes -H "X-Admin-Token: $KINGUARD_ADMIN_TOKEN" \
     -H "Content-Type: application/json" -d '{"name": "Partner fleet"}'
curl -X PUT localhost:8000/admin/devices/<console device_id>/role -H "X-Admin-Token: $KINGUARD_ADMIN_TOKEN" \
     -H "Content-Type: application/json" -d '{"role": "buyer"}'
curl -X POST localhost:8000/admin/pairing-codes -H "X-Admin-Token: $KINGUARD_ADMIN_TOKEN" \
     -H "Content-Type: application/json" -d '{"name": "Driver", "user_id": "<user_id>"}'
```

A trained responder, alerted by SMS when a crash or an injury is confirmed within 1 km (only
with their agreement: `on_duty` is false by default):

```bash
curl -X PUT localhost:8000/admin/responders/zem-1 -H "X-Admin-Token: $KINGUARD_ADMIN_TOKEN" \
     -H "Content-Type: application/json" \
     -d '{"name": "Koffi", "phone": "0197000009", "lat": 6.3676, "lon": 2.4183, "on_duty": true}'
```

## Tests

```bash
uv run pytest -q                 # unit + API tests, in-memory store
KINGUARD_TEST_DATABASE_URL=$DATABASE_URL uv run pytest -q   # same API tests on Postgres too
uv run ruff check . && uv run ruff format --check .
```

Database (Supabase Postgres), with the local image:

```bash
docker run -d --name kg-pg -e POSTGRES_PASSWORD=postgres -p 127.0.0.1:54329:5432 \
  public.ecr.aws/supabase/postgres:17.6.1.165
export DATABASE_URL=postgresql://postgres:postgres@127.0.0.1:54329/postgres
for f in migrations/*.sql; do psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -q -f "$f"; done
psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f migrations/tests/rls_test.sql
```

CI (`.github/workflows/backend.yml`) runs both on every pull request touching `backend/`.

## Layout

```
app/main.py        composition: settings → state → routers
app/core/          settings, error envelope, tokens, rate limiter, signed links, phone numbers
app/api/           HTTP only. public.py (no token) · reports.py (OptionalDevice) ·
                   dispatch.py (Dispatcher, Confirmer, CrewOrDispatcher) ·
                   device.py (CurrentDevice) · admin.py (RequireAdmin)
app/ingest/        pairing and device settings
app/incidents/     reports · fusion.py, witnesses.py and states.py (pure rules, shared by both
                   stores) · dispatch.py (map and actions)
app/store/         storage interface; memory.py, postgres.py (Supabase)
migrations/        SQL, applied in name order, never edited after the first deployment.
                   v2 adds PostGIS (schema `extensions`, as on Supabase) and the tables
                   reports, incidents, incident_events, units, facilities; v3 the
                   assigned unit and incident_positions; anti_hoax the dismissal reason
                   and the witness keys
scripts/           hoax_bench.py (attacks and their numbers)
```

## Rules this code keeps

- **People are counted, not senders** (`app/incidents/witnesses.py`): everything that shows
  or uses a number of confirmations goes through it. Attacks and measured limits:
  [docs/hoax-tests.md](../docs/hoax-tests.md).
- **Positions only at alert time.** Saved places never stored outside a report; logs
  carry ids only, no address and no shared link (`app/core/accesslog.py`).
- **Nothing raw after 30 days** (`app/incidents/retention.py`, at startup and every 6 h).
  A new table or column with personal data goes into `Store.purge` and into
  [docs/privacy.md](../docs/privacy.md).
- **Authorization is in the handler signature** (`CurrentDevice`, `RequireAdmin`). A test
  lists every mounted route and fails if one is neither public nor guarded.
- **Another account's resource is a 404**, never a 403.
- Device tokens are stored as SHA-256 hashes; pairing codes are single-use, expire after
  10 minutes, and wrong guesses are rate-limited per IP.
- Every error uses `{"error": {"code", "message"}}`; internal details go to the logs only.
- The service refuses to start without `KINGUARD_SECRET_KEY` (32+ characters).

## Known limits (honest list)

- `KINGUARD_STORE=memory` loses everything on restart; use `postgres` for anything real.
- Rate limits are process-local (one instance). Behind a reverse proxy, start uvicorn with
  `--proxy-headers --forwarded-allow-ips=<proxy IP>`, otherwise every report shares the
  proxy's IP and the per-IP limit on `POST /reports` counts all witnesses together.
- Fusion takes one Postgres advisory lock per report, so reports are fused one at a time
  across the whole city. Milliseconds per report: fine far beyond the demo; a lock per
  area is the fix if it ever matters. Incidents are never merged: a third report between
  two nearby incidents joins the nearest one.
- A web (PWA) witness is identified by a `client_id` it chooses, so clearing the browser
  storage makes a new sender. It still counts as one witness with the others of its network
  (#72); one person with two connections and two browsers passes for two.
- Signed links (`app/core/sharelinks.py`) are stateless: they cannot be revoked before
  their 72 h expiry. A table is the fix if needed.
