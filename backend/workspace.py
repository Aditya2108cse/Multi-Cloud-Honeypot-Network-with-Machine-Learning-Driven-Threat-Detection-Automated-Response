"""Mode-isolated event storage, sensor enrollment, and authenticated SSE snapshots."""
import asyncio
from collections import Counter
from datetime import datetime, timedelta, timezone
import hashlib
import ipaddress
import json
import secrets
from typing import Literal
import uuid

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field

from .security import admin, bearer, current_user, digest, operator, session_user
from .storage import db
from .exercise import scenario_events

Mode = Literal["simulation", "local", "cloud"]
router = APIRouter(prefix="/api")
EventType = Literal["connection", "login_attempt", "service_interaction", "other"]
Service = Literal["ssh","http","https","ftp","telnet","mysql","redis","smb","other"]


def utcnow():
    return datetime.now(timezone.utc)


def iso(dt):
    return dt.astimezone(timezone.utc).isoformat(timespec="microseconds")


def mode_header(x_sentinel_mode: Mode = Header("local")):
    return x_sentinel_mode


class SensorRegistration(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=80, pattern=r"^[A-Za-z0-9 _.-]+$")
    mode: Literal["local","cloud"]
    provider: Literal["local","AWS","Azure","GCP"]


class IncomingEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")
    source_event_id: str = Field(min_length=1,max_length=128,pattern=r"^[A-Za-z0-9_.:-]+$")
    source_ip: str = Field(max_length=64)
    timestamp: datetime
    event_type: EventType
    service: Service


class EventBatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    events: list[IncomingEvent] = Field(min_length=1,max_length=200)


class Generate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    count: int = Field(default=80,ge=1,le=100)
    scenario: Literal["mixed","credential","recon","distributed"] = "mixed"
    seed: int | None = Field(default=None, ge=0, le=2147483647)


def audit(c, actor, action, mode, detail):
    c.execute("INSERT INTO audit(id,actor,action,mode,recorded_at,detail) VALUES(?,?,?,?,?,?)",
              (uuid.uuid4().hex,actor,action,mode,iso(utcnow()),detail))


def insert_event(c, mode, sensor_id, source_id, provider, ip, kind, service, observed):
    result = c.execute("""INSERT INTO events
        (id,mode,sensor_id,source_event_id,provider,source_ip,event_type,service,observed_at,received_at)
        VALUES(?,?,?,?,?,?,?,?,?,?) ON CONFLICT(mode,sensor_id,source_event_id) DO NOTHING""",
        (uuid.uuid4().hex,mode,sensor_id,source_id,provider,ip,kind,service,observed,iso(utcnow())))
    return result.rowcount


@router.post("/sensors", status_code=201)
def enroll(sensor: SensorRegistration, user=Depends(admin)):
    if (sensor.mode == "local") != (sensor.provider == "local"):
        raise HTTPException(422,"Local sensors require the local provider; cloud sensors require AWS, Azure or GCP.")
    sid, token = uuid.uuid4().hex, secrets.token_urlsafe(32)
    with db() as c:
        c.execute("INSERT INTO sensors(id,name,token_hash,mode,provider,created_at) VALUES(?,?,?,?,?,?)",
            (sid,sensor.name,digest(token),sensor.mode,sensor.provider,iso(utcnow())))
        audit(c,user["username"],"sensor_enrolled",sensor.mode,sid)
    return {"id":sid,"token":token,"mode":sensor.mode,"provider":sensor.provider}


@router.get("/sensors")
def sensors(user=Depends(admin)):
    with db() as c:
        return [dict(r) for r in c.execute("""SELECT id,name,mode,provider,created_at,revoked
            FROM sensors ORDER BY created_at DESC""").fetchall()]


@router.post("/sensors/{sid}/revoke")
def revoke_sensor(sid: str, user=Depends(admin)):
    with db() as c:
        row = c.execute("SELECT mode FROM sensors WHERE id=?", (sid,)).fetchone()
        if not row:
            raise HTTPException(404,"Sensor not found")
        c.execute("UPDATE sensors SET revoked=1 WHERE id=?", (sid,))
        audit(c,user["username"],"sensor_revoked",row["mode"],sid)
    return {"revoked":True}


@router.post("/events/ingest")
def ingest(batch: EventBatch, authorization: str | None = Header(default=None)):
    token_hash = digest(bearer(authorization))
    validated = []
    for ev in batch.events:
        try:
            ip = str(ipaddress.ip_address(ev.source_ip))
        except ValueError:
            raise HTTPException(422,"Invalid source IP")
        if ev.timestamp.tzinfo is None or ev.timestamp > utcnow() + timedelta(minutes=5):
            raise HTTPException(422,"Timestamp must be timezone-aware and not in the future")
        validated.append((ev,ip))
    with db() as c:
        sensor = c.execute("SELECT id,mode,provider FROM sensors WHERE token_hash=? AND revoked=0",
                           (token_hash,)).fetchone()
        if not sensor:
            raise HTTPException(401,"Invalid sensor credential")
        inserted = sum(insert_event(c,sensor["mode"],sensor["id"],ev.source_event_id,sensor["provider"],
                     ip,ev.event_type,ev.service,iso(ev.timestamp)) for ev,ip in validated)
    return {"inserted":inserted,"duplicates":len(validated)-inserted,"mode":sensor["mode"]}


@router.post("/simulation/generate")
def generate(payload: Generate, mode: Mode=Depends(mode_header), user=Depends(operator)):
    if mode != "simulation":
        raise HTTPException(409,"Switch to simulation mode first")
    now = utcnow()
    with db() as c:
        for provider,ip,kind,service,observed,group in scenario_events(payload.count,payload.scenario,now,payload.seed):
            insert_event(c,"simulation","exercise-"+group,uuid.uuid4().hex,provider,ip,kind,service,iso(observed))
        audit(c,user["username"],"simulation_generated",mode,str(payload.count))
    return {"inserted":payload.count,"mode":"simulation","scenario":payload.scenario}


@router.post("/simulation/reset")
def reset_simulation(mode: Mode=Depends(mode_header), user=Depends(admin)):
    if mode != "simulation":
        raise HTTPException(409,"Switch to simulation mode first")
    with db() as c:
        removed = c.execute("DELETE FROM events WHERE mode='simulation'").rowcount
        audit(c,user["username"],"simulation_reset",mode,str(removed))
    return {"removed":removed,"mode":mode}


@router.get("/audit")
def audit_records(mode: Mode=Depends(mode_header), limit: int=Query(100,ge=1,le=1000), user=Depends(admin)):
    with db() as c:
        return [dict(r) for r in c.execute("SELECT * FROM audit WHERE mode=? ORDER BY recorded_at DESC LIMIT ?",(mode,limit)).fetchall()]


@router.get("/events")
def list_events(mode: Mode=Depends(mode_header), limit: int=Query(100,ge=1,le=1000),
                offset: int=Query(0,ge=0,le=1000000), user=Depends(current_user)):
    with db() as c:
        return [dict(r) for r in c.execute("""SELECT * FROM events WHERE mode=?
            ORDER BY received_at DESC,id DESC LIMIT ? OFFSET ?""",(mode,limit,offset)).fetchall()]


def event_alert(row):
    return {"ip":row["source_ip"],"time":row["observed_at"],"severity":"Unclassified",
            "description":f'{row["event_type"].replace("_"," ")} · {row["service"]} · {row["provider"]}',
            "mode":row["mode"]}


def count_events(mode):
    with db() as c:
        return c.execute("SELECT COUNT(*) AS count FROM events WHERE mode=?",(mode,)).fetchone()["count"]


def alerts(mode,limit):
    with db() as c:
        rows = c.execute("SELECT * FROM events WHERE mode=? ORDER BY received_at DESC,id DESC LIMIT ?",
                         (mode,limit)).fetchall()
    return [event_alert(r) for r in rows]


def chart_data(mode,hours):
    now=utcnow()
    current=now.replace(minute=0,second=0,microsecond=0)
    start=current-timedelta(hours=hours-1)
    with db() as c:
        rows=c.execute("SELECT observed_at FROM events WHERE mode=? AND observed_at>=? AND observed_at<=?",
                       (mode,iso(start),iso(now))).fetchall()
    counts=Counter(datetime.fromisoformat(r["observed_at"]).replace(minute=0,second=0,microsecond=0) for r in rows)
    return [{"time":iso(start+timedelta(hours=i)),"alerts":counts[start+timedelta(hours=i)],
             "correlated_threats":None} for i in range(hours)]


def top_sources(mode,limit):
    with db() as c:
        return [dict(r) for r in c.execute("""SELECT source_ip AS ip,COUNT(*) AS count FROM events
            WHERE mode=? AND source_ip<>'unknown' GROUP BY source_ip ORDER BY count DESC,ip LIMIT ?""",
            (mode,limit)).fetchall()]


def import_local_events(records, actor):
    """Import a bounded log snapshot, deduplicate normalized duplicate occurrences."""
    occurrences=Counter()
    inserted=0
    with db() as c:
        for record in records:
            # Do not persist raw log messages or credentials. Use normalized observation identity.
            key=json.dumps([record["ip"],record["time"]],ensure_ascii=True)
            occurrences[key]+=1
            source_id=hashlib.sha256(f"{key}:{occurrences[key]}".encode()).hexdigest()
            observed=record["time"]
            if observed:
                observed=iso(datetime.fromisoformat(observed))
            inserted+=insert_event(c,"local","local-file",source_id,"local",record["ip"],"other","other",observed)
        audit(c,actor,"local_import","local",str(inserted))
    return inserted


@router.get("/stream")
async def stream(request: Request, mode: Mode=Depends(mode_header), once: bool=False,
                 authorization: str | None=Header(default=None), user=Depends(current_user)):
    """Authenticated SSE count snapshots; close after 30s so clients reauthenticate."""
    token=bearer(authorization)
    async def snapshots():
        last=None
        for _ in range(15):
            if await request.is_disconnected():
                return
            try:
                await asyncio.to_thread(session_user,token)
            except HTTPException:
                return
            count=await asyncio.to_thread(count_events,mode)
            if count!=last:
                yield "data: "+json.dumps({"mode":mode,"count":count})+"\n\n"
                last=count
            else:
                yield ": heartbeat\n\n"
            if once:
                return
            await asyncio.sleep(2)
    return StreamingResponse(snapshots(),media_type="text/event-stream",
                             headers={"Cache-Control":"no-store","X-Accel-Buffering":"no"})
