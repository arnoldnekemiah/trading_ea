# Licence server (local reference copy)

> **Superseded for production** (owner decision 2026-11-18): the licence server that goes live is the
> Next.js + Firebase project in `/Users/ikonde/Documents/projects/neketrader-licence`, which speaks the same
> protocol. This FastAPI copy stays as the local stand-in the MetaTrader licence test runs against
> (`python -m tools.licence.mt5_e2e`) and as the reference that project was ported from.


The licence server for the direct-sale channel of the Neketrader EA (PRD 7.12, EA-FR-52 to EA-FR-54).
The wire protocol is `docs/licence-protocol.md`; a change there is made here and in
`mql5/Include/Neke/Licence.mqh` in the same commit.

It does three things:

- answers `POST /v1/licence/check` with a signed status (`ok`, `expired`, `revoked`, `unknown_key`,
  `login_limit`);
- gives the vendor an admin page at `/admin` to issue, extend and revoke keys and to remove activations;
- answers `GET /healthz` (200 when the database is reachable).

It stores licence keys, the account logins bound to them and a log of checks (time, key, login, trade server,
EA version, status, IP address). It stores no trading data and no credentials (EA-NFR-7).

Stack: Python 3.11, FastAPI, SQLAlchemy 2, Alembic, Postgres, Docker Compose, Caddy for HTTPS.

## Layout

| Path | What |
|---|---|
| `app/main.py` | Application factory |
| `app/api.py`, `app/schemas.py` | `/v1/licence/check`, `/healthz`, request and answer shapes |
| `app/service.py` | The check decision, the login binding, key issue |
| `app/signing.py` | The signed string and the RSA signature |
| `app/admin.py`, `app/templates/admin.html` | Admin page |
| `app/keys.py` | `python -m app.keys generate` (signing key pair) |
| `app/models.py`, `alembic/` | Tables `licences`, `activations`, `checks` and the migration |
| `tests/` | `pytest` suite (SQLite in memory, throwaway key pair) |

## Settings (environment)

| Variable | Meaning |
|---|---|
| `LICENCE_PRIVATE_KEY_FILE` | Path of the PEM private key. Required; the server does not start without it |
| `DATABASE_URL` | SQLAlchemy URL, `postgresql+psycopg://...`. Required |
| `ADMIN_USERNAME` | Admin sign-in name (default `admin`) |
| `ADMIN_PASSWORD` | Admin password. While it is empty the admin page is switched off (`/admin` answers 404) |
| `RATE_LIMIT_PER_MINUTE` | Licence checks per IP address per minute (default 30, 0 = no limit); above it the answer is 429 |
| `LICENCE_DOMAIN` | Used by Caddy only: the public host name |
| `POSTGRES_PASSWORD` | Used by Docker Compose only: the database password |

With Docker Compose only `.env` is edited; `docker-compose.yml` builds `DATABASE_URL` and
`LICENCE_PRIVATE_KEY_FILE` from it.

## Deploy on one small Linux server (2 GB)

Needs: a server with Docker Engine and the Compose plugin, a domain name whose A record points at the server,
ports 80 and 443 open (plus SSH). Keep the server clock synchronised (the default on current distributions): the
EA's 72-hour offline grace is counted from the `issued` time in the answer.

1. **Copy this directory to the server**, for example to `/opt/licence-server`, and go there.

2. **Write `.env`.**

   ```sh
   cp .env.example .env
   chmod 600 .env
   openssl rand -hex 24      # run twice: one value for POSTGRES_PASSWORD, one for ADMIN_PASSWORD
   nano .env                 # set LICENCE_DOMAIN and both passwords
   ```

3. **Generate the signing key pair, once.** The container runs as user id 10001, so the `secrets` directory
   belongs to that id.

   ```sh
   sudo install -d -m 700 -o 10001 -g 10001 secrets
   docker compose build api
   docker compose run --rm --no-deps -v "$PWD/secrets:/out" api python -m app.keys generate --out /out
   ```

   This writes `secrets/private.pem` (mode 600) and `secrets/public.pem`. The tool refuses to overwrite an
   existing key: replacing the key locks out every EA build that carries the old public key.

4. **Back up the private key now** (see "Backups"), before the first customer.

5. **Start.**

   ```sh
   docker compose up -d
   docker compose ps                                  # all three services running, api "healthy"
   curl https://licence.example.com/healthz           # {"status":"ok"}
   ```

   The api container runs the database migration (`alembic upgrade head`) each time it starts. Caddy obtains
   the HTTPS certificate on first start; `docker compose logs caddy` shows it.

6. **Open `https://<your domain>/admin`**, sign in with `ADMIN_USERNAME` / `ADMIN_PASSWORD`, issue a key.

Update later: copy the new code, then `docker compose up -d --build`.

## The public key and the EA

The EA verifies every answer with the public key compiled into it. After step 3:

```sh
sudo cat secrets/public.pem      # copy this file to the EA repo (it is not secret)
```

In the EA repo, write the public key and the server's address into the build, then compile the EA:

```sh
.venv/bin/python -m tools.licence.gen_mqh public.pem --url https://<your domain>
scripts/compile.sh
```

That writes `mql5/Include/Neke/LicenceKey.mqh`. The EA built from it asks `https://<your domain>` by itself
(its input `LicenceServerUrl` stays empty) and trusts only answers signed by this server's private key. The
customer types their licence key and allows that address once in MT5 (Tools > Options > Expert Advisors >
Allow WebRequest for listed URL): MetaTrader requires that step of every EA that uses the network.

The private key never leaves the licence server (apart from your backup) and is never committed: `.env`,
`secrets/` and `*.pem` are in `.gitignore` and `.dockerignore`.

## Backups

Two things are needed to rebuild the server: the private key and the database.

**Private key.** Copy it once to a place that is not this server: a password manager or an encrypted disk.

```sh
sudo cat secrets/private.pem
```

- If it is lost, no licence can be signed any more: a new key pair has to be generated and every customer
  needs a new EA build with the new public key.
- If it leaks, anyone can sign licences: do the same, and treat it as urgent.

**Database.** A dump is small; take one daily and copy it off the server.

```sh
docker compose exec -T postgres pg_dump -U licence licence | gzip > licence-$(date +%F).sql.gz
```

Restore into an empty database (new server: do steps 1 and 2, put `private.pem` back into `secrets/` owned by
id 10001 with mode 600, then):

```sh
docker compose up -d postgres
gunzip -c licence-YYYY-MM-DD.sql.gz | docker compose exec -T postgres psql -U licence licence
docker compose up -d
```

A daily cron line (as a user allowed to run Docker):

```
15 3 * * * cd /opt/licence-server && docker compose exec -T postgres pg_dump -U licence licence | gzip > /var/backups/licence-$(date +\%F).sql.gz
```

## Admin page

- **Issue a key:** expiry date, maximum logins (default 1), a customer note or email. The key is random,
  `NK-XXXX-XXXX-XXXX-XXXX`, from an alphabet without `0 O 1 I L`. It is valid until the end of the expiry date,
  UTC.
- **Set expiry:** extend (or shorten) a key.
- **Revoke / Un-revoke.**
- **Remove activation:** frees a login slot, for a customer who changes account. The next login to check in
  takes the free slot.
- The list shows each key's status, activations (login, trade server, first and last seen) and last check.

After 10 failed sign-ins in a minute from one address the admin page answers 429 for the rest of that minute.

## How a check is decided

In this order: no such key -> `unknown_key`; revoked -> `revoked`; past expiry -> `expired`; login already
bound -> `ok`; a free slot -> the login is bound, `ok`; otherwise `login_limit`.

- Keys are matched without regard to case and surrounding spaces; the answer echoes, and the signature covers,
  the key exactly as sent.
- An activation is per account login. If a bound login checks in from another trade server, the activation
  stays and its server is updated.
- The `demo` field is informational and does not change the answer.
- A `key` or `server` containing `|` or control characters is refused with 422: `|` separates the fields of
  the signed string.
- Every well-formed call writes one `checks` row. Malformed (422) and rate-limited (429) calls are not logged.

The `checks` table only grows. To drop old rows:

```sh
docker compose exec -T postgres psql -U licence licence -c "DELETE FROM checks WHERE checked_at < now() - interval '1 year'"
```

## Operating notes

- The rate limiter is in the memory of the one API process. Keep it to one process (the Dockerfile does).
- Only Caddy publishes ports. The api trusts `X-Forwarded-For` from Caddy (`FORWARDED_ALLOW_IPS` in
  `docker-compose.yml`); do not publish port 8000.
- Logs: `docker compose logs -f api`.

## Development

```sh
python3.11 -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
pytest -q
ruff check .
```

Tests use SQLite in memory and generate a throwaway key pair in a temporary directory; they need no Postgres,
no Docker and no network.

Run locally without Docker (Postgres needed):

```sh
python -m app.keys generate --out secrets
export DATABASE_URL=postgresql+psycopg://licence:<password>@localhost:5432/licence
export LICENCE_PRIVATE_KEY_FILE=secrets/private.pem ADMIN_PASSWORD=<something>
alembic upgrade head
uvicorn --factory app.main:create_app --port 8000
```

A new migration after a model change: `alembic revision --autogenerate -m "what changed"`, then read it.
