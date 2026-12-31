# SafeNet Sentinel — Phase 1 audit and stabilization

## Scope
The master brief specifies ten incremental phases. This change focuses on the first: operational truthfulness, safety gates, regression tests, and preparation for the persistent backend. It builds on PR #1 (response-safety). It does not create cloud resources or perform live firewall changes.

## Repository assessment

| Area | Observed baseline | Phase 1 disposition |
| --- | --- | --- |
| React/Vite routes | Overview, alerts, correlation, blocked IPs, geography, reports, whitelist, settings, logs | Preserve routes; remove fabricated operational summaries and label prototype screens |
| FastAPI | JSON endpoints over legacy log and TSV files | Parse real data; report unknown/missing data; protect operator endpoints |
| OpenCanary | Reads JSON lines; no sensor enrollment or service deployment | Strict timestamped correlation and configurable log path |
| Response scripts | AWS prefix list, Azure NSG, GCP firewall; prior fixes on PR #1 | Dry-run by default, explicit CLI authorization; no API live writes |
| Reset script | Hardcoded resource IDs and broad deletion | Remove hardcoded IDs, require explicit opt-in; ownership-scoped rollback remains pending |
| ML | Threshold correlation only | Truthful unclassified events; trained models and validation pending |
| Global intelligence | Random geographic example map | Simulation-only map; public source adapters and historical map pending |
| AI assistant | Fabricated canned threat summaries | API-backed local rule-based summary; no model or provider yet |
| Database/auth | No persistent database or user RBAC | Temporary mutation guard; full authentication and storage next |
| UI | Existing dashboard and prototype settings/reports/whitelist/logs | No visual redesign yet; clearly label unconnected screens |
| Deployment | Existing Vite proxy and Python requirements | API base configurable; loopback default; no deployment performed |

## Running locally
From repository root, start the backend with `python backend/main.py`. The development frontend proxies `/api` via Vite; for a deliberately configured deployment, set `VITE_API_BASE_URL` before building. The backend listens on loopback by default. **Do not expose it publicly yet:** read-only event endpoints are not protected by the future user authentication system.

Environment variables:
- `OPENCANARY_LOG_FILE`: existing JSON-lines log.
- `EXPORT_FILE`: existing threshold-result TSV (IP and cloud).
- `SENTINEL_ADMIN_TOKEN`: optional operator-only token for correlation and reading config. Keep server-side; never use a VITE-prefixed secret.
- `SENTINEL_CORS_ORIGINS`: comma-separated explicitly authorized web origins.
- `SENTINEL_BIND_HOST`: override of loopback only for a controlled network.
- `DRY_RUN`: block script defaults to 1. Changing it to 0 alone cannot enable live writes.
- `SENTINEL_ALLOW_LIVE_BLOCK`: explicit CLI opt-in, only for authorized dedicated infrastructure.
- `SENTINEL_ALLOW_BULK_RESET`: legacy bulk reset opt-in; risky broad action, not a scoped rollback. Prefer leaving disabled.

The API block, reset, and config-write endpoints intentionally return 503 after operator authorization until safe approval, ownership tracking and atomic config updates exist. Existing direct scripts remain available for authorized operators; no cloud operation was executed here.

The TSV format cannot establish detection time or event count; missing values are null. Dashboard KPIs cannot prove total blocking or sensor health, and are null until persistent verified response and heartbeat records are integrated. Charts count timestamped observations only, in hourly UTC buckets.

## Verification
`python -m unittest discover -s tests -v` — 16 offline tests passed (including response-safety).
`python -m compileall -q backend scripts tests` — passed.
Tests used temporary data and mocked provider commands. No live sensor, cloud credentials, or firewall operations were tested. A full frontend production build and browser verification remain required.

## Next phases
2. Introduce SQLite/PostgreSQL, migrations, RBAC, authenticated ingestion and isolated operating-mode schemas.
3. Train and evaluate hybrid detection with documented datasets and temporal splits.
4. UI design system, responsive layouts and real-time event streams.
5. Scoped, approved, idempotent response and auditable rollback.
6. Public incident and advisory integration, verified geography and timeline.
7. Protection center, grounded assistant and optional AI provider.
8. Replay, notifications, reports and analytics.
9. PWA packaging and offline-safe cache.
10. Docker, CI/CD, benchmarks, deployment and final documentation.

Do not deploy to public internet or claim real-world detection validation before completing the relevant security and test milestones.
