"""SafeNet Sentinel API — Phase 1 operational read-only dashboard."""
from collections import Counter, deque
from datetime import datetime, timedelta, timezone
import hmac
import ipaddress
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from typing import Optional

from fastapi import BackgroundTasks, Depends, FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

app = FastAPI(title="SafeNet Sentinel API", version="1.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[s.strip() for s in os.environ.get("SENTINEL_CORS_ORIGINS",
        "http://localhost:5173,http://localhost:3000,http://127.0.0.1:5173").split(",") if s.strip()],
    allow_methods=["GET", "POST", "PUT"],
    allow_headers=["Authorization", "Content-Type"],
)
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


def require_admin(authorization: Optional[str] = Header(default=None)) -> None:
    """Temporary operator guard until authentication/RBAC is implemented."""
    expected = os.environ.get("SENTINEL_ADMIN_TOKEN", "")
    if not expected:
        raise HTTPException(503, "Operator actions are disabled; configure SENTINEL_ADMIN_TOKEN.")
    supplied = authorization or ""
    if not hmac.compare_digest(supplied.encode(), ("Bearer " + expected).encode()):
        raise HTTPException(401, "Operator authorization required.", headers={"WWW-Authenticate": "Bearer"})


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
    return {"message": "SafeNet Sentinel API", "version": "1.1.0", "status": "operational"}


@app.get("/api/health")
def health_check():
    return {"status": "healthy", "timestamp": datetime.now(timezone.utc).isoformat()}


@app.get("/api/threats", response_model=list[Threat])
def get_threats():
    return read_export_file()


@app.get("/api/threats/{ip}/status", response_model=BlockStatus)
def get_threat_status(ip: str):
    return get_block_status(ip)


@app.post("/api/block", dependencies=[Depends(require_admin)])
def trigger_block(background_tasks: BackgroundTasks):
    raise HTTPException(503, "Live firewall changes through the API are disabled until the approval workflow is implemented.")


@app.post("/api/reset", dependencies=[Depends(require_admin)])
def trigger_reset(background_tasks: BackgroundTasks):
    raise HTTPException(503, "Bulk firewall reset through the API is disabled until scoped rollback is implemented.")


@app.post("/api/correlate", dependencies=[Depends(require_admin)])
def trigger_correlation(background_tasks: BackgroundTasks):
    background_tasks.add_task(run_script, "correlate_alerts.py")
    return {"message": "Correlation queued; completion not yet verified", "status": "initiated"}


@app.get("/api/config", response_model=Config, dependencies=[Depends(require_admin)])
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


@app.put("/api/config", dependencies=[Depends(require_admin)])
def update_config(config: Config):
    raise HTTPException(503, "Configuration-file writes are disabled until validated, atomic updates are implemented. Edit the server configuration directly.")


@app.get("/api/kpi", response_model=KPIData)
def get_kpi():
    log_exists = data_path("OPENCANARY_LOG_FILE", OPENCANARY_LOG).is_file()
    export_exists = data_path("EXPORT_FILE", EXPORT_FILE).is_file()
    threats = read_export_file()
    # A TSV queue does not prove enforcement or active region health.
    # Avoid unbounded cloud CLI calls from a dashboard refresh.
    return KPIData(total_alerts=sum(1 for _ in iter_alerts()) if log_exists else None,
                   correlated_threats=len({t["ip"] for t in threats}) if export_exists else None,
                   blocked_ips=None, active_regions=None)


@app.get("/api/alerts", response_model=list[AlertData])
def get_recent_alerts(limit: int = Query(20, ge=1, le=1000)):
    return read_opencanary_logs(limit)


@app.get("/api/chart-data", response_model=list[ChartDataPoint])
def get_chart_data(hours: int = Query(24, ge=1, le=720)):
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


@app.get("/api/top-attackers")
def get_top_attackers(limit: int = Query(10, ge=1, le=100)):
    counts = Counter(a["ip"] for a in iter_alerts() if a["ip"] != "unknown")
    return [dict(ip=ip, count=count) for ip, count in counts.most_common(limit)]


@app.get("/api/system-status")
def get_system_status():
    return {"status": "degraded", "message": "Monitoring readiness only; cloud enforcement not verified",
            "components": {
                "aws_cli": "available" if shutil.which("aws") else "missing",
                "azure_cli": "available" if shutil.which("az") else "missing",
                "gcp_cli": "available" if shutil.which("gcloud") else "missing",
                "config": "loaded" if CONFIG_FILE.is_file() else "missing",
                "opencanary_log": "available" if data_path("OPENCANARY_LOG_FILE", OPENCANARY_LOG).is_file() else "missing",
                "export": "available" if data_path("EXPORT_FILE", EXPORT_FILE).is_file() else "missing",
                "live_api_response": "disabled"}}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=os.environ.get("SENTINEL_BIND_HOST", "127.0.0.1"), port=8000)
