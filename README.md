# SafeNet Sentinel — Operations Studio

A full-stack, multi-cloud honeypot telemetry and security operations dashboard for collecting security observations, identifying suspicious behavioral patterns, correlating events, investigating incidents, and exploring documented global cyber threats.

**Live application:** [safenet-sentinel-operations.vercel.app](https://safenet-sentinel-operations.vercel.app/)

[![Live website](https://img.shields.io/badge/Live%20Website-Vercel-000000?logo=vercel)](https://safenet-sentinel-operations.vercel.app/)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)
![FastAPI](https://img.shields.io/badge/FastAPI-API-009688?logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Neon-4169E1?logo=postgresql&logoColor=white)

> The online application requires an authorized account. Registration is invitation-based; there are no public demo credentials. Contact the repository owner for access.

## Project overview

SafeNet Sentinel brings honeypot monitoring, explainable detections, historical intelligence, and audited incident review into one responsive SOC-style interface. It supports a real-telemetry workflow for authorized sensors and a separate synthetic exercise workspace for safe demonstrations.

## Core features

| Module | Capabilities |
| --- | --- |
| Security dashboard | Database-backed event counts, activity charts, service/provider breakdowns, recent observations and findings |
| Sensor ingestion | Authenticated, revocable credentials; normalized events, deduplication and isolated local/cloud workspaces |
| Behavioral detection | Explainable rule-based risk scoring, repeat-source activity, cross-provider correlation and learned robust statistical baseline |
| Exercise environment | Randomized synthetic events; mixed, repeated-login, service-discovery and distributed activity scenarios; bounded start/stop exercise runner |
| Alerts and investigations | Search, filtering, evidence review and incident disposition |
| Global intelligence | Interactive world atlas with 13 sourced historical cases, affected-region markers, clusters, zoom, prevention advice, region/year/type filters and a separate CISA KEV cache |
| Incident response | Human-reviewed plans, simulated actions, reversals and audit trail; no production firewall changes from the dashboard |
| Reporting | CSV and JSON exports from stored telemetry, severity summaries and bounded incident snapshots |
| Account security | Admin/analyst/viewer roles, hashed passwords, revocable sessions and sensor tokens, one-time enrollment/recovery codes, password visibility toggle and hosted login rate limiting |
| User experience | Responsive desktop/mobile layout, light/dark themes, searchable navigation and accessible controls |

## Architecture

```mermaid
flowchart TD
    A[Authorized local or cloud sensors] --> C[FastAPI ingestion and normalization]
    B[Synthetic exercise generator] --> C
    C --> D[(SQLite locally / Neon PostgreSQL online)]
    D --> E[Behavioral detection and correlation]
    E --> F[React security dashboard]
    D --> F
    F --> G[Incident review and audit]
    F --> H[Reports and global intelligence]
```

### Technology stack

- **Frontend:** React, Vite, Tailwind CSS, Recharts, Lucide, Framer Motion
- **Backend:** Python 3.12, FastAPI, Pydantic, Uvicorn
- **Persistence:** SQLite locally; Neon PostgreSQL for the hosted application
- **Detection:** Explainable heuristics and a learned statistical baseline. Scores are indicators, not calibrated probabilities or proof of compromise.
- **Deployment:** Vercel CDN and Python serverless functions; Docker Compose and WSL/local development supported
- **Security:** RBAC, PBKDF2 password hashing, revocable opaque sessions, hashed sensor/enrollment tokens and audit records

## Run locally (WSL / Linux / macOS)

Prerequisites: Python 3.12, Node.js 24, npm and Git.

```bash
git clone https://github.com/Aditya2108cse/Multi-Cloud-Honeypot-Network-with-Machine-Learning-Driven-Threat-Detection-Automated-Response.git
cd Multi-Cloud-Honeypot-Network-with-Machine-Learning-Driven-Threat-Detection-Automated-Response
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r backend/requirements-dev.txt
python -m backend.manage create-user admin --role admin
cd frontend
npm ci
npm run build
cd ..
export SENTINEL_WEB_ROOT="$PWD/frontend/dist"
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Open [http://localhost:8000](http://localhost:8000), then sign in with the local `admin` account and the password you created. If the port is occupied, use `--port 8001`. For an existing local installation, retain the existing database and credentials instead of creating another administrator.

For development, start the backend and run `npm run dev` in `frontend/` in a separate terminal, then open [http://localhost:5173](http://localhost:5173).

### Windows PowerShell

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements-dev.txt
.\.venv\Scripts\python.exe -m backend.manage create-user admin --role admin
cd frontend
npm ci
npm run build
cd ..
$env:SENTINEL_WEB_ROOT = "$PWD\frontend\dist"
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

### Docker Compose

```bash
docker compose up -d --build
docker compose exec sentinel python -m backend.manage create-user admin --role admin
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000). A private persistent volume stores local database records. Docker and native Windows launch should be verified in the target environment.

## Using the dashboard

1. Sign in with an authorized account.
2. Select **Exercise (synthetic)**, choose a scenario, and generate events or start the exercise.
3. Explore behavioral detections, alerts, correlation and incident review.
4. Open **Global Intelligence** to filter historical cases, inspect affected locations, and read mitigation guidance.
5. Export a report or review the audit trail.
6. For actual local/cloud monitoring, use authorized registered sensors or import supported local logs. See [sensor setup](docs/phase-2-backend.md).

### Accounts and recovery

The initial local username is `admin`, not an email. For an existing local account, use the same database when resetting your password:

```bash
.venv/bin/python -m backend.manage reset-password admin
```

The administrator can issue a one-time enrollment or password recovery code (expires in 15 minutes):

```bash
.venv/bin/python -m backend.manage issue-code you@example.org --purpose register --role viewer
.venv/bin/python -m backend.manage issue-code admin --purpose reset
```

Use the admin role only for authorized administrators. Email ownership is not inferred from an address; no automatic SMTP delivery is configured. Never commit passwords, authorization codes, database connection strings or sensor tokens.

## Online deployment

**Production URL:** https://safenet-sentinel-operations.vercel.app/

React is served from the Vercel CDN; `api/index.py` exposes the FastAPI backend as a Python function. Neon PostgreSQL provides durable storage. The hosted platform uses short event snapshots instead of long-running streams.

| Server environment variable | Purpose |
| --- | --- |
| `SENTINEL_DATABASE_URL` | Sensitive PostgreSQL connection string; required in hosted production |
| `VITE_HOSTED` | Set to `1` for hosted short-polling behavior |

The hosted database and local SQLite database are separate. A hosted server cannot read laptop logs automatically; configure authorized sensor ingestion. Vercel-hosted serverless workers do not run local OpenCanary sensors or execute cloud firewall actions.

### Verification

The Operations Studio release passed 39 backend regression tests, a production frontend build, and a production HTTP smoke test. The hosted homepage, API health, database readiness, SPA deep-link and unauthenticated API protection were verified. Native Windows and full desktop/mobile visual browser checks, and signed-in production workflows, require further verification.

```bash
python -m unittest discover -s tests -q
python -m scripts.benchmark_detection
python -m scripts.smoke_http
```

Build the frontend first when running the HTTP smoke test. Browser smoke testing requires Playwright and Chromium.

## Data sources and safety

- Historical incidents link to documented primary sources; markers show **affected locations**, not inferred attacker origins or live attacks.
- Natural Earth public-domain geography: https://www.naturalearthdata.com/about/terms-of-use/
- CISA Known Exploited Vulnerabilities Catalog is presented separately from the curated historical atlas.
- The exercise generator uses RFC 5737 documentation IPs and creates offline observations only. Synthetic and actual sensor records remain isolated.
- Incident review and trusted-network notes do not modify actual firewall or allowlist policies. Legacy provider scripts retain dry-run safeguards.
- Real sensor observations are limited to traffic or logs the sensor can observe. Risk scores are not proof of compromise.

## Development documentation

- [Phase 1 — Audit and stabilization](docs/phase-1-audit.md)
- [Phase 2 — Storage, authentication and sensors](docs/phase-2-backend.md)
- [Phase 3 — Behavioral detection](docs/phase-3-detection.md)
- [Phase 4 — Global intelligence](docs/phase-4-intelligence.md)
- [Phase 5 — Responsive UI](docs/phase-5-ui.md)
- [Phase 6 — Incident review](docs/phase-6-response.md)
- [Phase 7 — Deployment and verification](docs/phase-7-deployment.md)

## Author

**Aditya Krishna** — Computer Science and Engineering

[GitHub profile](https://github.com/Aditya2108cse)
