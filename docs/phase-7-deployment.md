# Phase 7 — Deployment and verification
The compiled SPA can be served from FastAPI on the same origin by setting SENTINEL_WEB_ROOT. Known UI routes return the SPA; API routes retain their existing behavior. The production image runs as a non-root account with a persistent volume; Compose exposes the service only on loopback. /api/ready checks database connectivity and returns 503 on failure without leaking connection details. No real cloud permissions are provisioned.

## Build and verification
Direct dependencies use versions tested in the workspace. The frontend lockfile is generated from the installed dependency tree; a clean network reinstall has not been tested. Route-level lazy loading splits the initial JS bundle from chart components. GitHub Actions is configured to perform fresh installs, backend tests, frontend build/lint, HTTP smoke and Chromium smoke. Actions and Docker build results remain unverified until run on an available runner.

Local checks:
- 31 Python tests passed; backend/scripts compilation and frontend no-undefined lint passed.
- Production Vite build passed with pinned installed versions. Initial JS ~381 KB (123 KB gzip); dashboard chart chunk ~374 KB (107 KB gzip).
- Production HTTP smoke passed: static assets, SPA deep link, favicon, login, persistent synthetic events, findings, history, incident listing.
- Synthetic SQLite benchmark on this workspace: 10,000 inserts ~0.216 s, analysis ~0.066 s (250 flagged sources). Single run, not production throughput, no measured detection accuracy.
- Browser smoke was attempted but Chromium executable was missing; CI contains the test for an environment with a browser. Responsive appearance requires review.
- Docker daemon, PostgreSQL, live KEV network refresh, actual cloud integrations and live firewall enforcement were not verified.

## Operational boundaries
Do not describe heuristic scores as ML accuracy. Historical source locations are not attacker geolocation. Public KEV cache is not a live global attack map. Never expose this demo directly to the public internet. Require TLS, scoped permissions, rate limiting at the reverse proxy, backups, log retention and authorized security testing before production.
