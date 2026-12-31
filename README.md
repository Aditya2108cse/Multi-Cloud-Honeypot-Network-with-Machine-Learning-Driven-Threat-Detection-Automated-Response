# SafeNet Sentinel
Multi-cloud honeypot telemetry, explainable behavioral detection, historical threat intelligence and incident review.

## Quick start (local)
From the repository root:
```sh
python -m venv .venv
# activate .venv for your operating system
pip install -r backend/requirements-dev.txt
python -m backend.manage create-user admin --role admin
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```
In another terminal:
```sh
cd frontend
npm ci
npm run dev
```
Open http://localhost:5173. Choose simulation mode and generate demo events, or enroll an authorized sensor. No default credentials. Read [Phase 2](docs/phase-2-backend.md) for sender setup.

## Operations
- SQLite persistent storage, optional PostgreSQL adapter.
- Admin, analyst and viewer accounts; revocable user sessions and sensor credentials.
- Isolated local, cloud and simulation workspaces; event deduplication and stream snapshots.
- Behavioral detection with explainable heuristic scores and a learned robust historical baseline.
- Sourced global incidents and separately labeled CISA KEV cached intelligence.
- Human-reviewed incident plans with simulated response and rollback, audit records.
- Responsive web UI with page navigation, theme controls and keyboard focus.

Legacy OpenCanary workflow and provider CLI scripts remain in scripts/. Their dry-run safeguards remain; actual firewall operations are **not** enabled through the dashboard. Do not treat sensor events or heuristic scores as confirmed compromise. A sensor only detects traffic it observes.

## Run production build locally
```sh
cd frontend && npm ci && npm run build && cd ..
SENTINEL_WEB_ROOT="$PWD/frontend/dist" python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```
Or use Docker Compose (loopback only):
```sh
docker compose up -d --build
docker compose exec sentinel python -m backend.manage create-user admin --role admin
```
Open http://127.0.0.1:8000. Private persistent volume stores the database. For remote use configure TLS and restricted access; do not expose development ports or use privileged provider credentials. Docker deployment and PostgreSQL require verification in the target environment.

## Verification
```sh
python -m unittest discover -s tests -q
python -m scripts.benchmark_detection
```
- [Phase 1 stability](docs/phase-1-audit.md)
- [Phase 2 storage and authentication](docs/phase-2-backend.md)
- [Phase 3 detection](docs/phase-3-detection.md)
- [Phase 4 threat intelligence](docs/phase-4-intelligence.md)
- [Phase 5 UI](docs/phase-5-ui.md)
- [Phase 6 incident review](docs/phase-6-response.md)
- [Phase 7 deployment and verification](docs/phase-7-deployment.md)

## Account recovery and email sign-in
Existing accounts remain unchanged. The default setup creates the username `admin`, not an email address. If you forget the local admin password, stop the server and run `.venv/bin/python -m backend.manage reset-password admin` from the project directory using the same database. The password is replaced and all old sessions/codes revoked; events are retained.

For browser recovery, run `.venv/bin/python -m backend.manage issue-code admin --purpose reset` then enter the single-use code with a new password in **Forgot password**. For authorized email enrollment use `.venv/bin/python -m backend.manage issue-code you@example.org --purpose register --role viewer` (choose admin only for an authorized administrator). Codes expire in 15 minutes and are hashed in storage. Email identifiers are case-insensitive; no SMTP service is configured, and email alone is not evidence of account ownership. Never share codes with untrusted people.
