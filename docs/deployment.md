# Deployment (#29)

Two services on [Deployxa](https://deployxa.com), each built from its own Dockerfile, plus the Supabase database. Nothing secret is in Git: every value below goes into Deployxa's environment settings.

| Service | Folder | Image | Port |
|---|---|---|---|
| API | `backend/` | [backend/Dockerfile](../backend/Dockerfile) (Python 3.12, uv, uvicorn) | `$PORT`, 8000 by default |
| Web | `web/` | [web/Dockerfile](../web/Dockerfile) (Node 22, `next start`) | `$PORT`, 3000 by default |
| Database | Supabase | apply `backend/migrations/*.sql` in order | |

## Live

| Service | URL | Deployxa project |
|---|---|---|
| API | https://kinguard-backend.deployxa.online | `kinguard-backend` |
| Web | https://kinguard-web-ce415a5e.deployxa.online | `kinguard-web` |

Since Dec 26, 2026, the API runs with `KINGUARD_STORE=postgres` on its own Supabase project (`kinguard`, region eu-west-1), all migrations up to `20261224180000_responders.sql` applied and `rls_test.sql` passing. `KINGUARD_DATABASE_URL` uses the **transaction pooler** (port 6543, `sslmode=require`): the API disables prepared statements for it, and it holds the connections of two releases during a deployment. `KINGUARD_PROXY_HOPS=3` on Deployxa (see [client address](#client-address)). No SMS gateway is configured (`KINGUARD_SMS_PROVIDER` unset, so the in-memory fake): `/sms/inbound` answers 404 and no SMS leaves the server ([sms-provider.md](sms-provider.md)); the demo shows SMS as simulated. The admin token (pairing codes for the dispatch console) is in the project's environment settings on the Deployxa dashboard.

## Deployxa settings that matter

- **Health check path:** set it to `/health` on the API project. The default `/` answers 404 on the API, so every release would fail its health check.
- **Build strategy:** `dockerfile`.
- **CORS:** give `KINGUARD_CORS_ORIGINS` as plain comma-separated URLs. A JSON value loses its quotes on the way to the container and the API refuses to start.
- The Next.js build appends settings to a variable named `nextConfig` in `web/next.config.ts`: keep that name.
- **Disk quota:** 1 GB per project on the free plan, image included. Over it, Deployxa pauses the site (503) and refuses every upload, even a smaller one. The web image uses Next.js `output: "standalone"` (275 MB instead of 803 MB); keep it.
- Deleting a project does not free its `*.deployxa.online` name: the new project gets a suffixed one, and the old name stays "already mapped to another project" until support releases it. On Dec 26 the web moved from `kinguard-web.deployxa.online` to `kinguard-web-ce415a5e.deployxa.online` this way.
- A failed start rolls back to the previous release. Once, the rollback left the project in "Ingress recovery requires operator attention" and refused every new deployment; a new project was the way out.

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
- The container trusts the platform proxy's `X-Forwarded-For` (`FORWARDED_ALLOW_IPS="*"` in the Dockerfile), so rate limits apply per real client and not to the proxy's single IP. Do not expose the container without that proxy. Then check the [client address](#client-address).
- SMS, once the gateway phone is set up ([sms-provider.md](sms-provider.md)): `KINGUARD_SMS_PROVIDER=smsgate`, `KINGUARD_SMSGATE_USERNAME`, `KINGUARD_SMSGATE_PASSWORD`, `KINGUARD_SMSGATE_SIGNING_KEY`, `KINGUARD_SMSGATE_SIM_NUMBER=2`, and the gateway's webhook pointed at `https://<API URL>/sms/inbound`. Without them, SMS stay on the in-memory fake.

### Client address

The anti-hoax rules need the sender's real address. uvicorn keeps the **first** entry of `X-Forwarded-For`; if the platform's proxy appends to the header instead of replacing it, a client can write that entry and look like someone new at every request. Check it once per platform, with a made-up address:

```bash
curl -s https://<API URL>/admin/client-address -H "X-Admin-Token: $KINGUARD_ADMIN_TOKEN" \
     -H "X-Forwarded-For: 203.0.113.7"
```

- `client_ip` is your own public address: nothing to do.
- `client_ip` is `203.0.113.7`: set `KINGUARD_PROXY_HOPS` to the number of entries after it in `forwarded_for`, redeploy and check again. On Deployxa the chain is `<made-up>, <client>, <Cloudflare>, <internal proxy>`, hence 3.
- `client_ip` is the same for everyone, whatever their connection: the proxy hides the clients. Set `KINGUARD_FUSION_ONE_WITNESS_PER_NETWORK=false`, otherwise all web witnesses count as one.

## 4. Web

```bash
cd web
deployxa deploy
deployxa env set KINGUARD_API_URL "https://<API URL>"
deployxa env set KINGUARD_PRIVACY_CONTACT "<email address or https page>"   # shown on /privacy
deployxa deploy
```

Without `KINGUARD_API_URL` the web runs in demo mode and says so. Without `KINGUARD_PRIVACY_CONTACT`, `/privacy` says that the address is still to come ([privacy.md](privacy.md)).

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
