# Licensing service

A small, self-contained service for **contract-based software licensing** of on-premise products. A license is generated for one customer installation, for a fixed period and a fixed number of users, and the product must redeem it before it will run.

> This is an independent, generic implementation of the ideas behind a licensing system. It contains no code or data from any employer.

## How it works

```
 admin ──POST /admin/licenses──▶ service ──signed token──▶ customer installation
                                                               │
 product ◀── 200 valid / 403 reason ◀── POST /redeem ◀─────────┘
```

1. **Issue** (admin): `tenant`, `installation_id`, `max_users`, `valid_days` → a signed token.
2. **Bind**: the installation ID is inside the signed payload and re-checked on every redemption, so a license works for **one** installation only.
3. **Sign**: the payload is signed with an Ed25519 private key that never leaves the service. Editing any byte, such as raising `max_users`, fails verification.
4. **Redeem** (product): checks signature → installation → revoked? → expiry (server clock) → users in use ≤ max.
5. **Audit**: every attempt, accepted or not, is logged with time, users in use and reason. A token whose signature fails is logged without a license ID, because an unverified payload can't be trusted to name one, so those attempts don't appear in any single license's log.
6. **Renew**: the customer reports their installation ID and receives a new license for it; the old one is retired.

## Run it

```bash
pip install -r requirements-dev.txt
pytest -q                                   # 15 tests

export LICENSE_ADMIN_KEY=change-me           # required: admin is never open by default
uvicorn app.main:create_app --factory --reload
```

Docs at `http://localhost:8000/docs`. Or with Docker: `docker build -t licensing . && docker run -e LICENSE_ADMIN_KEY=change-me -p 8000:8000 -v lic:/data licensing`.

```bash
curl -X POST localhost:8000/admin/licenses -H "X-Admin-Key: change-me" -H "content-type: application/json" \
  -d '{"tenant":"Acme","installation_id":"inst-A","max_users":25,"valid_days":365}'
curl -X POST localhost:8000/redeem -H "content-type: application/json" \
  -d '{"token":"<token>","installation_id":"inst-A","users_in_use":3}'
```

## Admin dashboard

A small React app in `dashboard/` for operating the service.

![Licenses table with status, seats in use and days left](docs/licenses.png)

![Redemption log for one license: three accepted, one rejected for exceeding the user limit](docs/redemption-log.png)

*Screenshots use sample tenants and a throwaway key.*

What it does:

- sign in with the admin key (kept in session storage only)
- licenses table with status, seats in use against the maximum, and days left
- issue and renew licenses, with a copy-token button
- revoke, with confirmation
- per-license redemption log (accepted and rejected attempts)
- a "try a redemption" panel that plays the product: edit one character of a token, or use another installation ID, and see the rejection

```bash
cd dashboard
npm install
npm run dev        # http://localhost:5173, proxies /api to http://localhost:8000
```

Set `API_URL` to proxy to a different backend in dev. For a production build (`npm run build`) either serve `dist/` behind the same host as the API under `/api`, or set `VITE_API_URL` at build time and `LICENSE_CORS_ORIGINS` on the service.

## API

| Method | Path | Auth | Purpose |
|---|---|---|---|
| POST | `/admin/licenses` | admin key | Issue a license |
| POST | `/admin/licenses/renew` | admin key | New license for an installation; retires old ones |
| POST | `/admin/licenses/{id}/revoke` | admin key | Revoke |
| GET | `/admin/licenses/{id}/redemptions` | admin key | Audit log |
| POST | `/redeem` | none (the token is the credential) | Validate and record a redemption |
| GET | `/admin/licenses` | admin key | List licenses with status and latest usage |
| GET | `/public-key` | none | Ed25519 public key for offline verification |

## Threat model: what it stops, and what it doesn't

| Attack | Result |
|---|---|
| Edit the license (more users, longer expiry) | **Stopped**: signature fails |
| Rename or re-encode the token | **Stopped**: signature covers the canonical payload |
| Use one customer's license on another install | **Stopped**: installation binding |
| Keep using a revoked license | **Stopped**: state is checked on the server |
| Change the client's system date to avoid expiry | **Stopped *when redeeming***: expiry uses the server clock |
| Run the product offline with the clock rolled back | **Not stopped**: an offline verifier trusts the local clock. Mitigate with a last-seen timestamp and periodic online redemption |
| Patch the product binary to skip the check | **Not stopped**: licensing deters honest customers, it does not defeat a determined attacker with the binary |

## Design decisions and trade-offs

- **Ed25519 signatures, not a shared secret (HMAC).** With a shared secret, anything that can *verify* can also *forge*. With a key pair the product ships only the public key.
- **Server-side state for revocation and counts.** A signed token alone can't be revoked; the extra lookup is what makes revoke and renew real.
- **Server clock for expiry.** Trades offline operation for tamper resistance.
- **SQLite.** Zero setup and plenty for a demo. The data layer is isolated in `app/db.py`, so moving to Postgres is a contained change.
- **`service.py` is free of HTTP**, so the rules are tested directly and reused elsewhere.
- **Injectable clock.** Expiry tests move time forward instead of sleeping.

## Layout

```
app/crypto.py    sign / verify tokens, key handling
app/service.py   issue, renew, revoke, redeem, audit (the rules)
app/db.py        SQLite schema and connections
app/main.py      FastAPI routes and admin auth
tests/           15 tests: binding, tamper, expiry, limits, revoke, renew, audit, auth
```

## Next steps

- Offline verification mode with a last-seen timestamp (closes the rolled-back-clock gap)
- Rate-limit `/redeem`; key rotation with a `kid` header
- Postgres
- Dashboard tests (Playwright) in CI
