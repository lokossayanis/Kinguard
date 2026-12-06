# KinGuard backend

FastAPI service: receives the messages captured by the Android app, runs the pipeline
(entities → reader LLM → case engine → trajectory) and serves the cases to their owner.
Contract with the app: [docs/api/android-api.md](../docs/api/android-api.md).

## Run it

Needs Python 3.12 and [uv](https://docs.astral.sh/uv/).

```bash
cd backend
cp .env.example .env        # then set KINGUARD_ENTITY_HASH_SECRET (see the comment in the file)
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
app/core/          settings, error envelope, tokens, rate limiter
app/api/           HTTP only. public.py (no token) · device.py (CurrentDevice) · admin.py (RequireAdmin)
app/ingest/        pairing, settings, items (accept then analyze), case views
app/store/         storage interface; memory.py, postgres.py + pg_cases.py (Supabase)
app/entities/ app/reader/ app/cases/ app/pipeline.py   analysis (#9–#12)
migrations/        SQL, applied in name order, never edited after merge
```

## Rules this code keeps

- **No message content is stored.** Text, sender and group title live only in memory while
  an item is analyzed; we keep ids, enum labels and entity hashes. Logs carry ids only.
- **Authorization is in the handler signature** (`CurrentDevice`, `RequireAdmin`). A test
  lists every mounted route and fails if one is neither public nor guarded.
- **Another account's case is a 404**, never a 403.
- Device tokens are stored as SHA-256 hashes; pairing codes are single-use, expire after
  10 minutes, and wrong guesses are rate-limited per IP.
- Every error uses `{"error": {"code", "message"}}`; internal details go to the logs only.
- The service refuses to start without `KINGUARD_ENTITY_HASH_SECRET`, and in prod without
  the real reader.

## Known limits (honest list)

- `KINGUARD_STORE=memory` loses everything on restart; use `postgres` for anything real.
- Rate limits are process-local (one instance). The case engine is safe across instances
  (one transaction and one advisory lock per user and item).
- `KINGUARD_READER=offline` makes no LLM call: only deterministic facts count
  (entities, mobile money SMS checks). Use `anthropic` with an API key for real labels.
- Case links (`POST /cases/{id}/share`, `GET /share/{token}`) are stateless signed
  tokens: they cannot be revoked before their 72 h expiry. A table is the fix if needed.
- Alerts to the user and the trusted person are #23; `GET /devices/me/armed-cases` is #47.
