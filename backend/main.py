"""SafeNet Sentinel API — Phase 1 operational read-only dashboard."""
from collections import Counter, deque
from datetime import datetime, timedelta, timezone
import ipaddress
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from typing import Optional

from fastapi import BackgroundTasks, Depends, FastAPI, Header, HTTPException, Query, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ConfigDict

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from backend import workspace, security, detection, intelligence, incidents, overview, exceptions
from backend.storage import db

app = FastAPI(title="SafeNet Sentinel API", version="1.7.0")
WEB_ROOT = Path(os.environ["SENTINEL_WEB_ROOT"]).resolve() if os.environ.get("SENTINEL_WEB_ROOT") else None
app.add_middleware(
    CORSMiddleware,
    allow_origins=[s.strip() for s in os.environ.get("SENTINEL_CORS_ORIGINS",
        "http://localhost:5173,http://localhost:3000,http://127.0.0.1:5173").split(",") if s.strip()],
    allow_methods=["GET", "POST", "PUT"],
    allow_headers=["Authorization", "Content-Type", "X-Sentinel-Mode"],
)
app.include_router(workspace.router)
app.include_router(detection.router)
app.include_router(intelligence.router)
app.include_router(incidents.router)
app.include_router(overview.router)
app.include_router(exceptions.router)
SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
CONFIG_FILE = Path("/etc/auto-block.conf")
EXPORT_FILE = Path("/var/tmp/opencanary/opencanary_export.tsv")
OPENCANARY_LOG = Path("/var/log/opencanary/opencanary.log")


class Threat(BaseModel):
    ip: str
    cloud: str
    timestamp: Optional[str] = None
    event_count: Optional[int] = None


class BlockStatus(BaseModel):
    ip: str
    aws: str
    azure: str
    gcp: str


class Config(BaseModel):
    AWS_PL_ID: Optional[str] = None
    AWS_REGION: Optional[str] = None
    AZURE_RG: Optional[str] = None
    AZURE_NSG: Optional[str] = None
    GCP_PROJECT_ID: Optional[str] = None
    CORRELATION_WINDOW_MINUTES: Optional[int] = 15
    CORRELATION_THRESHOLD: Optional[int] = 3
    OPENCANARY_LOG_FILE: Optional[str] = None
    EXPORT_FILE: Optional[str] = None
    CLOUD_LABEL: Optional[str] = None


class KPIData(BaseModel):
    total_alerts: Optional[int]
    correlated_threats: Optional[int]
    blocked_ips: Optional[int]
    active_regions: Optional[int]


class AlertData(BaseModel):
    severity: str
    ip: str
    description: str
    time: Optional[str] = None


class ChartDataPoint(BaseModel):
    time: str
    alerts: int
    correlated_threats: Optional[int] = None


class LoginBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    username: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=256)


@app.post("/api/auth/login")
def login(body: LoginBody, request: Request, response: Response):
    security.rate_limit(request, body.username)
    response.headers["Cache-Control"] = "no-store"
    return security.login(body.username, body.password)


class AccountCodeBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    username: str = Field(min_length=3, max_length=254)
    code: str = Field(min_length=32, max_length=100)
    password: str = Field(min_length=12, max_length=256)


@app.post("/api/auth/register")
def register(body: AccountCodeBody, request: Request, response: Response):
    security.rate_limit(request, body.username)
    response.headers["Cache-Control"] = "no-store"
    return security.redeem_account_code(body.username, "register", body.code, body.password)


@app.post("/api/auth/reset-password")
def reset_password(body: AccountCodeBody, request: Request, response: Response):
    security.rate_limit(request, body.username)
    response.headers["Cache-Control"] = "no-store"
    return security.redeem_account_code(body.username, "reset", body.code, body.password)


@app.get("/api/auth/me")
def me(user=Depends(security.current_user)):
    return user


@app.post("/api/auth/logout", dependencies=[Depends(security.current_user)])
def logout(authorization: str | None = Header(default=None)):
    security.logout(security.bearer(authorization))
    return {"signed_out": True}


def selected_mode(x_sentinel_mode: Optional[workspace.Mode] = Header(default=None)):
    """Authenticated legacy clients without a mode header retain file-based local reads."""
    return x_sentinel_mode


def read_config_values() -> dict:
    values = {}
    if CONFIG_FILE.is_file():
        try:
            for raw in CONFIG_FILE.read_text().splitlines():
                line = raw.strip()
                if line and not line.startswith("#") and "=" in line:
                    key, value = line.split("=", 1)
                    values[key.strip()] = value.strip().strip('"').strip("'")
        except OSError:
            raise HTTPException(503, "Configuration is unreadable")
    return values


def data_path(key: str, default: Path) -> Path:
    return Path(os.environ.get(key) or read_config_values().get(key) or default)


def run_script(script_name: str, args=None, capture_output=True):
    cmd = [sys.executable, str(SCRIPTS_DIR / script_name), *(args or [])]
    try:
        return subprocess.run(cmd, capture_output=capture_output, text=True, timeout=45)
    except (subprocess.TimeoutExpired, OSError):
        return subprocess.CompletedProcess(cmd, 1, stdout="", stderr="Script failed or timed out")


def read_export_file():
    """Legacy TSV only stores IP and cloud; do not invent detection time/count."""
    path = data_path("EXPORT_FILE", EXPORT_FILE)
    if not path.is_file():
        return []
    threats = {}
    try:
        with path.open(errors="replace") as f:
            for line in f:
                parts = line.strip().split("\t")
                if len(parts) < 2:
                    continue
                try:
                    ip = str(ipaddress.IPv4Address(parts[0].strip()))
                except ValueError:
                    continue
                cloud = parts[1].strip() or "unknown"
                threats[(ip, cloud)] = dict(ip=ip, cloud=cloud, timestamp=None, event_count=None)
    except OSError:
        raise HTTPException(503, "Threat export is unreadable")
    return list(threats.values())


def parse_time(value):
    if not isinstance(value, str):
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)
    except ValueError:
        return None


def iter_alerts():
    path = data_path("OPENCANARY_LOG_FILE", OPENCANARY_LOG)
    if not path.is_file():
        return
    try:
        with path.open(errors="replace") as f:
            for line in f:
                try:
                    record = json.loads(line)
                except (ValueError, TypeError):
                    continue
                if not isinstance(record, dict):
                    continue
                logdata = record.get("logdata")
                logdata = logdata if isinstance(logdata, dict) else {}
                raw_ip = logdata.get("SRC_IP") or record.get("src_ip") or record.get("src_host") or record.get("src")
                try:
                    ip = str(ipaddress.ip_address(raw_ip)) if isinstance(raw_ip, str) else "unknown"
                except ValueError:
                    ip = "unknown"
                timestamp = parse_time(record.get("utc_time"))
                yield dict(ip=ip, description=str(logdata.get("msg") or "OpenCanary event")[:500],
                           severity="Unclassified", time=timestamp.isoformat() if timestamp else None)
    except OSError:
        raise HTTPException(503, "OpenCanary log is unreadable")


def read_opencanary_logs(limit=100):
    return list(deque(iter_alerts(), maxlen=limit))[::-1]


def get_block_status(ip):
    status = {"ip": ip, "aws": "UNKNOWN", "azure": "UNKNOWN", "gcp": "UNKNOWN"}
    try:
        ipaddress.IPv4Address(ip)
    except ValueError:
        raise HTTPException(422, "A valid IPv4 address is required")
    result = run_script("multicloud_block_status.py", [ip])
    if result.returncode != 0:
        return status
    providers = {"AWS": "aws", "Azure": "azure", "GCP": "gcp"}
    for line in (result.stdout or "").splitlines():
        match = re.match(r"^(AWS|Azure|GCP):\s+(\S+)\s+(NOT BLOCKED|BLOCKED|UNKNOWN)(?:\s|$)", line)
        if match and match.group(2) == f"{ip}/32":
            status[providers[match.group(1)]] = match.group(3).replace(" ", "_")
    return status


@app.get("/")
def root():
    if WEB_ROOT:
        return FileResponse(WEB_ROOT / "index.html", headers={"Cache-Control":"no-store"})
    return {"message": "SafeNet Sentinel API", "version": "1.7.0", "status": "operational"}


@app.get("/api/ready")
def readiness():
    try:
        with db() as c: c.execute("SELECT 1").fetchone()
    except Exception:
        raise HTTPException(503,"Database unavailable")
    return {"status":"ready"}


@app.get("/api/health")
def health_check():
    return {"status": "healthy", "timestamp": datetime.now(timezone.utc).isoformat()}


@app.get("/api/threats", response_model=list[Threat], dependencies=[Depends(security.current_user)])
def get_threats(mode=Depends(selected_mode)):
    return read_export_file() if mode in (None, "local") else []


@app.get("/api/threats/{ip}/status", response_model=BlockStatus, dependencies=[Depends(security.current_user)])
def get_threat_status(ip: str, mode=Depends(selected_mode)):
    if mode == "simulation":
        raise HTTPException(409, "Provider checks are disabled in simulation mode")
    return get_block_status(ip)


@app.post("/api/block", dependencies=[Depends(security.admin)])
def trigger_block(background_tasks: BackgroundTasks):
    raise HTTPException(503, "Live firewall changes through the API are disabled until the approval workflow is implemented.")


@app.post("/api/reset", dependencies=[Depends(security.admin)])
def trigger_reset(background_tasks: BackgroundTasks):
    raise HTTPException(503, "Bulk firewall reset through the API is disabled until scoped rollback is implemented.")


@app.post("/api/correlate", dependencies=[Depends(security.admin)])
def trigger_correlation(background_tasks: BackgroundTasks, mode=Depends(selected_mode)):
    if mode != "local":
        raise HTTPException(409, "Legacy file correlation requires explicit local mode")
    background_tasks.add_task(run_script, "correlate_alerts.py")
    return {"message": "Correlation queued; completion not yet verified", "status": "initiated"}


@app.get("/api/config", response_model=Config, dependencies=[Depends(security.admin)])
def get_config():
    values = read_config_values()
    fields = {}
    for key in Config.model_fields:
        value = os.environ.get(key, values.get(key))
        if value is not None:
            if key in ("CORRELATION_WINDOW_MINUTES", "CORRELATION_THRESHOLD"):
                try:
                    value = int(value)
                except ValueError:
                    continue
            fields[key] = value
    return Config(**fields)


@app.put("/api/config", dependencies=[Depends(security.admin)])
def update_config(config: Config):
    raise HTTPException(503, "Configuration-file writes are disabled until validated, atomic updates are implemented. Edit the server configuration directly.")


@app.post("/api/events/import-local")
def import_local(mode=Depends(workspace.mode_header), user=Depends(security.operator)):
    if mode != "local":
        raise HTTPException(409, "Switch to local mode before importing")
    if not data_path("OPENCANARY_LOG_FILE", OPENCANARY_LOG).is_file():
        raise HTTPException(404, "Configured OpenCanary log not found")
    snapshot = read_opencanary_logs(10000)[::-1]
    inserted = workspace.import_local_events(snapshot, user["username"])
    return {"inserted": inserted, "examined": len(snapshot), "mode": "local"}


@app.get("/api/kpi", response_model=KPIData, dependencies=[Depends(security.current_user)])
def get_kpi(mode=Depends(selected_mode)):
    if mode is not None:
        export_count = None
        if mode == "local" and data_path("EXPORT_FILE", EXPORT_FILE).is_file():
            export_count = len({t["ip"] for t in read_export_file()})
        return KPIData(total_alerts=workspace.count_events(mode), correlated_threats=export_count,
                       blocked_ips=None, active_regions=None)
    log_exists = data_path("OPENCANARY_LOG_FILE", OPENCANARY_LOG).is_file()
    export_exists = data_path("EXPORT_FILE", EXPORT_FILE).is_file()
    threats = read_export_file()
    # A TSV queue does not prove enforcement or active region health.
    # Avoid unbounded cloud CLI calls from a dashboard refresh.
    return KPIData(total_alerts=sum(1 for _ in iter_alerts()) if log_exists else None,
                   correlated_threats=len({t["ip"] for t in threats}) if export_exists else None,
                   blocked_ips=None, active_regions=None)


@app.get("/api/alerts", response_model=list[AlertData], dependencies=[Depends(security.current_user)])
def get_recent_alerts(limit: int = Query(20, ge=1, le=1000), mode=Depends(selected_mode)):
    return workspace.alerts(mode, limit) if mode is not None else read_opencanary_logs(limit)


@app.get("/api/chart-data", response_model=list[ChartDataPoint], dependencies=[Depends(security.current_user)])
def get_chart_data(hours: int = Query(24, ge=1, le=720), mode=Depends(selected_mode)):
    if mode is not None:
        return workspace.chart_data(mode, hours)
    if not data_path("OPENCANARY_LOG_FILE", OPENCANARY_LOG).is_file():
        return []
    now = datetime.now(timezone.utc)
    current = now.replace(minute=0, second=0, microsecond=0)
    start = current - timedelta(hours=hours-1)
    counts = Counter()
    for alert in iter_alerts():
        ts = parse_time(alert["time"])
        if ts and start <= ts <= now:
            counts[ts.replace(minute=0, second=0, microsecond=0)] += 1
    return [ChartDataPoint(time=(start + timedelta(hours=i)).isoformat(),
                           alerts=counts[start + timedelta(hours=i)])
            for i in range(hours)]


@app.get("/api/top-attackers", dependencies=[Depends(security.current_user)])
def get_top_attackers(limit: int = Query(10, ge=1, le=100), mode=Depends(selected_mode)):
    if mode is not None:
        return workspace.top_sources(mode, limit)
    counts = Counter(a["ip"] for a in iter_alerts() if a["ip"] != "unknown")
    return [dict(ip=ip, count=count) for ip, count in counts.most_common(limit)]


@app.get("/api/system-status", dependencies=[Depends(security.current_user)])
def get_system_status(mode=Depends(selected_mode)):
    if mode == "simulation":
        return {"status": "operational", "message": "Simulation data only; live response disabled", "components": {"live_api_response": "disabled"}}
    return {"status": "degraded", "message": "Monitoring readiness only; cloud enforcement not verified",
            "components": {
                "aws_cli": "available" if shutil.which("aws") else "missing",
                "azure_cli": "available" if shutil.which("az") else "missing",
                "gcp_cli": "available" if shutil.which("gcloud") else "missing",
                "config": "loaded" if CONFIG_FILE.is_file() else "missing",
                "opencanary_log": "available" if data_path("OPENCANARY_LOG_FILE", OPENCANARY_LOG).is_file() else "missing",
                "export": "available" if data_path("EXPORT_FILE", EXPORT_FILE).is_file() else "missing",
                "live_api_response": "disabled"}}


# Optional same-origin production build. Only known SPA routes receive index.html.
if WEB_ROOT:
    app.mount("/assets", StaticFiles(directory=WEB_ROOT / "assets"), name="assets")
    @app.get("/favicon.svg", include_in_schema=False)
    def favicon():
        return FileResponse(WEB_ROOT / "favicon.svg")
    @app.get("/{page}", include_in_schema=False)
    def web_page(page: str):
        if page not in {"alerts","detections","incidents","correlated-threats","blocked-ips",
                        "geo-map","reports","whitelist","settings","system-logs","sensors"}:
            raise HTTPException(404,"Not found")
        return FileResponse(WEB_ROOT/"index.html",headers={"Cache-Control":"no-store"})

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=os.environ.get("SENTINEL_BIND_HOST", "127.0.0.1"), port=8000)

