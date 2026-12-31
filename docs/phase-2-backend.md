# Phase 2: authenticated, persistent operating modes

This branch builds on Phase 1 without merging or deploying it. All cloud firewall mutations through the API remain disabled. The existing threshold correlation script and authorized read-only provider checks remain available.

## Local setup

From the repository root, create a Python environment and install the backend dependencies. Set a private database path if desired, then create an initial administrator; there are **no default credentials**.

```sh
python -m pip install -r backend/requirements.txt
python -m backend.manage create-user admin --role admin
python -m backend.main
```

The CLI prompts for a password (minimum 12 characters). Create additional analyst or viewer accounts with the same CLI and appropriate role. In a separate terminal start the frontend with `npm ci` and `npm run dev` from `frontend/`. Open the Vite URL and sign in. The API binds to loopback; keep it there for local testing. A deployment requires TLS, trusted proxy configuration, production rate limiting, and environment-specific review.

SQLite is the default and is stored in `backend/data/sentinel.sqlite3` (ignored by Git); set `SENTINEL_DB_PATH` to override. The database is initialized with schema version 1 and mode indexes on first access. Back up data before upgrading the schema. Passwords use salted PBKDF2-SHA256 with 600,000 iterations; sessions are opaque random tokens stored only as hashes on the server, expire after eight hours, and are revoked at logout. Tokens are kept in frontend memory, so a browser reload requires reauthentication. The previous temporary SENTINEL_ADMIN_TOKEN no longer authorizes endpoints.

For optional PostgreSQL, install `backend/requirements-postgres.txt` and set a secret `SENTINEL_DATABASE_URL` PostgreSQL connection string. The same schema and query adapter support PostgreSQL, but this route was not exercised against a live PostgreSQL server. Do not paste credentials into Git or frontend build variables. A versioned migration tool and PostgreSQL migration/integration testing remain pending.

## Operating modes

- **Simulation** — initial UI mode. Admin/analyst can generate synthetic events using documentation-only IPs; admin can reset *only* synthetic events. Simulation cannot call the provider status or local correlation scripts.
- **Local live** — administrator/analyst can import a snapshot (up to the last 10,000 normalized records) of the configured OpenCanary JSON-lines file, or ingest via a separately enrolled local sensor. Configure OPENCANARY_LOG_FILE. The explicit import does not start a sensor or automatically monitor the host.
- **Multi-cloud live** — authorized remote sensors may push normalized events via an authenticated endpoint. Cloud provider is bound to the sensor credential and cannot be supplied by the event body. This branch does not provision cloud sensors or prove enforcement.

Choose a mode in the persistent workspace toolbar. Each mode has separate event rows, counts, lists, charts, and source summaries. The UI sends X-Sentinel-Mode on requests; authenticated legacy clients without this header retain Phase 1 file-based read endpoints. Legacy TSV correlations are only visible for local mode and remain unverified. No trained ML model or persistent correlated-incident workflow is claimed.

The local import deduplicates normalized observations by IP, timestamp and occurrence ordinal in the bounded snapshot; a log rotation or changed snapshot boundary can alter occurrence identity. Prefer sensor event IDs for durable retry deduplication. No raw log payloads are stored in the event database. Imported and forwarded copies of the same source should not both be used for a single sensor; they have different identities.

## Authenticated sensor enrollment

Sign in as administrator and open Sensors. Register Local or a selected cloud provider. Copy the one-time token to the authorized sensor host, store it securely, and revoke it through Sensors if needed. Sensor credentials are separate from user sessions, and can't read events. User session tokens cannot ingest sensor events.

For an authorized OpenCanary log, use:

```sh
# Set SENTINEL_SENSOR_TOKEN in the environment using a secure local mechanism.
python scripts/send_sensor_events.py /path/to/opencanary.log --api http://127.0.0.1:8000/api
```

Remote ingestion requires HTTPS. The sender refuses redirects, normalizes source IP, timestamp and service, omits raw payload and credentials, and creates stable IDs for retrying the same input file. It reads a snapshot; scheduling or a continuous tail service is not supplied. Repeated runs of the same unchanged file deduplicate. Test only with your own authorized logs. This sender does not interact with target computers or modify network rules.

Example event body (only with an enrolled sensor token):

```json
{"events":[{"source_event_id":"observation-01","source_ip":"192.0.2.5","timestamp":"2026-01-01T12:00:00Z","event_type":"connection","service":"ssh"}]}
```

## API and privileges

| Endpoint | Role / credential |
|---|---|
| POST /api/auth/login | Username and password, throttled |
| GET /api/auth/me; POST /api/auth/logout | Any valid session |
| GET /api/events, /api/kpi, /api/alerts, /api/chart-data, /api/top-attackers | Any valid session, selected mode |
| GET /api/stream | Authenticated SSE count snapshots; bounded connections reconnect |
| POST /api/simulation/generate | Admin or analyst, simulation only |
| POST /api/simulation/reset | Admin, simulation only |
| POST /api/events/import-local | Admin or analyst, local only |
| POST /api/sensors; GET /api/sensors; POST /api/sensors/{id}/revoke | Admin only |
| POST /api/events/ingest | Enrolled, non-revoked sensor token |
| GET /api/audit | Admin only, selected mode |
| POST /api/block, /api/reset; PUT /api/config | Admin, intentionally disabled until safe workflows |
| POST /api/correlate | Admin, explicit local mode only |

The stream polls persistent mode-specific counts every two seconds; this is an SSE notification mechanism, not a production event broker. Dashboard and alerts refresh when data changes. Sessions are checked during streaming, and the server closes the stream after a bounded interval.

## Validation

- 26 offline Python tests passed, including prior Phase 1 regressions.
- Python compilation passed.
- Available local frontend undefined-variable/syntax check passed.
- SQLite access, session revocation, RBAC, mode isolation, deduplication, local imports, SSE snapshots, sender normalization and redirect refusal are covered.
- Full frontend production build and browser verification were not performed (exact project dependencies unavailable locally).
- Optional PostgreSQL, actual WSL/OpenCanary service deployment, and cloud-provider data flow remain unverified.
- No live firewall calls or external cloud infrastructure changes were made.

Remaining before public deployment: production authentication lifecycle (account recovery, password change, optional MFA), distributed rate limiting, explicit migration tooling, persistent ingestion workers, monitoring/heartbeats, and runtime security testing. The demo can be used locally; it is not a production SOC yet.
