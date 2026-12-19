# Deployment (#29)

Two services on [Deployxa](https://deployxa.com), each built from its own Dockerfile, plus the Supabase database. Nothing secret is in Git: every value below goes into Deployxa's environment settings.

| Service | Folder | Image | Port |
|---|---|---|---|
| API | `backend/` | [backend/Dockerfile](../backend/Dockerfile) (Python 3.12, uv, uvicorn) | `$PORT`, 8000 by default |
| Web | `web/` | [web/Dockerfile](../web/Dockerfile) (Node 22, `next start`) | `$PORT`, 3000 by default |
| Database | Supabase | apply `backend/migrations/*.sql` in order | |

## 1. Database

On the Supabase project, apply the migrations in order (SQL editor or `psql`), then check row-level security:

```bash
for f in backend/migrations/*.sql; do psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -q -f "$f"; done
psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f backend/migrations/tests/rls_test.sql
```

## 2. CLI

```bash
npm install -g @deployxa/cli
deployxa login          # opens the browser
```

## 3. API

```bash
cd backend
deployxa deploy         # first run creates and links the project
deployxa env set KINGUARD_ENV prod
deployxa env set KINGUARD_SECRET_KEY "$(python3 -c 'import secrets; print(secrets.token_urlsafe(48))')"
deployxa env set KINGUARD_ADMIN_TOKEN "$(python3 -c 'import secrets; print(secrets.token_urlsafe(32))')"
deployxa env set KINGUARD_STORE postgres
deployxa env set KINGUARD_DATABASE_URL "<Supabase connection string>"
deployxa env set KINGUARD_CORS_ORIGINS "https://<web URL>"   # comma-separated if several
deployxa deploy         # again, so the variables are in the running container
```

- Keep the secret key: changing it voids every shared link already sent.
- The container trusts the platform proxy's `X-Forwarded-For` (`FORWARDED_ALLOW_IPS="*"` in the Dockerfile), so rate limits apply per real client and not to the proxy's single IP. Do not expose the container without that proxy.
- SMS, once the gateway phone is set up ([sms-provider.md](sms-provider.md)): `KINGUARD_SMS_PROVIDER=smsgate`, `KINGUARD_SMSGATE_USERNAME`, `KINGUARD_SMSGATE_PASSWORD`, `KINGUARD_SMSGATE_SIGNING_KEY`, `KINGUARD_SMSGATE_SIM_NUMBER=2`, and the gateway's webhook pointed at `https://<API URL>/sms/inbound`. Without them, SMS stay on the in-memory fake.

## 4. Web

```bash
cd web
deployxa deploy
deployxa env set KINGUARD_API_URL "https://<API URL>"
deployxa deploy
```

Without `KINGUARD_API_URL` the web runs in demo mode and says so.

## 5. Android

The release build reads the API URL at build time:

```bash
cd android
KINGUARD_API_BASE_URL="https://<API URL>" ./gradlew bundleRelease
```

The bundle then goes to the Play Console internal testing track.

## 6. Smoke test

```bash
curl -fsS https://<API URL>/health                    # {"status":"ok","store":"postgres"}
curl -fsS -o /dev/null -w '%{http_code}\n' https://<web URL>/report   # 200
```

Then run one demo scenario end to end: a report from the PWA appears on the dispatch map.

## Check the images locally

```bash
docker build -t kinguard-api backend
docker run --rm -p 8000:8000 -e KINGUARD_SECRET_KEY="$(python3 -c 'import secrets; print(secrets.token_urlsafe(48))')" kinguard-api
docker build -t kinguard-web web
docker run --rm -p 3000:3000 -e KINGUARD_API_URL=http://host.docker.internal:8000 kinguard-web
```
